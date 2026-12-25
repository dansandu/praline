from praline.client.project.pipeline.file_cache import FileCache
from praline.client.project.pipeline.stage_resources import StageResources
from praline.client.project.pipeline.stage_definition import Stage, StageArguments, collected_resources
from praline.client.repository.remote_proxy import RemoteProxy
from praline.common import ArtifactManifest
from praline.common.exception import (
    CyclicStagesException, DirectUserMessageException, InvalidCollectedResourceException, MultipleSuppliersException,
    UnsatisfiableStageException
)
from praline.common.project_structure import ProjectStructure
from praline.common.algorithm.graph.simple_traversal import depth_first_traversal, root_last_traversal
from praline.common.compiling.compiler import Compiler
from praline.common.file_system import FileSystem, join
from praline.common.progress_bar import ProgressBarSupplier


import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Set


logger = logging.getLogger(__name__)


@dataclass
class PipelineState:
    """The resources and the stages of the pipelines invoked so far. Passing it to the next pipeline continues from where
    the previous one ended, without running the same stages again."""
    resources: Dict[str, Any] = field(default_factory=lambda: {resource: [] for resource in collected_resources})
    completed_stages: Set[str] = field(default_factory=set)


def get_stage_program_arguments(stage: str, program_arguments: Dict[str, Any]) -> Dict[str, Any]:
    arguments = {
        'global': program_arguments['global'],
        'byStage': program_arguments['byStage'].get(stage, {})
    }
    return arguments


def create_pipeline(target_stage: str, stages: Dict[str, Stage], skipped_stages: List[str] = []) -> List[str]:
    logger.debug(f"Creating pipeline")

    if target_stage in skipped_stages:
        raise DirectUserMessageException(f"Cannot run stage '{target_stage}' because it is skipped")

    def children_supplier(stage_name: str):
        if stage_name in skipped_stages:
            return []

        required_stages = []
        for requirement in stages[stage_name].requirements:
            suppliers = [stage.name for stage in stages.values() if requirement in stage.output]
            if requirement in collected_resources:
                required_stages.extend(supplier for supplier in suppliers if supplier not in required_stages)
            elif len(suppliers) == 0:
                raise UnsatisfiableStageException(
                    f"Stage '{stage_name}' cannot be satisfied because no stage supplies resource '{requirement}'")
            elif len(suppliers) > 1:
                raise MultipleSuppliersException(
                    f"Resource '{requirement}' is supplied by multiple stages: {', '.join(suppliers)}")
            elif suppliers[0] not in required_stages:
                required_stages.append(suppliers[0])
        return required_stages

    def on_cycle(cycle: List[str]):
        raise CyclicStagesException(f"Cyclic dependencies for stages {cycle}")

    stage_subtree = depth_first_traversal(target_stage, children_supplier, on_cycle)

    pipeline = root_last_traversal(target_stage, stage_subtree.__getitem__)

    logger.info(f"Created pipeline {pipeline}")

    return pipeline


def requires_dependencies(target_stage: str, stages: Dict[str, Stage], skipped_stages: List[str] = []) -> bool:
    """Returns whether the dependencies must be pulled to run the stage. The given stages are the ones defined by praline,
    so an unknown stage might be defined by a plugin of a dependency."""
    if target_stage not in stages:
        return True
    if target_stage in skipped_stages:
        return False
    return 'pull_dependencies' in create_pipeline(target_stage, stages, skipped_stages)


def supply_resource(resources: Dict[str, Any], stage: str, resource: str, value: Any):
    if resource not in collected_resources:
        resources[resource] = value
    elif isinstance(value, list):
        resources[resource] = resources[resource] + value
    elif value is not None:
        raise InvalidCollectedResourceException(
            f"Stage '{stage}' supplied collected resource '{resource}' with type '{type(value)}' -- type must be list")


def invoke_stage(
    file_system: FileSystem,
    configuration: Dict[str, Any],
    program_arguments: Dict[str, Any],
    remote_proxy: RemoteProxy,
    project_structure: ProjectStructure,
    artifact_manifest: ArtifactManifest,
    compiler: Compiler,
    target_stage: str,
    stages: Dict[str, Stage],
    state: PipelineState = None
) -> PipelineState:
    if state is None:
        state = PipelineState()

    global_resources = state.resources
    skipped_stages = program_arguments['global']['skipped_stages']
    pipeline = create_pipeline(target_stage, stages, skipped_stages)

    for stage_name in pipeline:
        stage = stages[stage_name]

        if stage_name in state.completed_stages:
            logger.debug(f"Stage '{stage_name}' has already been completed")
            continue

        if stage_name in skipped_stages:
            logger.debug(f"Skipping stage '{stage_name}'")
            for resource in stage.output:
                supply_resource(global_resources, stage_name, resource, None)
            state.completed_stages.add(stage_name)
            continue

        logger.debug(f"Starting stage '{stage_name}'")
        local_resources = {resource : global_resources[resource] for resource in stage.requirements}
        stage_program_arguments = get_stage_program_arguments(stage_name, program_arguments)

        with StageResources(stage_name, local_resources, stage.output) as stage_resources:        
            progress_bar_supplier = ProgressBarSupplier(file_system, stage_name)

            cache_path = join(project_structure.target_root, 'cache.pickle')

            with FileCache(file_system, cache_path, stage.cacheable) as cache:
                cache[stage_name] = stage_cache = cache.get(stage_name, {})
                arguments = StageArguments(
                    file_system=file_system,
                    configuration=configuration,
                    program_arguments=stage_program_arguments,
                    remote_proxy=remote_proxy,
                    project_structure=project_structure,
                    artifact_manifest=artifact_manifest,
                    compiler=compiler,
                    resources=stage_resources,
                    cache=stage_cache,
                    progress_bar_supplier=progress_bar_supplier
                )
                skip_reason = stage.skip_reason(arguments)
                if skip_reason is None:
                    stage.invoker(arguments)
                elif stage_name == target_stage:
                    raise DirectUserMessageException(skip_reason)
                else:
                    logger.debug(f"Skipping stage '{stage_name}': {skip_reason}")
                    for resource in stage.output:
                        stage_resources[resource] = None
            
            for resource in stage.output:
                supply_resource(global_resources, stage_name, resource, stage_resources[resource])
        
        state.completed_stages.add(stage_name)

        logger.debug(f"Stage '{stage_name}' has ended")

    return state
