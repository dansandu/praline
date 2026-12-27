from praline.common import (Architecture, ArtifactManifest, ArtifactVersion, ArtifactType, ArtifactDependency, 
                            CompilerType, ExportedSymbols, BuildMode, DependencyScope, DependencyVersion, Platform)
from praline.common.package import (ArtifactCyclicDependenciesError, InvalidManifestFileError,
                                    UnsatisfiableArtifactDependenciesError, UnsatisfiableArtifactDependencyError,
                                    filter_packages, get_matching_package, read_artifact_manifest,
                                    split_package_version,
                                    clean_up_package, get_package_contents, unpack,
                                    write_artifact_manifest, get_packages_from_directory,
                                    get_transitive_package_dependencies_from_archive, get_package_dependencies_recursively)
from praline.common.testing.file_system_mock import ArchiveMock, FileSystemMock

import pickle
from typing import Dict, List, Tuple
from os.path import join
from unittest import TestCase


class PackageTest(TestCase):
    def test_write_artifact_manifest(self):
        file_system = FileSystemMock(
            directories={
                'target'
            }
        )

        expected_artifact_manifest = ArtifactManifest(
            organization='org',
            artifact='art',
            version=ArtifactVersion.from_string('7.5.2'),
            build_mode=BuildMode.debug,
            architecture=Architecture.x64,
            platform=Platform.linux,
            compiler=CompilerType.gcc,
            exported_symbols=ExportedSymbols.explicit,
            artifact_type=ArtifactType.library,
            dependencies=[
                ArtifactDependency(
                    organization='org2',
                    artifact='art2',
                    version=DependencyVersion.from_string('1.2.4.SNAPSHOT'),
                    scope=DependencyScope.main
                )
            ]
        )

        manifest_file = join('target', '.manifest')

        write_artifact_manifest(file_system, manifest_file, expected_artifact_manifest)

        self.assertIn(manifest_file, file_system.files)

        artifact_manifest = pickle.loads(file_system.files[manifest_file])

        self.assertEqual(artifact_manifest, expected_artifact_manifest)

    def test_read_artifact_manifest(self):
        expected_artifact_manifest = ArtifactManifest(
            organization='org',
            artifact='art',
            version=ArtifactVersion.from_string('7.5.2'),
            build_mode=BuildMode.debug,
            architecture=Architecture.x64,
            platform=Platform.linux,
            compiler=CompilerType.gcc,
            exported_symbols=ExportedSymbols.explicit,
            artifact_type=ArtifactType.library,
            dependencies=[
                ArtifactDependency(
                    organization='org2',
                    artifact='art2',
                    version=DependencyVersion.from_string('1.2.4.SNAPSHOT'),
                    scope=DependencyScope.main
                )
            ]
        )

        package_path = join('target', expected_artifact_manifest.get_package_file_name())

        file_system = FileSystemMock(
            files={
                package_path: ArchiveMock({
                    '.manifest': pickle.dumps(expected_artifact_manifest)
                })
            },
            directories={
                'target'
            }
        )

        artifact_manifest = read_artifact_manifest(file_system, package_path)

        self.assertEqual(artifact_manifest, expected_artifact_manifest)

    def test_read_invalid_manifest_file(self):
        package_path = join('target', 'org-art-x64-windows-msvc-release-2.13.9.tar.gz')

        file_system = FileSystemMock(
            files={
                package_path: ArchiveMock({
                    '.manifest': pickle.dumps("Not a manifest file!")
                })
            },
            directories={
                'target'
            }
        )

        self.assertRaises(InvalidManifestFileError, read_artifact_manifest, file_system, package_path)

    def test_read_artifact_manifest_without_plugins_field(self):
        artifact_manifest = create_manifest('art', '1.0.0', [])

        # Older manifests were pickled without the plugins field.
        object.__delattr__(artifact_manifest, 'plugins')

        package_path = join('packages', 'org-art-x64-linux-gcc-debug-1.0.0.tar.gz')

        file_system = FileSystemMock(
            directories={'packages'},
            files={package_path: ArchiveMock({'.manifest': pickle.dumps(artifact_manifest)})}
        )

        self.assertEqual(read_artifact_manifest(file_system, package_path).plugins, ())

    def test_unpack_and_clean_up_plugins(self):
        package_path = join('external', 'packages', 'org-art-x64-linux-gcc-debug-1.0.0.tar.gz')
        plugin_path  = join('external', 'plugins', 'org', 'art', 'test.py')
        other_path   = join('external', 'plugins', 'org', 'ar2', 'test.py')

        file_system = FileSystemMock(
            directories={
                join('external', 'packages'),
                join('external', 'plugins', 'org', 'art'),
                join('external', 'plugins', 'org', 'ar2'),
            },
            files={
                package_path: ArchiveMock({'.manifest': b'', join('plugins', 'org', 'art', 'test.py'): b'plugin'}),
                other_path: b'other plugin',
            }
        )

        self.assertEqual(unpack(file_system, package_path, 'external')['plugins'], [plugin_path])
        self.assertEqual(get_package_contents(file_system, package_path, 'external')['plugins'], [plugin_path])
        self.assertEqual(file_system.files[plugin_path], b'plugin')

        clean_up_package(file_system, package_path, 'external')

        self.assertEqual(file_system.files, {other_path: b'other plugin'})

    def test_read_manifest_file_of_incompatible_version(self):
        package_path = join('packages', 'org-art-x64-linux-gcc-debug-1.0.0.tar.gz')

        # Pickled reference to a class that no longer exists.
        for manifest in [b'cpraline.common\nRemovedClass\n.', b'cpraline.removed_module\nRemovedClass\n.']:
            with self.subTest(manifest=manifest):
                file_system = FileSystemMock(
                    directories={'packages'}, files={package_path: ArchiveMock({'.manifest': manifest})})

                self.assertRaisesRegex(
                    InvalidManifestFileError, 'deploy it again', read_artifact_manifest, file_system, package_path)

    def test_split_package_version(self):
        identifier, version = split_package_version(
            'org-art-x64-windows-msvc-release-12.4.0.SNAPSHOT20210125115010123.tar.gz')

        self.assertEqual(identifier, 'org-art-x64-windows-msvc-release')
        self.assertEqual(version, '12.4.0.SNAPSHOT20210125115010123')

    def test_get_matching_package(self):
        candidates = [
            'org-art-x64-linux-gcc-debug-12.4.0.SNAPSHOT20230120115015006.tar.gz',
            'org-art-x64-linux-gcc-debug-12.4.0.tar.gz',
            'org-art-x64-linux-gcc-debug-12.4.0.SNAPSHOT20230120115015007.tar.gz',
            'org-art-x64-linux-gcc-debug-12.4.1.SNAPSHOT20230120115015003.tar.gz',
            'org-art-x64-linux-gcc-debug-12.4.1.tar.gz',
            'or2-ar2-x64-linux-gcc-debug-12.4.0.SNAPSHOT20230120115015005.tar.gz',
            'or2-ar2-x64-linux-gcc-debug-12.4.0.tar.gz',
            'org-art-x64-linux-gcc-debug-12.5.0.SNAPSHOT20230120115015001.tar.gz',
            'org-art-x64-linux-gcc-debug-12.5.0.SNAPSHOT20230120115015009.tar.gz',
            'org-art-x64-linux-gcc-debug-12.5.0.SNAPSHOT20230120115015002.tar.gz',
            'org-art-x64-linux-gcc-debug-13.5.0.tar.gz',
        ]

        expectations = {
            'org-art-x64-linux-gcc-debug-12.4.0.SNAPSHOT.tar.gz': 'org-art-x64-linux-gcc-debug-12.4.0.tar.gz',
            'org-art-x64-linux-gcc-debug-12.4.0.tar.gz': 'org-art-x64-linux-gcc-debug-12.4.0.tar.gz',
            'org-art-x64-linux-gcc-debug-12.5.0.SNAPSHOT.tar.gz':
                'org-art-x64-linux-gcc-debug-12.5.0.SNAPSHOT20230120115015009.tar.gz',
            'org-art-x64-linux-gcc-debug-12.5.0.tar.gz': None,
            'org-art-x64-linux-gcc-debug-12.6.0.SNAPSHOT.tar.gz': None,
        }

        for dependency, expected_package in expectations.items():
            self.assertEqual(get_matching_package(dependency, candidates), expected_package, dependency)

    def test_get_packages_from_directory(self):
        file_system = FileSystemMock(
            files={
                join('packages', 'org-art-x64-linux-gcc-debug-12.4.0.SNAPSHOT20230120115015006.tar.gz'): b'',
                join('packages', 'org-art-x64-linux-gcc-debug-12.4.0.tar.gz'): b'',
                join('packages', 'not-a-package.tar.gz'): b'',
            },
            directories={'packages'}
        )

        packages = get_packages_from_directory(file_system, 'packages')

        expected_packages = {
            'org-art-x64-linux-gcc-debug-12.4.0.SNAPSHOT20230120115015006.tar.gz',
            'org-art-x64-linux-gcc-debug-12.4.0.tar.gz'
        }

        self.assertCountEqual(packages, expected_packages)

    def test_filter_packages(self):
        packages = [
            'org-art-x64-linux-gcc-debug-10.0.0.tar.gz',
            'org-art-x64-linux-gcc-release-2.0.0.tar.gz',
            'org-art-x64-linux-gcc-debug-2.0.0.tar.gz',
            'org-art-x64-linux-gcc-debug-2.0.0.SNAPSHOT20230120115015006.tar.gz',
            'org-art-x64-windows-msvc-debug-2.0.0.tar.gz',
            'org-ar2-arm-linux-clang-debug-1.0.0.tar.gz',
            'or2-art-x64-linux-gcc-debug-1.0.0.tar.gz',
            'not-a-package.tar.gz',
        ]

        expectations = [
            (
                {},
                [
                    'or2-art-x64-linux-gcc-debug-1.0.0.tar.gz',
                    'org-ar2-arm-linux-clang-debug-1.0.0.tar.gz',
                    'org-art-x64-linux-gcc-debug-2.0.0.SNAPSHOT20230120115015006.tar.gz',
                    'org-art-x64-linux-gcc-debug-2.0.0.tar.gz',
                    'org-art-x64-linux-gcc-debug-10.0.0.tar.gz',
                    'org-art-x64-linux-gcc-release-2.0.0.tar.gz',
                    'org-art-x64-windows-msvc-debug-2.0.0.tar.gz',
                ]
            ),
            (
                {'organization': 'or2', 'artifact': None, 'build_mode': None},
                ['or2-art-x64-linux-gcc-debug-1.0.0.tar.gz']
            ),
            (
                {'organization': 'org', 'artifact': 'art', 'build_mode': BuildMode.debug, 'platform': Platform.linux},
                [
                    'org-art-x64-linux-gcc-debug-2.0.0.SNAPSHOT20230120115015006.tar.gz',
                    'org-art-x64-linux-gcc-debug-2.0.0.tar.gz',
                    'org-art-x64-linux-gcc-debug-10.0.0.tar.gz',
                ]
            ),
            (
                {'architecture': Architecture.arm, 'compiler': CompilerType.clang},
                ['org-ar2-arm-linux-clang-debug-1.0.0.tar.gz']
            ),
            (
                {'compiler': CompilerType.msvc, 'build_mode': BuildMode.release},
                []
            ),
        ]

        for filters, expected_packages in expectations:
            self.assertEqual(filter_packages(packages, filters), expected_packages, filters)

    def test_get_transitive_package_dependencies_from_archive(self):
        artifact_manifest = ArtifactManifest(
            organization='org',
            artifact='art',
            version=ArtifactVersion.from_string('7.5.2'),
            build_mode=BuildMode.debug,
            architecture=Architecture.x64,
            platform=Platform.linux,
            compiler=CompilerType.gcc,
            exported_symbols=ExportedSymbols.explicit,
            artifact_type=ArtifactType.library,
            dependencies=[
                ArtifactDependency(organization='org2',
                                   artifact='art2',
                                   version=DependencyVersion.from_string('1.2.4.SNAPSHOT'),
                                   scope=DependencyScope.main),
                ArtifactDependency(organization='org3',
                                   artifact='art3',
                                   version=DependencyVersion.from_string('5.0.9'),
                                   scope=DependencyScope.test)
            ]
        )

        package_path = join('packages', 'org-art-x64-linux-gcc-debug-7.5.2.tar.gz')

        file_system = FileSystemMock(
            directories={
                'packages'
            }, 
            files={
                package_path: ArchiveMock({'.manifest': pickle.dumps(artifact_manifest)})
            }
        )

        package_dependencies = get_transitive_package_dependencies_from_archive(file_system, package_path)

        expected_package_dependencies = {
            "org2-art2-x64-linux-gcc-debug-1.2.4.SNAPSHOT.tar.gz",
        }

        self.assertCountEqual(package_dependencies, expected_package_dependencies)


