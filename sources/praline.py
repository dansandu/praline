#!/usr/bin/env python3
from praline.client.project.pipeline.orchestration import invoke_stage
from praline.client.project.pipeline.program_arguments import get_program_arguments, packages_command
from praline.client.project.pipeline.stage_registry import get_stages
from praline.client.repository.remote_proxy import RemoteProxy
from praline.common.configuration import get_compiler, read_configuration
from praline.common.exception import DirectUserMessageException
from praline.common.file_system import FileSystem, join
from praline.common.logging_configuration import configure_logging
from praline.common.package import filter_packages
from praline.common.pralinefile import read_pralinefile

import logging
import traceback


logger = logging.getLogger(__name__)


def main() -> int:
    try:
        configuration = read_configuration('praline-client.config')
        configure_logging(configuration)

        file_system       = FileSystem()
        stages            = get_stages()
        program_arguments = get_program_arguments(stages)
        remote_proxy      = RemoteProxy(file_system, configuration['remote-repository'])

        if program_arguments['command'] == packages_command:
            for package in filter_packages(remote_proxy.list_packages(), program_arguments['packages']):
                print(package)
            return 0

        try:
            project_directory = file_system.get_working_directory()
            pralinefile_path  = join(project_directory, 'Pralinefile')
            pralinefile = read_pralinefile(file_system, pralinefile_path)
        except FileNotFoundError as e:
            raise FileNotFoundError(f"Pralinefile was not found in the working directory {project_directory}") from e

        compiler = get_compiler(file_system, configuration, program_arguments, pralinefile)
        project_structure = compiler.project_structure
        artifact_manifest = compiler.artifact_manifest

        stage = program_arguments['global']['running_stage']

        invoke_stage(
            file_system, 
            configuration, 
            program_arguments, 
            remote_proxy, 
            project_structure, 
            artifact_manifest, 
            compiler, 
            stage, 
            stages
        )

        return 0

    except DirectUserMessageException as exception:
        logger.error(f"{type(exception).__name__} {exception}")
        return -1
    except Exception:
        traceback.print_exc()
        return -1


if __name__ == '__main__':
    exit(main())
