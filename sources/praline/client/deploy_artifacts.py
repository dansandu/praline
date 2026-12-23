from praline.common import artifact_regex, artifact_version_pattern, organization_regex

from argparse import ArgumentTypeError
from dataclasses import dataclass
from typing import Any, Dict
import re


development_branch = 'develop'


# Organizations and artifacts can't contain hyphens, so an identifier can be split in only one way.
artifact_identifier_pattern = re.compile(
    f"(?P<organization>{organization_regex})-"
    f"(?P<artifact>{artifact_regex})-"
    f"(?P<version>{development_branch}|{artifact_version_pattern.pattern})"
)


class DeployArtifactException(Exception):
    pass


@dataclass(frozen=True)
class ArtifactIdentifier:
    organization: str
    artifact: str
    version: str

    @property
    def is_development(self) -> bool:
        return self.version == development_branch

    @property
    def archive_url(self) -> str:
        reference = f"{'heads' if self.is_development else 'tags'}/{self.version}"
        return f"https://github.com/{self.organization}/{self.artifact}/archive/refs/{reference}.tar.gz"

    def __str__(self) -> str:
        return f"{self.organization}-{self.artifact}-{self.version}"


def parse_artifact_identifier(identifier: str) -> ArtifactIdentifier:
    match = artifact_identifier_pattern.fullmatch(identifier)
    if not match:
        raise ArgumentTypeError(
            f"'{identifier}' is not valid -- artifacts must have the form <organization>-<artifact>-<version> or "
            f"<organization>-<artifact>-{development_branch}")
    if match['snapshot']:
        raise ArgumentTypeError(
            f"'{identifier}' is not valid -- snapshot versions are not tagged, use "
            f"{match['organization']}-{match['artifact']}-{development_branch} to deploy the latest snapshot")
    return ArtifactIdentifier(match['organization'], match['artifact'], match['version'])


def verify_development_version(identifier: ArtifactIdentifier, pralinefile: Dict[str, Any]) -> None:
    """Prevents the untagged sources of the development branch from overwriting a release package."""
    version = pralinefile['version']
    if identifier.is_development and not version.snapshot:
        raise DeployArtifactException(
            f"{identifier} can't be deployed because its version {version} is not a snapshot")
