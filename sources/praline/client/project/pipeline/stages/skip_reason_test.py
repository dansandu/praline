from praline.client.project.pipeline.stage_definition import StageArguments
from praline.client.project.pipeline.stage_registry import get_stages
from praline.common import ServiceConfiguration

from typing import Any
from unittest import TestCase


class SkipReasonTest(TestCase):
    def get_skip_reason(self, stage: str, resource: str, value: Any) -> str:
        return get_stages()[stage].skip_reason(StageArguments(resources={resource: value}))

    def test_stages_that_need_a_resource(self):
        for stage, resource, value, missing_value, reason in [
            ('compile_main_executable', 'main_executable_source', 'a.cpp', None, 'no main executable source'),
            ('compile_test_executable', 'test_executable_source', 'a.cpp', None, 'no test executable source'),
            ('link_main_executable',    'main_executable_object', 'a.o',   None, 'no main executable object'),
            ('link_test_executable',    'test_executable_object', 'a.o',   None, 'no test executable object'),
            ('link_main_library',       'main_objects',           ['a.o'], [],   'no main object files'),
            ('link_test_library',       'test_objects',           ['a.o'], [],   'no test object files'),
            ('main',                    'main_executable',        'a.out', None, 'not executable'),
        ]:
            with self.subTest(stage=stage):
                self.assertIsNone(self.get_skip_reason(stage, resource, value))
                self.assertIn(reason, self.get_skip_reason(stage, resource, missing_value))

    def test_test_stage(self):
        for executable, library, name, reason in [
            (None,    'a.so', 'service', 'executable is not set'),
            ('a.out', None,   'service', 'library is not set'),
            ('a.out', 'a.so', None,      'name is not set'),
        ]:
            with self.subTest(reason=reason):
                self.assertIn(reason, self.get_skip_reason(
                    'test', 'test_service', ServiceConfiguration(executable, library, name)))

        self.assertIsNone(self.get_skip_reason(
            'test', 'test_service', ServiceConfiguration('a.out', 'a.so', 'service')))
