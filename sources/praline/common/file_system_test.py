from praline.common.exception import ProcessExecutionException
from praline.common.file_system import FileSystem

from io import BytesIO, TextIOWrapper
from unittest import TestCase
from unittest.mock import patch

import sys


logger_name = 'praline.common.file_system'


class FileSystemTest(TestCase):
    def setUp(self):
        self.file_system = FileSystem()
        self.terminal    = BytesIO()

    def run_script(self, script: str, **arguments):
        with patch('sys.stderr', TextIOWrapper(self.terminal, write_through=True)) as error:
            try:
                self.file_system.execute_and_fail_on_bad_return([sys.executable, '-c', script], **arguments)
            finally:
                error.detach()

    def test_error_output_is_displayed_and_logged(self):
        script = r"import sys; sys.stderr.write('\x1B[31mFAILED\x1B[0m Test\n  3 == 4\n'); sys.exit(1)"

        with self.assertLogs(logger_name, 'INFO') as logs, self.assertRaises(ProcessExecutionException) as context:
            self.run_script(script, interactive=True, log_error_output=True)

        self.assertEqual(context.exception.status, 1)
        self.assertEqual(self.terminal.getvalue().splitlines(), [b'\x1B[31mFAILED\x1B[0m Test', b'  3 == 4'])
        self.assertEqual(len(logs.records), 1)
        self.assertEqual(logs.records[0].levelname, 'INFO')
        self.assertTrue(logs.records[0].getMessage().endswith("wrote to standard error:\nFAILED Test\n  3 == 4"))

    def test_error_output_of_successful_command_is_not_a_failure(self):
        with self.assertLogs(logger_name, 'INFO') as logs:
            self.run_script("import sys; sys.stderr.write('warning')", interactive=True, log_error_output=True)

        self.assertEqual(self.terminal.getvalue(), b'warning')
        self.assertTrue(logs.records[0].getMessage().endswith("\nwarning"))

    def test_nothing_is_logged_without_error_output(self):
        with self.assertNoLogs(logger_name, 'INFO'):
            self.run_script("pass", interactive=True, log_error_output=True)

    def test_error_output_cannot_be_logged_if_not_interactive(self):
        self.assertRaises(ValueError, self.run_script, "pass", log_error_output=True)
