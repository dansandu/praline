from praline.client.project.pipeline.stage_definition import StageArguments
from praline.client.project.pipeline.stage_resources import StageResources
from praline.client.project.pipeline.stages.load_test_service import load_test_service
from praline.common import ArtifactPrefix, ServiceConfiguration
from praline.common.compiling.gcc import GccYieldDescriptor

from os.path import join
from types import SimpleNamespace
from unittest import TestCase


runner_executable = join('external', 'org-runner-x64-linux-gcc-debug-1.0.0.out')
main_executable   = join('target', 'org-art-x64-linux-gcc-debug-1.0.0.SNAPSHOT.out')
test_executable   = join('target', 'org-art-x64-linux-gcc-debug-1.0.0.SNAPSHOT.test.out')
external_library  = join('external', 'liborg-other-x64-linux-gcc-debug-1.0.0.so')
test_library      = join('target', 'liborg-art-x64-linux-gcc-debug-1.0.0.SNAPSHOT.test.so')


class LoadTestServiceStageTest(TestCase):
    def load(self, executable_to_run: str, library_to_load: str, **resources) -> ServiceConfiguration:
        def prefix(value: str):
            return ArtifactPrefix(value) if value != None else None

        test_service = ServiceConfiguration(prefix(executable_to_run), prefix(library_to_load), 'service')

        with StageResources(
            stage='load_test_service',
            resources={
                'project_directories': True,
                'external_executables': [runner_executable],
                'external_libraries': [external_library],
                'main_executable': main_executable,
                'test_executable': test_executable,
                'test_library': test_library,
                **resources
            },
            constrained_output=['test_service']
        ) as stage_resources:
            load_test_service(StageArguments(
                artifact_manifest=SimpleNamespace(test_service=test_service),
                compiler=SimpleNamespace(
                    compiler_strategy=SimpleNamespace(get_yield_descriptor=lambda: GccYieldDescriptor())),
                resources=stage_resources
            ))
        return stage_resources['test_service']

    def test_external_artifacts(self):
        self.assertEqual(self.load('org-runner', 'org-other'),
                         ServiceConfiguration(runner_executable, external_library, 'service'))

    def test_main_executable(self):
        self.assertEqual(self.load('org-art', None),
                         ServiceConfiguration(main_executable, test_library, 'service'))

    def test_test_artifacts(self):
        self.assertEqual(self.load('test:org-art', 'test:org-art'),
                         ServiceConfiguration(test_executable, test_library, 'service'))

    def test_default_artifacts(self):
        self.assertEqual(self.load(None, None), ServiceConfiguration(test_executable, test_library, 'service'))

    def test_missing_artifacts(self):
        self.assertEqual(
            self.load('org-art', 'test:org-art', main_executable=None, test_executable=None, test_library=None),
            ServiceConfiguration(None, None, 'service'))
