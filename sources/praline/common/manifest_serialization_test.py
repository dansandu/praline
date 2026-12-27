from praline.common import (
    Architecture, ArtifactDependency, ArtifactManifest, ArtifactPlugin, ArtifactType, ArtifactVersion, BuildMode,
    CompilerType, DependencyScope, DependencyVersion, ExportedSymbols, Platform, PluginScope
)
from praline.common.manifest_serialization import (
    InvalidArtifactManifestException, artifact_manifest_from_dictionary, artifact_manifest_from_json,
    artifact_manifest_to_dictionary, artifact_manifest_to_json
)

from copy import deepcopy
from unittest import TestCase


artifact_manifest = ArtifactManifest(
    organization='org',
    artifact='art',
    version=ArtifactVersion.from_string('1.2.3.SNAPSHOT'),
    build_mode=BuildMode.release,
    architecture=Architecture.x64,
    platform=Platform.linux,
    compiler=CompilerType.gcc,
    exported_symbols=ExportedSymbols.explicit,
    artifact_type=ArtifactType.library,
    dependencies=[ArtifactDependency('org', 'dep', DependencyVersion.from_string('4.5.6'), DependencyScope.test)],
    plugins=(ArtifactPlugin('praline_plugins/test.py', PluginScope.public, 7),)
)


# If this test data must change then manifest_format_version must be incremented.
dictionary = {
    'format_version': 1,
    'organization': 'org',
    'artifact': 'art',
    'version': '1.2.3.SNAPSHOT',
    'build_mode': 'release',
    'architecture': 'x64',
    'platform': 'linux',
    'compiler': 'gcc',
    'exported_symbols': 'explicit',
    'artifact_type': 'library',
    'dependencies': [{'organization': 'org', 'artifact': 'dep', 'version': '4.5.6', 'scope': 'test'}],
    'plugins': [{'source': 'praline_plugins/test.py', 'scope': 'public', 'interface_version': 7}],
}


class ManifestSerializationTest(TestCase):
    def test_dictionary(self):
        self.assertEqual(artifact_manifest_to_dictionary(artifact_manifest), dictionary)
        self.assertEqual(artifact_manifest_from_dictionary(dictionary), artifact_manifest)

    def test_json(self):
        parsed_manifest = artifact_manifest_from_json(artifact_manifest_to_json(artifact_manifest))

        self.assertEqual(parsed_manifest, artifact_manifest)
        self.assertIsInstance(parsed_manifest.build_mode, BuildMode)
        self.assertIsInstance(parsed_manifest.dependencies[0].version, DependencyVersion)

    def test_other_format_versions(self):
        for format_version in [0, 2, '1', 1.0, True, None]:
            with self.subTest(format_version=format_version):
                self.assertRaisesRegex(
                    InvalidArtifactManifestException, 'praline uses version 1', artifact_manifest_from_dictionary,
                    {**dictionary, 'format_version': format_version})

    def test_missing_and_unknown_fields(self):
        for path in [[], ['dependencies', 0], ['plugins', 0]]:
            def get_item(data):
                for key in path:
                    data = data[key]
                return data

            with self.subTest(path=path):
                data = deepcopy(dictionary)
                get_item(data)['extra'] = 'value'
                self.assertRaisesRegex(
                    InvalidArtifactManifestException, "unknown fields \\['extra'\\]", artifact_manifest_from_dictionary,
                    data)

            for field in get_item(dictionary):
                with self.subTest(path=path, field=field):
                    data = deepcopy(dictionary)
                    get_item(data).pop(field)
                    self.assertRaisesRegex(
                        InvalidArtifactManifestException, 'missing', artifact_manifest_from_dictionary, data)

    def test_invalid_values(self):
        for field, value in [
            ('organization', '../org'),
            ('artifact', 5),
            ('version', '1.2'),
            ('version', None),
            ('build_mode', 'fast'),
            ('compiler', ['gcc']),
            ('dependencies', {}),
            ('dependencies', ['org-art']),
            ('dependencies', [{**dictionary['dependencies'][0], 'version': 1}]),
            ('plugins', None),
            ('plugins', [{**dictionary['plugins'][0], 'source': '../test.py'}]),
            ('plugins', [{**dictionary['plugins'][0], 'interface_version': '7'}]),
        ]:
            with self.subTest(field=field, value=value):
                self.assertRaises(
                    InvalidArtifactManifestException, artifact_manifest_from_dictionary, {**dictionary, field: value})

    def test_invalid_json(self):
        for contents in [b'', b'{', b'\x80\x04\x95', b'[]', b'null', b'"text"']:
            with self.subTest(contents=contents):
                self.assertRaises(InvalidArtifactManifestException, artifact_manifest_from_json, contents)
