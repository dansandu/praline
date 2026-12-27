"""The interface used by plugins, which are python files that define stages. Plugins must import praline functionality
only from this module because the other modules can change at any time. For example:

    from praline.plugin import StageArguments, stage


    @stage(requirements=['main_library'], output=['checks_passed'], exposed=True)
    def check_library(arguments: StageArguments):
        arguments.resources['checks_passed'] = ['check_library']

The cache of the arguments keeps its values between runs. It's stored as JSON, so its keys must be strings and its
values must be supported by JSON.

Increment plugin_interface_version when a change to this module, or to the resources of the praline stages, can break
existing plugins."""
from praline.client.project.pipeline.stage_definition import StageArguments, stage
from praline.common import ArtifactType, BuildMode, Platform
from praline.common.artifact_files import find_executable, find_library
from praline.common.exception import DirectUserMessageException, ProcessExecutionException
from praline.common.file_system import (
    basename, directory_name, get_path_without_extension, is_subpath, join, relative_path
)


__all__ = [
    'ArtifactType',
    'BuildMode',
    'DirectUserMessageException',
    'Platform',
    'ProcessExecutionException',
    'StageArguments',
    'basename',
    'directory_name',
    'find_executable',
    'find_library',
    'get_path_without_extension',
    'is_subpath',
    'join',
    'relative_path',
    'stage',
]
