from praline.client.project.pipeline.program_arguments import (
    CommandNameConflictException, get_program_arguments, packages_command
)
from praline.client.project.pipeline.stage_definition import Stage
from praline.client.project.pipeline.stage_registry import get_stages
from praline.common import Architecture, Mode, Platform

from io import StringIO
from unittest import TestCase
from unittest.mock import patch


def parse(*arguments: str):
    with patch('sys.argv', ['praline.py', *arguments]):
        return get_program_arguments(get_stages())


class ProgramArgumentsTest(TestCase):
    def test_stage_command(self):
        arguments = parse('--mode', 'release', 'deploy', '--overwrite')

        self.assertEqual(arguments['command'], 'deploy')
        self.assertEqual(arguments['global']['running_stage'], 'deploy')
        self.assertEqual(arguments['global']['mode'], Mode.release)
        self.assertTrue(arguments['byStage']['deploy']['overwrite'])

    def test_skipped_stages(self):
        self.assertEqual(parse('package')['global']['skipped_stages'], [])
        self.assertEqual(parse('--skip=test', 'package')['global']['skipped_stages'], ['test'])
        self.assertEqual(parse('--skip=test,format', 'deploy')['global']['skipped_stages'], ['test', 'format'])
        self.assertEqual(parse('--skip=test', '--skip=format', 'deploy')['global']['skipped_stages'],
                         ['test', 'format'])

    def test_stages_that_cannot_be_skipped(self):
        for names in ['compile_main_sources', 'nonexistent', 'test,nonexistent', 'test,', '']:
            with self.subTest(names=names), patch('sys.stderr', new_callable=StringIO) as error:
                self.assertRaises(SystemExit, parse, f'--skip={names}', 'package')
                self.assertIn('cannot be skipped (choose from format, test, verify_release_commits)', error.getvalue())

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
                'mode': None,
            }
        })

    def test_packages_command_with_filters(self):
        arguments = parse('packages', '--organization', 'org', '--artifact', 'art', '--architecture', 'x64',
                          '--platform', 'linux', '--mode', 'debug')

        self.assertEqual(arguments['packages'], {
            'organization': 'org',
            'artifact': 'art',
            'architecture': Architecture.x64,
            'platform': Platform.linux,
            'compiler': None,
            'mode': Mode.debug,
        })

    def test_packages_command_rejects_unknown_mode(self):
        with patch('sys.stderr'), self.assertRaises(SystemExit):
            parse('packages', '--mode', 'fast')

    def test_stage_named_like_packages_command(self):
        stage = Stage(name=packages_command, requirements=[], output=[], program_arguments=[], exposed=True,
                      skippable=False, cacheable=True, skip_reason=lambda arguments: None,
                      invoker=lambda arguments: None)

        with patch('sys.argv', ['praline.py', packages_command]), self.assertRaises(CommandNameConflictException):
            get_program_arguments({packages_command: stage})
