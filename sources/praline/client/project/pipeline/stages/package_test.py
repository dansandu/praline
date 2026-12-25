from praline.client.project.pipeline.stage_definition import StageArguments
from praline.client.project.pipeline.stage_resources import StageResources
from praline.client.project.pipeline.stages.package import package
from praline.common import (
    Architecture, ArtifactManifest, ArtifactPlugin, ArtifactType, ArtifactVersion, BuildMode, CompilerType,
    ExportedSymbols, Platform, PluginScope
)
from praline.common.package import read_artifact_manifest
from praline.common.project_structure import ProjectStructure
from praline.common.testing.file_system_mock import FileSystemMock
from praline.common.testing.progress_bar_mock import ProgressBarSupplierMock

from os.path import join
from unittest import TestCase


class PackageStageTest(TestCase):
    def test_public_plugins_are_packaged(self):
        artifact_manifest = ArtifactManifest(
            organization='org',
            artifact='art',
            version=ArtifactVersion.from_string('1.0.0'),
            build_mode=BuildMode.debug,
            architecture=Architecture.x64,
            platform=Platform.linux,
            compiler=CompilerType.gcc,
            exported_symbols=ExportedSymbols.explicit,
            artifact_type=ArtifactType.library,
            main_service=None,
            test_service=None,
            dependencies=[],
            plugins=(
                ArtifactPlugin('praline_plugins/test.py', PluginScope.public),
                ArtifactPlugin('praline_plugins/scenarios.py', PluginScope.private),
            )
        )

        project_structure = ProjectStructure('project', 'org', 'art')

        header = join(project_structure.main_sources_domain_root, 'a.hpp')

        file_system = FileSystemMock(
            directories={
                project_structure.packages_root,
                project_structure.main_sources_domain_root,
                join('project', 'praline_plugins'),
            },
            files={
                header: b'header',
                join('project', 'praline_plugins', 'test.py'): b'public plugin',
                join('project', 'praline_plugins', 'scenarios.py'): b'private plugin',
            }
        )

        with StageResources(
            stage='package',
            resources={
                'main_resources': [],
                'main_headers': [header],
                'generated_main_headers': [],
                'main_executable': None,
                'main_executable_symbols_table': None,
                'main_library': None,
                'main_library_interface': None,
                'main_library_symbols_table': None,
            },
            constrained_output=['package']
        ) as resources:
            package(StageArguments(
                file_system=file_system,
                artifact_manifest=artifact_manifest,
                project_structure=project_structure,
                resources=resources,
                progress_bar_supplier=ProgressBarSupplierMock(self, expected_resolution=3)
            ))

        members = file_system.files[resources['package']].members

        self.assertCountEqual(members, [
            '.manifest',
            join('headers', 'org', 'art', 'a.hpp'),
            join('plugins', 'org', 'art', 'praline_plugins/test.py'),
        ])
        self.assertEqual(members[join('plugins', 'org', 'art', 'praline_plugins/test.py')], b'public plugin')
        self.assertEqual(read_artifact_manifest(file_system, resources['package']), artifact_manifest)
