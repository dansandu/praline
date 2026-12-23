from praline.client.project.pipeline.orchestration import create_pipeline
from praline.client.project.pipeline.stage_registry import get_stages

from unittest import TestCase


class StageRegistryTest(TestCase):
    def test_get_stages(self):
        expected_stages = {
            'clean', 
            'compile_main_executable',
            'compile_main_sources', 
            'compile_test_executable',
            'compile_test_sources', 
            'deploy', 
            'format', 
            'generate_main_farseer_cpp_sources',
            'generate_test_farseer_cpp_sources',
            'link_main_executable', 
            'link_main_library', 
            'link_test_executable',
            'link_test_library', 
            'load_clang_format', 
            'load_project_files',
            'load_test_service',
            'main',
            'package', 
            'pull_dependencies', 
            'setup_project', 
            'test', 
            'verify_release_commits',
        }

        stages = get_stages()

        actual_stages = set(stages.keys())

        self.assertEqual(actual_stages, expected_stages)

    def test_release_commits_are_verified_before_project_setup(self):
        pipeline = create_pipeline('package', get_stages())

        self.assertEqual(pipeline[:2], ['verify_release_commits', 'setup_project'])
