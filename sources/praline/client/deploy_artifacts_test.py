from praline.client.deploy_artifacts import (
    ArtifactIdentifier, DeployArtifactException, parse_artifact_identifier, verify_development_version
)
from praline.common import ArtifactVersion

from argparse import ArgumentTypeError
from unittest import TestCase


class DeployArtifactsTest(TestCase):
    def test_parse_release_identifier(self):
        identifier = parse_artifact_identifier('candyco-dark_chocolate-10.0.3')

        self.assertEqual(identifier, ArtifactIdentifier('candyco', 'dark_chocolate', '10.0.3'))
        self.assertEqual(str(identifier), 'candyco-dark_chocolate-10.0.3')
        self.assertEqual(identifier.archive_url,
                         'https://github.com/candyco/dark_chocolate/archive/refs/tags/10.0.3.tar.gz')

    def test_parse_development_identifier(self):
        identifier = parse_artifact_identifier('candyco-chocolate-develop')

        self.assertEqual(identifier, ArtifactIdentifier('candyco', 'chocolate', 'develop'))
        self.assertEqual(identifier.archive_url,
                         'https://github.com/candyco/chocolate/archive/refs/heads/develop.tar.gz')

    def test_parse_invalid_identifiers(self):
        for identifier in ['', 'chocolate', '1.0.0', 'chocolate-1.0.0', '-chocolate-1.0.0', 'chocolate-develop',
                           'candyco-chocolate', 'candyco-chocolate-', 'candyco-chocolate-1.0',
                           'candyco-chocolate-01.0.0', 'candyco-chocolate-master', 'candyco-chocolate-develop-1.0.0',
                           'candyco-dark-chocolate-1.0.0', 'Candyco-chocolate-1.0.0', 'candyco/chocolate-1.0.0']:
            with self.subTest(identifier=identifier):
                self.assertRaises(ArgumentTypeError, parse_artifact_identifier, identifier)

    def test_parse_snapshot_identifier_suggests_the_development_branch(self):
        with self.assertRaisesRegex(ArgumentTypeError, 'use candyco-chocolate-develop'):
            parse_artifact_identifier('candyco-chocolate-1.0.0.SNAPSHOT')

    def test_verify_development_version(self):
        development = ArtifactIdentifier('candyco', 'chocolate', 'develop')
        release     = ArtifactIdentifier('candyco', 'chocolate', '1.0.0')

        verify_development_version(development, {'version': ArtifactVersion.from_string('1.0.0.SNAPSHOT')})
        verify_development_version(release, {'version': ArtifactVersion.from_string('1.0.0')})
        with self.assertRaises(DeployArtifactException):
            verify_development_version(development, {'version': ArtifactVersion.from_string('1.0.0')})