def create_manifest(
    artifact: str,
    version: str,
    dependencies: List[Tuple[str, str]],
    test_dependencies: List[Tuple[str, str]] = []
) -> ArtifactManifest:
    return ArtifactManifest(
        organization='org',
        artifact=artifact,
        version=ArtifactVersion.from_string(version),
        build_mode=BuildMode.debug,
        architecture=Architecture.x64,
        platform=Platform.linux,
        compiler=CompilerType.gcc,
        exported_symbols=ExportedSymbols.explicit,
        artifact_type=ArtifactType.library,
        dependencies=[
            ArtifactDependency(organization='org',
                               artifact=dependency_artifact,
                               version=DependencyVersion.from_string(dependency_version),
                               scope=scope)
            for scope, scoped_dependencies in [
                (DependencyScope.main, dependencies),
                (DependencyScope.test, test_dependencies),
            ]
            for dependency_artifact, dependency_version in scoped_dependencies
        ]
    )


def create_repository(packages: Dict[str, ArtifactManifest]) -> FileSystemMock:
    return FileSystemMock(
        directories={'packages'},
        files={
            join('packages', f"org-{name}-x64-linux-gcc-debug-{version}.tar.gz"): ArchiveMock(
                {'.manifest': pickle.dumps(manifest)})
            for (name, version), manifest in packages.items()
        }
    )


