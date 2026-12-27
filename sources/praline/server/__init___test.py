from praline.common import (
    Architecture, ArtifactDependency, ArtifactManifest, ArtifactType, ArtifactVersion, BuildMode, CompilerType,
    DependencyScope, DependencyVersion, ExportedSymbols, Platform
)
from praline.common.manifest_serialization import artifact_manifest_to_dictionary, artifact_manifest_to_json
from praline.server import create_app

from os.path import join
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import io
import os
import tarfile


class ServerTest(TestCase):
    def test_packages(self):
        with TemporaryDirectory() as repository:
            packages_directory = join(repository, 'packages')
            os.makedirs(packages_directory)
            for file_name in ['org-art-x64-linux-gcc-debug-2.0.0.tar.gz',
                              'org-art-x64-linux-gcc-debug-1.0.0.tar.gz',
                              'not-a-package.tar.gz']:
                with open(join(packages_directory, file_name), 'wb'):
                    pass

            configuration = {'repository': repository, 'logging': {'version': 1}}
            with patch('praline.server.read_configuration', return_value=configuration):
                client = create_app().test_client()

            response = client.get('/packages')

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_json(), [
                'org-art-x64-linux-gcc-debug-1.0.0.tar.gz',
                'org-art-x64-linux-gcc-debug-2.0.0.tar.gz',
            ])

    def test_packages_of_empty_repository(self):
        with TemporaryDirectory() as repository:
            configuration = {'repository': repository, 'logging': {'version': 1}}
            with patch('praline.server.read_configuration', return_value=configuration):
                client = create_app().test_client()

            response = client.get('/packages')

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_json(), [])

    def test_solve_dependencies(self):
        def create_manifest(artifact, dependencies):
            return ArtifactManifest(
                organization='org',
                artifact=artifact,
                version=ArtifactVersion.from_string('1.0.0'),
                build_mode=BuildMode.debug,
                architecture=Architecture.x64,
                platform=Platform.linux,
                compiler=CompilerType.gcc,
                exported_symbols=ExportedSymbols.explicit,
                artifact_type=ArtifactType.library,
                dependencies=[
                    ArtifactDependency('org', dependency, DependencyVersion.from_string('1.0.0'), DependencyScope.main)
                    for dependency in dependencies
                ]
            )

        def write_package(artifact, contents):
            with tarfile.open(join(repository, 'packages', package_name(artifact)), 'w:gz') as archive:
                member = tarfile.TarInfo('.manifest')
                member.size = len(contents)
                archive.addfile(member, io.BytesIO(contents))

        def package_name(artifact):
            return f'org-{artifact}-x64-linux-gcc-debug-1.0.0.tar.gz'

        manifest = artifact_manifest_to_dictionary(create_manifest('root', ['left']))

        with TemporaryDirectory() as repository:
            os.makedirs(join(repository, 'packages'))
            write_package('left', artifact_manifest_to_json(create_manifest('left', ['leaf'])))
            write_package('leaf', artifact_manifest_to_json(create_manifest('leaf', [])))

            configuration = {'repository': repository, 'logging': {'version': 1}}
            with patch('praline.server.read_configuration', return_value=configuration):
                client = create_app().test_client()

            response = client.get('/solve-dependencies', json={'artifact_manifest': manifest})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(set(response.get_json()), {package_name('left'), package_name('leaf')})

            for payload in [[], {}, {'artifact_manifest': 'QACZK==='}, {'artifact_manifest': {**manifest, 'extra': 1}},
                            {'artifact_manifest': {**manifest, 'format_version': 2}}]:
                with self.subTest(payload=payload):
                    response = client.get('/solve-dependencies', json=payload)
                    self.assertEqual(response.status_code, 400)
                    self.assertIn('incompatible with the praline version of the server', response.text)

            write_package('leaf', b'\x80\x04\x95')

            with self.assertLogs('praline.server', 'WARNING'):
                response = client.get('/solve-dependencies', json={'artifact_manifest': manifest})
            self.assertEqual(response.status_code, 400)
            self.assertIn('deploy the package again', response.text)
