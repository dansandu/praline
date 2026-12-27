from praline.client.project.pipeline.stage_definition import StageArguments
from praline.client.project.pipeline.stage_resources import StageResources
from praline.client.project.pipeline.stages.pull_dependencies import pull_dependencies
from praline.client.project.plugins import Plugin, read_plugin_index
from praline.common import (
    Architecture, ArtifactManifest, ArtifactPlugin, ArtifactType, ArtifactVersion, BuildMode, CompilerType,
    ExportedSymbols, Platform, PluginScope, plugin_interface_version
)
from praline.common.manifest_serialization import artifact_manifest_to_json
from praline.common.project_structure import ProjectStructure
from praline.common.testing.file_system_mock import ArchiveMock, FileSystemMock
from praline.common.testing.progress_bar_mock import ProgressBarSupplierMock

from os.path import basename, join
from unittest import TestCase


class RemoteProxyMock:
    def __init__(self, file_system, packages):
        self.file_system = file_system
        self.packages    = packages
        self.pulled      = []

    def solve_dependencies(self, artifact_manifest):
        return {package: 'hash' for package in self.packages}

    def pull_package(self, package_path):
        self.file_system.files[package_path] = ArchiveMock(self.packages[basename(package_path)])
        self.pulled.append(basename(package_path))


class PullDependenciesTest(TestCase):
    def test_plugin_index_is_written(self):
        manifest = ArtifactManifest(
            organization='org',
            artifact='art',
            version=ArtifactVersion.from_string('1.0.0'),
            build_mode=BuildMode.debug,
            architecture=Architecture.x64,
            platform=Platform.linux,
            compiler=CompilerType.gcc,
            exported_symbols=ExportedSymbols.explicit,
            artifact_type=ArtifactType.library,
            dependencies=[],
            plugins=(ArtifactPlugin('test.py', PluginScope.public), ArtifactPlugin('own.py', PluginScope.private))
        )

        project_structure = ProjectStructure('project', 'org', 'root')

        plugin_path = join('plugins', 'org', 'art', 'test.py')
        header_path = join('headers', 'org', 'ar2', 'a.hpp')

        file_system = FileSystemMock(directories={
            project_structure.external_packages_root,
            join(project_structure.external_root, 'plugins', 'org', 'art'),
            join(project_structure.external_root, 'headers', 'org', 'ar2'),
        })

        remote_proxy = RemoteProxyMock(file_system, {
            'org-art-x64-linux-gcc-debug-1.0.0.tar.gz': {'.manifest': artifact_manifest_to_json(manifest), plugin_path: b'plugin'},
            'org-ar2-x64-linux-gcc-debug-1.0.0.tar.gz': {'.manifest': b'', header_path: b'header'},
        })

        cache = {}

        # The packages are pulled only the first time but the index must be the same.
        for _ in range(2):
            with StageResources('pull_dependencies', {}, pull_dependencies.stage.output) as resources:
                pull_dependencies(StageArguments(
                    file_system=file_system,
                    project_structure=project_structure,
                    remote_proxy=remote_proxy,
                    resources=resources,
                    cache=cache,
                    progress_bar_supplier=ProgressBarSupplierMock(self, expected_resolution=2)
                ))

            self.assertEqual(read_plugin_index(file_system, project_structure.external_root), [
                Plugin('org', 'art', join(project_structure.external_root, plugin_path), plugin_interface_version)
            ])
            self.assertEqual(resources['external_headers'], [join(project_structure.external_root, header_path)])

        self.assertEqual(len(remote_proxy.pulled), 2)