class PackageDependenciesTest(TestCase):
    def test_shared_dependency_resolves_to_most_recent_package(self):
        root = create_manifest('root', '1.0.0.SNAPSHOT', [('left', '1.0.0.SNAPSHOT'), ('right', '2.0.0')])

        file_system = create_repository({
            ('left', '1.0.0.SNAPSHOT20230120115015001'): create_manifest('left', '1.0.0.SNAPSHOT', [('leaf', '3.0.0.SNAPSHOT')]),
            ('left', '1.0.0.SNAPSHOT20230120115015002'): create_manifest('left', '1.0.0.SNAPSHOT', [('leaf', '3.0.0.SNAPSHOT')]),
            ('right', '2.0.0'): create_manifest('right', '2.0.0', [('leaf', '3.0.0')]),
            ('right', '2.0.1'): create_manifest('right', '2.0.1', []),
            ('leaf', '3.0.0.SNAPSHOT20230120115015003'): create_manifest('leaf', '3.0.0.SNAPSHOT', []),
            ('leaf', '3.0.0'): create_manifest('leaf', '3.0.0', []),
        })

        dependencies = get_package_dependencies_recursively(file_system, root, 'packages')

        self.assertCountEqual(dependencies, [
            'org-left-x64-linux-gcc-debug-1.0.0.SNAPSHOT20230120115015002.tar.gz',
            'org-right-x64-linux-gcc-debug-2.0.0.tar.gz',
            'org-leaf-x64-linux-gcc-debug-3.0.0.tar.gz',
        ])

    def test_conflicting_versions(self):
        root = create_manifest('root', '1.0.0.SNAPSHOT', [('left', '1.0.0'), ('right', '2.0.0')])

        file_system = create_repository({
            ('left', '1.0.0'): create_manifest('left', '1.0.0', [('leaf', '3.0.0')]),
            ('right', '2.0.0'): create_manifest('right', '2.0.0', [('leaf', '3.1.0')]),
            ('leaf', '3.0.0'): create_manifest('leaf', '3.0.0', []),
            ('leaf', '3.1.0'): create_manifest('leaf', '3.1.0', []),
        })

        self.assertRaises(
            UnsatisfiableArtifactDependenciesError, get_package_dependencies_recursively, file_system, root, 'packages')

    def test_missing_package(self):
        root = create_manifest('root', '1.0.0.SNAPSHOT', [('left', '1.0.0')])

        file_system = create_repository({
            ('left', '1.0.0.SNAPSHOT20230120115015001'): create_manifest('left', '1.0.0.SNAPSHOT', []),
        })

        self.assertRaises(
            UnsatisfiableArtifactDependencyError, get_package_dependencies_recursively, file_system, root, 'packages')

    def test_cyclic_dependencies(self):
        root = create_manifest('root', '1.0.0.SNAPSHOT', [('left', '1.0.0')])

        file_system = create_repository({
            ('left', '1.0.0'): create_manifest('left', '1.0.0', [('right', '2.0.0')]),
            ('right', '2.0.0'): create_manifest('right', '2.0.0', [('left', '1.0.0')]),
        })

        self.assertRaises(
            ArtifactCyclicDependenciesError, get_package_dependencies_recursively, file_system, root, 'packages')

    def test_test_dependencies_are_not_transitive(self):
        root = create_manifest('root', '1.0.0.SNAPSHOT', [('left', '1.0.0')], [('right', '2.0.0')])

        file_system = create_repository({
            ('left', '1.0.0'): create_manifest('left', '1.0.0', [('leaf', '3.0.0')], [('missing', '4.0.0')]),
            ('right', '2.0.0'): create_manifest('right', '2.0.0', [('branch', '5.0.0')], [('leaf', '3.1.0')]),
            ('leaf', '3.0.0'): create_manifest('leaf', '3.0.0', []),
            ('leaf', '3.1.0'): create_manifest('leaf', '3.1.0', []),
            ('branch', '5.0.0'): create_manifest('branch', '5.0.0', []),
        })

        dependencies = get_package_dependencies_recursively(file_system, root, 'packages')

        self.assertCountEqual(dependencies, [
            'org-left-x64-linux-gcc-debug-1.0.0.tar.gz',
            'org-right-x64-linux-gcc-debug-2.0.0.tar.gz',
            'org-leaf-x64-linux-gcc-debug-3.0.0.tar.gz',
            'org-branch-x64-linux-gcc-debug-5.0.0.tar.gz',
        ])
