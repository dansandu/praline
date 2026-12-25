from praline.client.project.pipeline.stage_definition import StageArguments, stage
from praline.common.exception import MainProcessExecutionException, ProcessExecutionException

from argparse import REMAINDER
from typing import Optional


program_arguments = [
    {
        'name': '--arguments',
        'action': 'store',
        'nargs': REMAINDER,
        'dest': 'arguments',
        'help': "Forward arguments to the underlying executable being run. All proceeding arguments are forwarded "
            "and no longer used by praline!",
        'default': []
    }
]


def skip_reason(arguments: StageArguments) -> Optional[str]:
    if arguments.resources['main_executable'] == None:
        return "Artifact is not executable"
    return None


@stage(
    requirements=['project_directories', 'main_executable', 'checks_passed'],
    exposed=True, 
    program_arguments=program_arguments,
    skip_reason=skip_reason
)
def main(arguments: StageArguments):
    file_system       = arguments.file_system 
    resources         = arguments.resources
    project_structure = arguments.project_structure
    program_arguments = arguments.program_arguments['byStage']['arguments']

    main_executable = resources['main_executable']

    try:
        file_system.execute_and_fail_on_bad_return(
            [main_executable] + program_arguments,
            add_to_library_path=[project_structure.external_libraries_root],
            interactive=True
        )
    except ProcessExecutionException as exception:
        raise MainProcessExecutionException(exception.status, exception.stdout, exception.stderror)
