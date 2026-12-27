from praline.client.project.pipeline.program_arguments import (
    CommandNameConflictException, get_preliminary_arguments, get_program_arguments, packages_command
)
from praline.client.project.pipeline.stage_definition import Stage
from praline.client.project.pipeline.stage_registry import get_stages
from praline.common import Architecture, BuildMode, Platform

from dataclasses import replace
from io import StringIO
from unittest import TestCase
from unittest.mock import patch


def parse(*arguments: str):
    with patch('sys.argv', ['praline.py', *arguments]):
        return get_program_arguments(get_stages())


def parse_preliminary(*arguments: str):
    with patch('sys.argv', ['praline.py', *arguments]):
        return get_preliminary_arguments(get_stages())


class ProgramArgumentsTest(TestCase):
    def test_preliminary_arguments(self):
        for arguments, command, help, skipped_stages in [
            (['package'],                                       'package', False, []),
            (['--build-mode', 'release', 'plugin', '--x', 'y'], 'plugin',  False, []),
            (['--skip=format,plugin', 'deploy', '--overwrite'], 'deploy',  False, ['format']),
            (['plugin', '--help'],                              'plugin',  True,  []),
            (['main', '--arguments', '--help'],                 'main',    False, []),
        ]:
            with self.subTest(arguments=arguments):
                preliminary_arguments = parse_preliminary(*arguments)

                self.assertEqual(preliminary_arguments.command, command)
                self.assertEqual(preliminary_arguments.help, help)
                self.assertEqual(preliminary_arguments.global_arguments['skipped_stages'], skipped_stages)

    def test_preliminary_arguments_match_program_arguments(self):
        arguments = ['--build-mode=release', '--skip=format', '--compiler', 'gcc', 'package']

        global_arguments = parse(*arguments)['global']
        global_arguments.pop('running_stage')

        self.assertEqual(parse_preliminary(*arguments).global_arguments, global_arguments)

    def test_invalid_preliminary_arguments(self):
        for arguments in [[], ['--help'], ['-h', 'main'], ['--build-mode=fast', 'main'], ['--nonexistent', 'main'],
                          ['--skip=setup_project', 'main']]:
            with self.subTest(arguments=arguments):
                self.assertIsNone(parse_preliminary(*arguments))

    def test_help_message_with_plugins(self):
        stages = get_stages()
        stages['generate'] = replace(stages['setup_project'], name='generate', supplier='org-art')
        stages['check']    = replace(stages['main'], name='check', supplier='org-art')

        with patch('sys.argv', ['praline.py', '--help']), patch('sys.stdout', new_callable=StringIO) as output:
            self.assertRaises(SystemExit, get_program_arguments, stages, 'A notice.')

        self.assertIn('stages defined by plugins:\n  generate  org-art\n  check     org-art\n\nA notice.',
                      output.getvalue())
        self.assertRegex(output.getvalue(), r'Run the check stage and its requirements\.\s+Defined by\s+org-art')

    def test_stage_command(self):
        arguments = parse('--build-mode', 'release', 'deploy', '--overwrite')

        self.assertEqual(arguments['command'], 'deploy')
        self.assertEqual(arguments['global']['running_stage'], 'deploy')
        self.assertEqual(arguments['global']['build_mode'], BuildMode.release)
        self.assertTrue(arguments['byStage']['deploy']['overwrite'])

    def test_skipped_stages(self):
        self.assertEqual(parse('package')['global']['skipped_stages'], [])
        self.assertEqual(parse('--skip=format', 'package')['global']['skipped_stages'], ['format'])
        self.assertEqual(parse('--skip=verify_release_commits,format', 'deploy')['global']['skipped_stages'],
                         ['verify_release_commits', 'format'])
        self.assertEqual(parse('--skip=verify_release_commits', '--skip=format', 'deploy')['global']['skipped_stages'],
                         ['verify_release_commits', 'format'])

    def test_stages_that_cannot_be_skipped(self):
        for names in ['compile_main_sources', 'nonexistent', 'format,nonexistent', 'format,', '']:
            with self.subTest(names=names), patch('sys.stderr', new_callable=StringIO) as error:
                self.assertRaises(SystemExit, parse, f'--skip={names}', 'package')
                self.assertIn('cannot be skipped (choose from format, verify_release_commits)', error.getvalue())

    def test_packages_command_without_filters(self):
        arguments = parse('packages')

        self.assertEqual(arguments, {
            'command': packages_command,
            'packages': {
                'organization': None,
                'artifact': None,
                'architecture': None,
                'platform': None,
                'compiler': None,
                'build_mode': None,
            }
        })

    def test_packages_command_with_filters(self):
        arguments = parse('packages', '--organization', 'org', '--artifact', 'art', '--architecture', 'x64',
                          '--platform', 'linux', '--build-mode', 'debug')

        self.assertEqual(arguments['packages'], {
            'organization': 'org',
            'artifact': 'art',
            'architecture': Architecture.x64,
            'platform': Platform.linux,
            'compiler': None,
            'build_mode': BuildMode.debug,
        })

    def test_packages_command_rejects_unknown_build_mode(self):
        with patch('sys.stderr'), self.assertRaises(SystemExit):
            parse('packages', '--build-mode', 'fast')

    def test_stage_named_like_packages_command(self):
        stage = Stage(name=packages_command, requirements=[], output=[], program_arguments=[], exposed=True,
                      skippable=False, cacheable=True, skip_reason=lambda arguments: None,
                      invoker=lambda arguments: None)

        with patch('sys.argv', ['praline.py', packages_command]), self.assertRaises(CommandNameConflictException):
            get_program_arguments({packages_command: stage})
