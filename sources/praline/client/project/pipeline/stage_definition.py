from praline.client.project.pipeline.stage_resources import StageResources
from praline.client.repository.remote_proxy import RemoteProxy
from praline.common import ArtifactManifest
from praline.common.exception import DirectUserMessageException
from praline.common.project_structure import ProjectStructure
from praline.common.compiling.compiler import Compiler
from praline.common.progress_bar import ProgressBarSupplier
from praline.common.file_system import FileSystem

from dataclasses import dataclass
from typing import Any, Callable, Dict, List


@dataclass(frozen=True)
class StageArguments:
    is_target_stage: bool = False
    file_system: FileSystem = None
    configuration: Dict[str, Any] = None
    program_arguments: Dict[str, Any] = None
    remote_proxy: RemoteProxy = None
    project_structure: ProjectStructure = None
    artifact_manifest: ArtifactManifest = None
    compiler: Compiler = None
    resources: StageResources = None
    cache: Dict[str, Any] = None
    progress_bar_supplier: ProgressBarSupplier = None

    def skipOrExceptionIf(self, condition, message, exception=DirectUserMessageException):
        if condition:
            if self.is_target_stage:
                raise exception(message)
            else:
                return True
        else:
            return False


@dataclass(frozen=True)
class Stage:
    name             : str
    requirements     : List[str]
    output           : List[str]
    program_arguments: List[Dict[str, Any]]
    exposed          : bool
    skippable        : bool
    cacheable        : bool
    invoker          : Callable[[StageArguments], None]


def stage(
    _function        : Callable[[StageArguments], None] = None,
    requirements     : List[str] = [],
    output           : List[str] = [],
    program_arguments: List[Dict[str, Any]] = [],
    exposed          : bool = False,
    skippable        : bool = False,
    cacheable        : bool = True
):
    """Attaches the stage definition to the function as its 'stage' attribute. The function is returned unchanged, so
    it can still be called directly. To be part of the pipeline, the stage must also be listed in get_stages.

    A skippable stage can be skipped by the user with the --skip flag. Its output is then set to None, so a stage must
    be skippable only if no other stage reads its output."""
    def decorator(function: Callable[[StageArguments], None]):
        function.stage = Stage(
            function.__name__, requirements, output, program_arguments, exposed, skippable, cacheable, function)
        return function

    if _function is None:
        return decorator
    return decorator(_function)
