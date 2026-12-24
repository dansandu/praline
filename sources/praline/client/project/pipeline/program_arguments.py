from argparse import ArgumentParser, ArgumentTypeError
from praline.client.project.pipeline.stage_definition import Stage
from praline.common import Architecture, ArtifactType, CompilerType, ExportedSymbols, BuildMode, Platform
from typing import Any, Dict, List


packages_command = 'packages'


packages_program_arguments = [
    {
        'name'   : '--organization',
        'dest'   : 'package_organization',
        'field'  : 'organization',
        'metavar': 'ORGANIZATION',
        'type'   : str,
        'help'   : "List only the packages of the given organization."
    },
    {
        'name'   : '--artifact',
        'dest'   : 'package_artifact',
        'field'  : 'artifact',
        'metavar': 'ARTIFACT',
        'type'   : str,
        'help'   : "List only the packages of the given artifact."
    },
    {
        'name'   : '--architecture',
        'dest'   : 'package_architecture',
        'field'  : 'architecture',
        'type'   : Architecture,
        'choices': list(Architecture),
        'help'   : "List only the packages built for the given architecture."
    },
    {
        'name'   : '--platform',
        'dest'   : 'package_platform',
        'field'  : 'platform',
        'type'   : Platform,
        'choices': list(Platform),
        'help'   : "List only the packages built for the given platform."
    },
    {
        'name'   : '--compiler',
        'dest'   : 'package_compiler',
        'field'  : 'compiler',
        'type'   : CompilerType,
        'choices': list(CompilerType),
        'help'   : "List only the packages built with the given compiler."
    },
    {
        'name'   : '--build-mode',
        'dest'   : 'package_build_mode',
        'field'  : 'build_mode',
        'type'   : BuildMode,
        'choices': list(BuildMode),
        'help'   : "List only the packages built in the given build mode."
    },
]


class CommandNameConflictException(Exception):
    pass


def parse_skipped_stages(names: str, skippable_stages: List[str]) -> List[str]:
    skipped_stages = names.split(',')
    for name in skipped_stages:
        if name not in skippable_stages:
            raise ArgumentTypeError(
                f"stage '{name}' cannot be skipped (choose from {', '.join(skippable_stages)})")
    return skipped_stages


