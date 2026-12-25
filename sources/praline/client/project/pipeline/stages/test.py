from praline.client.project.pipeline.stage_definition import StageArguments, stage
from praline.common.exception import TestProcessExecutionException, ProcessExecutionException

from argparse import REMAINDER
from typing import Optional


program_arguments = [
    {
        'name': '--arguments',
        'action': 'store',
        'nargs': REMAINDER,
        'dest': 'arguments',
        'help': "Forward arguments to the underlying executable being run. Be warned that all proceeding arguments "
            "are forwarded and are no longer used by praline!",
        'default': []
    }
]


def skip_reason(arguments: StageArguments) -> Optional[str]:
    service = arguments.resources['test_service']
    if service.executable_to_run == None:
        return "Cannot run tests because the test service executable is not set"
    if service.library_to_load == None:
        return "Cannot run tests because the test service library is not set"
    if service.service_name == None:
        return "Cannot run tests because the test service name is not set"
    return None


@stage(
    requirements=['project_directories', 'test_service'],
    output=['checks_passed'],
    exposed=True,
    skippable=True,
    program_arguments=program_arguments,
    skip_reason=skip_reason
)
def test(arguments: StageArguments):
    file_system       = arguments.file_system
    resources         = arguments.resources
    project_structure = arguments.project_structure
    program_arguments = arguments.program_arguments

    service = resources['test_service']

    try:
        file_system.execute_and_fail_on_bad_return(
            [service.executable_to_run, service.library_to_load, service.service_name] + program_arguments['byStage']['arguments'],
            add_to_library_path=[project_structure.external_libraries_root],
            interactive=True
        )
    except ProcessExecutionException as exception:
        raise TestProcessExecutionException(exception.status, exception.stdout, exception.stderror)

    resources['checks_passed'] = ['test']
