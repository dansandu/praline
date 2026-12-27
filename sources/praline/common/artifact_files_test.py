from praline.common import CompilerType
from praline.common.artifact_files import find_executable, find_library
from praline.common.compiling.compiler_factory import get_compiling_strategy_supplier

from os.path import join
from types import SimpleNamespace
from unittest import TestCase


class ArtifactFilesTest(TestCase):
    def test_find_artifact_files(self):
        for compiler_type in CompilerType:
            with self.subTest(compiler_type=compiler_type):
                yield_descriptor = get_compiling_strategy_supplier(compiler_type).get_yield_descriptor()

                compiler = SimpleNamespace(
                    compiler_strategy=SimpleNamespace(get_yield_descriptor=lambda: yield_descriptor))

                identifiers = [f'org-{artifact}-x64-linux-{compiler_type}-debug-1.0.0' for artifact in ['art2', 'art']]
                libraries   = [join('external', yield_descriptor.get_library_and_symbols_table(identifier)[0])
                               for identifier in identifiers]
                executables = [join('external', yield_descriptor.get_executable_and_symbols_table(identifier)[0])
                               for identifier in identifiers]

                self.assertEqual(find_library(compiler, 'org', 'art', libraries), libraries[1])
                self.assertEqual(find_executable(compiler, 'org', 'art', executables), executables[1])
                self.assertIsNone(find_library(compiler, 'org', 'ar', libraries))
                self.assertIsNone(find_executable(compiler, 'org', 'art', []))
