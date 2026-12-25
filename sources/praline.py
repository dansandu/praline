#!/usr/bin/env python3
from praline.client.project.pipeline.orchestration import invoke_stage, requires_dependencies
from praline.client.project.pipeline.program_arguments import (
    get_preliminary_arguments, get_program_arguments, packages_command
)
from praline.client.project.pipeline.stage_registry import get_stages
from praline.client.project.plugins import get_installed_stages, get_project_stages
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

        file_system  = FileSystem()
        stages       = get_stages()
        remote_proxy = RemoteProxy(file_system, configuration['remote-repository'])

        # The dependencies must be pulled before parsing the program arguments because their plugins can define stages.
        # This is avoided whenever possible, so that help and commands such as clean and packages work offline.
        preliminary_arguments = get_preliminary_arguments(stages)

        if preliminary_arguments is None or preliminary_arguments.command == packages_command:
            pull_dependencies = False
        elif preliminary_arguments.help:
            pull_dependencies = preliminary_arguments.command not in get_installed_stages(file_system, stages)[0]
        else:
            pull_dependencies = requires_dependencies(
                preliminary_arguments.command, stages, preliminary_arguments.global_arguments['skipped_stages'])

        if not pull_dependencies:
            stages, notice    = get_installed_stages(file_system, stages)
            program_arguments = get_program_arguments(stages, notice)

            if program_arguments['command'] == packages_command:
                for package in filter_packages(remote_proxy.list_packages(), program_arguments['packages']):
                    print(package)
                return 0
        else:
            program_arguments = {'global': preliminary_arguments.global_arguments, 'byStage': {}}

        try:
            project_directory = file_system.get_working_directory()
            pralinefile_path  = join(project_directory, 'Pralinefile')
            pralinefile = read_pralinefile(file_system, pralinefile_path)
        except FileNotFoundError as e:
            raise FileNotFoundError(f"Pralinefile was not found in the working directory {project_directory}") from e

        compiler = get_compiler(file_system, configuration, program_arguments, pralinefile)
        project_structure = compiler.project_structure
        artifact_manifest = compiler.artifact_manifest

        state = None

        if pull_dependencies:
            state = invoke_stage(
                file_system,
                configuration,
                program_arguments,
                remote_proxy,
                project_structure,
                artifact_manifest,
                compiler,
                'pull_dependencies',
                stages
            )
            stages            = get_project_stages(file_system, stages, project_structure, pralinefile)
            program_arguments = get_program_arguments(stages)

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
            stages,
            state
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
