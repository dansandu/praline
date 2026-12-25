from praline.client.project.pipeline.stage_resources import StageResources
from praline.client.repository.remote_proxy import RemoteProxy
from praline.common import ArtifactManifest
from praline.common.project_structure import ProjectStructure
from praline.common.compiling.compiler import Compiler
from praline.common.progress_bar import ProgressBarSupplier
from praline.common.file_system import FileSystem

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional


# Resources that can be supplied by any number of stages, including none. Each supplier sets the resource to a list and
# the stages requiring it receive the concatenated lists of all suppliers. Skipped suppliers don't contribute anything.
collected_resources = [
    'checks_passed',
    'generated_main_headers',
    'generated_main_sources',
    'generated_test_headers',
    'generated_test_sources',
]


@dataclass(frozen=True)
class StageArguments:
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


@dataclass(frozen=True)
class Stage:
    name             : str
    requirements     : List[str]
    output           : List[str]
    program_arguments: List[Dict[str, Any]]
    exposed          : bool
    skippable        : bool
    cacheable        : bool
    skip_reason      : Callable[[StageArguments], Optional[str]]
    invoker          : Callable[[StageArguments], None]
    supplier         : Optional[str] = None # The artifact whose plugin defines the stage, or None for praline stages.


def stage(
    _function        : Callable[[StageArguments], None] = None,
    requirements     : List[str] = [],
    output           : List[str] = [],
    program_arguments: List[Dict[str, Any]] = [],
    exposed          : bool = False,
    skippable        : bool = False,
    cacheable        : bool = True,
    skip_reason      : Callable[[StageArguments], Optional[str]] = lambda _: None
):
    """Attaches the stage definition to the function as its 'stage' attribute. The function is returned unchanged, so
    it can still be called directly. To be part of the pipeline, the stage must also be listed in get_stages or be
    defined by a plugin.

    A skippable stage can be skipped by the user with the --skip flag. Its output is then set to None, so a stage must
    be skippable only if no other stage reads its output, unless the output is one of the collected resources.

    The skip_reason function is called right before the stage, with the same arguments. If it returns None the stage
    runs, otherwise it returns the reason why the stage cannot run and the output is set to None. The reason is reported
    as an error if the stage was requested by the user."""
    def decorator(function: Callable[[StageArguments], None]):
        function.stage = Stage(
            function.__name__, requirements, output, program_arguments, exposed, skippable, cacheable,
            skip_reason, function)
        return function

    if _function is None:
        return decorator
    return decorator(_function)
