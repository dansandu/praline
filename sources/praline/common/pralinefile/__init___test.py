from praline.common import (
    Architecture, ArtifactVersion, ArtifactType, CompilerType, DependencyScope, DependencyVersion, ExportedSymbols, 
    BuildMode, Platform, PluginScope
)
from praline.common.pralinefile import read_pralinefile
from praline.common.testing.file_system_mock import FileSystemMock 

from unittest import TestCase


class PralinefileTest(TestCase):
    def test_pralinefile_with_mandatory_fields_only(self):
        file_system = FileSystemMock(
            files={
                'Pralinefile': b"""\
                    organization: another_organization
                    artifact: another_artifact
                    version: 7.3.4.SNAPSHOT
                    dependencies:
                    - organization: dansandu
                      artifact: service_runner
                      version: 3.5.5
                    """
            }
        )

        expected_pralinefile = {
            'organization': 'another_organization',
            'artifact': 'another_artifact',
            'version': ArtifactVersion.from_string('7.3.4.SNAPSHOT'),
            'platforms': list(Platform),
            'architectures': list(Architecture),
            'build_modes': list(BuildMode),
            'compilers': list(CompilerType),
            'exported_symbols': ExportedSymbols.explicit,
            'artifact_type': ArtifactType.library,
            'dependencies': [
                {
                    'organization': 'dansandu',
                    'artifact': 'service_runner',
                    'scope': DependencyScope.main,
                    'version': DependencyVersion.from_string('3.5.5')
                }
            ],
            'plugins': []
        }

        actual_pralinefile = read_pralinefile(file_system, 'Pralinefile')

        self.assertEqual(actual_pralinefile, expected_pralinefile)


    def test_pralinefile_with_all_fields(self):
        file_system = FileSystemMock(
            files={
                'Pralinefile': b"""\
                    organization: another_organization2
                    artifact: another_artifact2
                    version: 7.3.4
                    architectures: [arm, x32]
                    platforms: [linux, windows]
                    build_modes: [release]
                    compilers: [gcc, clang]
                    exported_symbols: all
                    artifact_type: executable
                    dependencies:
                    - organization: org
                      artifact: art
                      scope: test
                      version: 3.5.5.SNAPSHOT
                    plugins:
                    - source: praline_plugins/test.py
                      scope: public
                    """
            }
        )

        expected_pralinefile = {
            'organization': 'another_organization2',
            'artifact': 'another_artifact2',
            'version': ArtifactVersion.from_string('7.3.4'),
            'platforms': [Platform.linux, Platform.windows],
            'architectures': [Architecture.arm, Architecture.x32],
            'build_modes': [BuildMode.release],
            'compilers': [CompilerType.gcc, CompilerType.clang],
            'exported_symbols': ExportedSymbols.all,
            'artifact_type': ArtifactType.executable,
            'dependencies': [
                {
                    'organization': 'org',
                    'artifact': 'art',
                    'scope': DependencyScope.test,
                    'version': DependencyVersion.from_string('3.5.5.SNAPSHOT')
                }
            ],
            'plugins': [
                {
                    'source': 'praline_plugins/test.py',
                    'scope': PluginScope.public
                }
            ]
        }

        actual_pralinefile = read_pralinefile(file_system, 'Pralinefile')

        self.assertEqual(actual_pralinefile, expected_pralinefile)