def get_program_arguments(stages: Dict[str, Stage]) -> Dict[str, Any]:
    skippable_stages = [name for name, stage in stages.items() if stage.skippable]
    schema = {
        'global': [
            {
                'name'   : '--skip',
                'dest'   : 'skipped_stages',
                'action' : 'extend',
                'type'   : lambda names: parse_skipped_stages(names, skippable_stages),
                'default': [],
                'metavar': 'STAGE[,STAGE...]',
                'help'   : "Skip the given stages and the requirements needed only by them. Not recommended! The " +
                    f"stages that can be skipped are: {', '.join(skippable_stages)}."
            },
            {
                'name'   : '--artifact-type',
                'dest'   : 'artifact_type',
                'type'   : ArtifactType,
                'choices': list(ArtifactType),
                'help'  : "The artifact type can be either an executable or a shared library. In case of an " +
                    "executable, the main function entry point is supplied by the executable.cpp file. Overrides " +
                    "Pralinefile artifact_type."
            },
            {
                'name'   : '--build-mode',
                'dest'   : 'build_mode',
                'type'   : BuildMode,
                'choices': list(BuildMode),
                'help'  : "The debug mode generates debug symbols but doesn't optimize the code. The release mode " +
                    "doesn't generate debug symbols but does optimize the code. Overrides Pralinefile build_modes."
            },
            {
                'name'   : '--architecture',
                'dest'   : 'architecture',
                'type'   : Architecture,
                'choices': list(Architecture),
                'help'  : "Sets the target architecture for the artifact. Overrides Pralinefile architecture."
            },
            {
                'name'   : '--platform',
                'dest'   : 'platform',
                'type'   : Platform,
                'choices': list(Platform),
                'help'  : "Sets the target platform for the artifact. Overrides Pralinefile platform."
            },
            {
                'name'   : '--compiler',
                'dest'   : 'compiler',
                'type'   : CompilerType,
                'choices': list(CompilerType),
                'help'  : "Sets the target compiler for the artifact. Overrides Pralinefile compiler. If multiple " +
                    "compilers are set then the best match is chosen for the platform (e.g. gcc for linux, msvc " +
                    "for windows, etc.)."
            },
            {
                'name'   : '--exported-symbols',
                'dest'   : 'exported_symbols',
                'type'   : ExportedSymbols,
                'choices': list(ExportedSymbols),
                'help'   : "If set to explicit then only symbols marked with the <ORGANIZATION>_<ARTIFACT>_EXPORT " +
                    "macro from library_export.hpp are exported, otherwise all symbols are exported. Overrides " +
                    "Pralinefile exported_symbols."
            },
            {
                'name'  : '--main-service-executable-to-run',
                'dest'  : 'main_service_executable_to_run',
                'type'   : str,
                'help'  : 'The artifact used to run services for the main application.'
            },
            {
                'name'  : '--main-service-library-to-load',
                'dest'  : 'main_service_library_to_load',
                'type'   : str,
                'help'  : 'The name of the service to be run by the main service runner.'
            },
            {
                'name'  : '--main-service-name',
                'dest'  : 'main_service_name',
                'type'   : str,
                'help'  : 'The name of the service to be run by the main service runner.'
            },
            {
                'name'  : '--test-service-executable-to-run',
                'dest'  : 'test_service_executable_to_run',
                'type'   : str,
                'help'  : 'The artifact used to run services for the test application.'
            },
            {
                'name'  : '--test-service-library-to-load',
                'dest'  : 'test_service_library_to_load',
                'type'   : str,
                'help'  : 'The name of the service to be run by the test service runner.'
            },
            {
                'name'  : '--test-service-name',
                'dest'  : 'test_service_name',
                'type'   : str,
                'help'  : 'The name of the service to be run by the test service runner.'
            },
        ],
        'byStage': {name : stage.program_arguments for name, stage in stages.items() if stage.exposed}
    }
    
    parser = ArgumentParser(description="A simple way to build and manage C++ dependencies.")
    for argument in schema['global']:
        parser.add_argument(argument['name'], **{k : v for k, v in argument.items() if k != 'name' and k != 'key'})
    
    command_subparser = parser.add_subparsers(title='command', dest='command', required=True)
    for name, stage in stages.items():
        if stage.exposed:
            if name == packages_command:
                raise CommandNameConflictException(f"stage '{name}' conflicts with the '{packages_command}' command")
            stage_parser = command_subparser.add_parser(name, help=f"Run the {name} stage and its requirements.")
            for argument in schema['byStage'][name]:
                stage_parser.add_argument(argument['name'], **{k : v for k, v in argument.items() if k != 'name'})

    packages_parser = command_subparser.add_parser(
        packages_command,
        help="List the packages in the remote repository. Doesn't need a Pralinefile."
    )
    for argument in packages_program_arguments:
        packages_parser.add_argument(argument['name'], **{k : v for k, v in argument.items()
                                                          if k != 'name' and k != 'field'})

    parsed_arguments = parser.parse_args().__dict__
    command = parsed_arguments['command']
    if command == packages_command:
        return {
            'command': command,
            'packages': {argument['field'] : parsed_arguments[argument['dest']]
                         for argument in packages_program_arguments}
        }

    arguments = {
        'command': command,
        'global': {argument['dest'] : parsed_arguments[argument['dest']] for argument in schema['global']},
        'byStage': {}
    }
    arguments['global']['running_stage'] = running_stage = command
    for stage, argument in schema['byStage'].items():
        if stage == running_stage:
            arguments['byStage'][stage] = {a['dest'] : parsed_arguments[a['dest']] for a in schema['byStage'][stage]}
        else:
            arguments['byStage'][stage] = {a['dest'] : a['default'] for a in schema['byStage'][stage]}

    return arguments
