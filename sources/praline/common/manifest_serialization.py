from praline.common import (
    Architecture, ArtifactDependency, ArtifactManifest, ArtifactPlugin, ArtifactType, ArtifactVersion, BuildMode,
    CompilerType, DependencyScope, DependencyVersion, ExportedSymbols, Platform, PluginScope, artifact_pattern,
    organization_pattern
)
from praline.common.pralinefile.validation.plugins_validator import source_pattern

from typing import Any, Callable, Dict, List
import json
import re


# Must be incremented by every change to the fields of the manifest or to their meaning. Manifests with another version
# are rejected, so the packages containing them must be deployed again or migrated.
manifest_format_version = 1


class InvalidArtifactManifestException(Exception):
    pass


def parse_fields(name: str, data: Any, parsers: Dict[str, Callable[[Any], Any]]) -> Dict[str, Any]:
    """Parses a dictionary which must have exactly the expected fields. Missing or unknown fields are never ignored
    because the package could be used incorrectly."""
    if not isinstance(data, dict):
        raise InvalidArtifactManifestException(
            f"{name} has invalid type '{type(data).__name__}' -- type must be object")

    missing_fields = [field for field in parsers if field not in data]
    if missing_fields:
        raise InvalidArtifactManifestException(f"{name} is missing the fields {missing_fields}")

    unknown_fields = [field for field in data if field not in parsers]
    if unknown_fields:
        raise InvalidArtifactManifestException(f"{name} has the unknown fields {unknown_fields}")

    fields = {}
    for field, parser in parsers.items():
        try:
            fields[field] = parser(data[field])
        except (TypeError, ValueError) as exception:
            raise InvalidArtifactManifestException(
                f"{name} field '{field}' has invalid value {data[field]!r}") from exception
    return fields


def create_text_parser(pattern: re.Pattern) -> Callable[[Any], str]:
    def parser(value: Any) -> str:
        if not pattern.fullmatch(value):
            raise ValueError(f"'{value}' doesn't match '{pattern.pattern}'")
        return value
    return parser


def parse_integer(value: Any) -> int:
    if type(value) != int:
        raise TypeError(f"'{value}' is not an integer")
    return value


def create_list_parser(name: str, item_type: type, parsers: Dict[str, Callable[[Any], Any]]) -> Callable[[Any], List]:
    def parser(value: Any) -> List:
        if not isinstance(value, list):
            raise TypeError(f"'{value}' is not a list")
        return [item_type(**parse_fields(name, item, parsers)) for item in value]
    return parser


dependency_parsers = {
    'organization': create_text_parser(organization_pattern),
    'artifact'    : create_text_parser(artifact_pattern),
    'version'     : DependencyVersion.from_string,
    'scope'       : DependencyScope,
}


plugin_parsers = {
    'source'           : create_text_parser(source_pattern),
    'scope'            : PluginScope,
    'interface_version': parse_integer,
}


manifest_parsers = {
    'organization'    : create_text_parser(organization_pattern),
    'artifact'        : create_text_parser(artifact_pattern),
    'version'         : ArtifactVersion.from_string,
    'build_mode'      : BuildMode,
    'architecture'    : Architecture,
    'platform'        : Platform,
    'compiler'        : CompilerType,
    'exported_symbols': ExportedSymbols,
    'artifact_type'   : ArtifactType,
    'dependencies'    : create_list_parser('dependency', ArtifactDependency, dependency_parsers),
    'plugins'         : create_list_parser('plugin', ArtifactPlugin, plugin_parsers),
}


def artifact_manifest_to_dictionary(artifact_manifest: ArtifactManifest) -> Dict[str, Any]:
    """Returns a dictionary which contains only values supported by JSON."""
    def convert(value: Any) -> Any:
        return value if type(value) == int else str(value)

    def convert_items(items: List[Any]) -> List[Dict[str, Any]]:
        return [{field: convert(value) for field, value in vars(item).items()} for item in items]

    return {
        'format_version': manifest_format_version,
        **{field: convert_items(value) if field in ('dependencies', 'plugins') else convert(value)
           for field, value in vars(artifact_manifest).items()}
    }


def artifact_manifest_from_dictionary(data: Any) -> ArtifactManifest:
    if not isinstance(data, dict) or 'format_version' not in data:
        raise InvalidArtifactManifestException("the format version is missing")

    # The version is checked first because the fields of other versions are different.
    format_version = data['format_version']
    if type(format_version) != int or format_version != manifest_format_version:
        raise InvalidArtifactManifestException(
            f"the format version is {format_version!r} but praline uses version {manifest_format_version}")

    fields = parse_fields(
        'manifest', {field: value for field, value in data.items() if field != 'format_version'}, manifest_parsers)
    fields['plugins'] = tuple(fields['plugins'])
    return ArtifactManifest(**fields)


def artifact_manifest_to_json(artifact_manifest: ArtifactManifest) -> bytes:
    return json.dumps(artifact_manifest_to_dictionary(artifact_manifest), indent=4).encode()


def artifact_manifest_from_json(contents: bytes) -> ArtifactManifest:
    try:
        data = json.loads(contents)
    except ValueError as exception:
        raise InvalidArtifactManifestException("the contents are not valid JSON") from exception
    return artifact_manifest_from_dictionary(data)
