from praline.common import (
    ArtifactManifest, DependencyVersion, PackageVersion, package_extension, package_name_pattern
)
from praline.common.algorithm.graph.simple_traversal import depth_first_traversal
from praline.common.compiling.compiler_factory import get_compiling_strategy_supplier
from praline.common.file_system import FileSystem, basename, common_path, join, normalized_path
from praline.common.manifest_serialization import (
    InvalidArtifactManifestException, artifact_manifest_from_json, artifact_manifest_to_json
)
from praline.common.progress_bar import ProgressBarSupplier


import logging
from typing import Dict, List, Optional, Tuple


logger = logging.getLogger(__name__)


class PackageError(Exception):
    pass


class InvalidPackageContentsError(PackageError):
    pass


class InvalidPackageNameError(PackageError):
    pass


class UnsatisfiableArtifactDependenciesError(PackageError):
    pass


class UnsatisfiableArtifactDependencyError(PackageError):
    pass


class ArtifactCyclicDependenciesError(PackageError):
    pass


class InvalidManifestFileError(PackageError):
    pass


manifest_file_name = '.manifest'


package_directories = [
    'resources', 'headers', 'libraries', 'libraries_interfaces', 'symbols_tables', 'executables', 'plugins'
]


def get_plugin_package_path(organization: str, artifact: str, source: str) -> str:
    return join('plugins', organization, artifact, source)


def write_artifact_manifest(file_system: FileSystem, manifest_path: str, artifact_manifest: ArtifactManifest):
    with file_system.open_file(manifest_path, 'wb') as f:
        f.write(artifact_manifest_to_json(artifact_manifest))


def read_artifact_manifest(file_system: FileSystem, package_path: str) -> ArtifactManifest:
    with file_system.open_tarfile(package_path, 'r:gz') as archive:
        try:
            with archive.extractfile(manifest_file_name) as f:
                return artifact_manifest_from_json(f.read())
        except KeyError as exception:
            raise InvalidManifestFileError(f"The package '{package_path}' doesn't have a manifest file") from exception
        except InvalidArtifactManifestException as exception:
            raise InvalidManifestFileError(
                f"The manifest file of the package '{package_path}' is invalid or incompatible with this praline "
                f"version -- {exception} -- deploy the package again") from exception


def split_package_version(package_name: str) -> str:
    return package_name[:-len(package_extension)].rsplit('-', 1)


def get_matching_package(dependency: str, candidate_packages: List[str]) -> Optional[str]:
    """Returns the most recent package matching the dependency: the release if it exists, otherwise the latest
    snapshot."""
    identifier, version = split_package_version(dependency)
    dependency_version = DependencyVersion.from_string(version)
    matching_versions = []
    for candidate in candidate_packages:
        candidate_identifier, candidate_version = split_package_version(candidate)
        if identifier == candidate_identifier:
            package_version = PackageVersion.from_string(candidate_version)
            if dependency_version.matches(package_version):
                matching_versions.append(package_version)
    if not matching_versions:
        return None
    return f"{identifier}-{max(matching_versions)}{package_extension}"


def get_packages_from_directory(file_system: FileSystem, directory: str) -> List[str]:
    return [entry.name for entry in file_system.list_directory(directory)
            if package_name_pattern.fullmatch(entry.name)]


def filter_packages(packages: List[str], filters: Dict[str, Optional[str]]) -> List[str]:
    """Returns the packages whose name fields (e.g. organization, artifact or build_mode) equal the values of the
    filters, ignoring the filters without a value. The packages are sorted by identifier, then by version."""
    def matches(package: str) -> bool:
        match = package_name_pattern.fullmatch(package)
        return match is not None and all(match[field] == value for field, value in filters.items() if value is not None)

    def sorting_key(package: str) -> Tuple[str, PackageVersion]:
        identifier, version = split_package_version(package)
        return identifier, PackageVersion.from_string(version)

    return sorted(filter(matches, packages), key=sorting_key)


def get_transitive_package_dependencies_from_archive(file_system: FileSystem, package_path: str) -> List[str]:
    artifact_manifest = read_artifact_manifest(file_system, package_path)
    return artifact_manifest.get_transitive_package_dependencies_file_names()


def get_package_dependencies_recursively(file_system: FileSystem,
                                         artifact_manifest: ArtifactManifest,
                                         repository_path: str) -> List[str]:
    """Returns the packages needed to build and test the root artifact: all of its direct dependencies and, recursively,
    their main dependencies. The test dependencies of a dependency are ignored."""
    root_package      = artifact_manifest.get_package_file_name()
    root_dependencies = artifact_manifest.get_package_dependencies_file_names()

    candidate_packages = get_packages_from_directory(file_system, repository_path)

    def on_cycle(cycle: List[str]):
        raise ArtifactCyclicDependenciesError(f"Artifact '{root_package}' has cyclic dependencies {cycle}")

    def children_supplier(package: str) -> List[str]:
        if package == root_package:
            dependencies = root_dependencies
        else:
            dependencies = get_transitive_package_dependencies_from_archive(file_system, join(repository_path, package))
        children = []
        for dependency in dependencies:
            matching_package = get_matching_package(dependency, candidate_packages)
            if not matching_package:
                raise UnsatisfiableArtifactDependencyError(
                    f"Couldn't find any package matching '{dependency}' when solving dependencies for package '{package}'")
            children.append(matching_package)
        return children

    tree = depth_first_traversal(root_package, children_supplier, on_cycle)

    packages_by_identifier = {}
    for package in tree:
        identifier, _ = split_package_version(package)
        packages_by_identifier.setdefault(identifier, []).append(package)

    conflicts = [packages for packages in packages_by_identifier.values() if len(packages) > 1]
    if conflicts:
        raise UnsatisfiableArtifactDependenciesError(
            f"Dependencies for package '{root_package}' cannot be satisfied because of conflicting versions "
            f"{', '.join(str(sorted(packages)) for packages in conflicts)}")

    return [package for package in tree if package != root_package]


def pack(
    file_system: FileSystem,
    package_path: str, package_files: List[Tuple[str, str]],
    progress_bar_supplier: ProgressBarSupplier
):
    with progress_bar_supplier.create(resolution=len(package_files)) as progress_bar:
        with file_system.open_tarfile(package_path, 'w:gz') as archive:
            for file_path, package_file_path in package_files:
                progress_bar.update_description(file_path)
                archive.add(file_path, package_file_path)
                progress_bar.advance()


def unpack(file_system: FileSystem, package_path: str, extraction_path: str) -> Dict[str, List[str]]:
    contents = {directory: [] for directory in package_directories}

    with file_system.open_tarfile(package_path, 'r:gz') as archive:
        for member in archive.getmembers():
            if member.isfile():
                valid = False
                for root, files in contents.items():
                    if common_path([normalized_path(member.name), normalized_path(root)]) == normalized_path(root):
                        archive.extract(member, extraction_path)
                        files.append(join(extraction_path, member.name))
                        valid = True
                if member.name != manifest_file_name and not valid:
                    raise InvalidPackageContentsError(f"Unrecognized file '{member.name}' in package")

    return contents


def get_package_contents(file_system: FileSystem, package_path: str, extraction_path: str) -> Dict[str, List[str]]:
    contents = {directory: [] for directory in package_directories}

    with file_system.open_tarfile(package_path, 'r:gz') as archive:
        for member in archive.getmembers():
            if member.isfile():
                valid = False
                for root, files in contents.items():
                    if common_path([normalized_path(member.name), normalized_path(root)]) == normalized_path(root):
                        files.append(join(extraction_path, member.name))
                        valid = True
                if member.name != manifest_file_name and not valid:
                    raise InvalidPackageContentsError(f"Unrecognized file '{member.name}' in package")
    return contents


def clean_up_package(file_system: FileSystem, package_path: str, extraction_path: str):
    package_name = basename(package_path)
    match        = package_name_pattern.fullmatch(package_name)
    if not match:
        raise RuntimeError(f"Invalid package name '{package_name}'")

    organization = match['organization']
    artifact     = match['artifact']
    compiler     = match['compiler']

    resources = join(extraction_path, 'resources', organization, artifact)
    headers   = join(extraction_path, 'headers', organization, artifact)
    plugins   = join(extraction_path, 'plugins', organization, artifact)

    file_system.remove_directory_recursively_if_it_exists(resources)
    file_system.remove_directory_recursively_if_it_exists(headers)
    file_system.remove_directory_recursively_if_it_exists(plugins)

    if 'SNAPSHOT' in package_name:
        artifact_identifer = package_name[:-27]
    else:
        artifact_identifer = package_name[:-7]

    compiler_supplier = get_compiling_strategy_supplier(compiler)

    yield_descriptor = compiler_supplier.get_yield_descriptor()

    executable, executable_symbols_table = yield_descriptor.get_executable_and_symbols_table(artifact_identifer)

    executable_path = join(extraction_path, 'executables', executable)
    file_system.remove_file_if_it_exists(executable_path)

    if executable_symbols_table:
        executable_symbols_table_path = join(extraction_path, 'symbols_tables', executable_symbols_table)
        file_system.remove_file_if_it_exists(executable_symbols_table_path)

    library, library_symbols_table = yield_descriptor.get_library_and_symbols_table(artifact_identifer)

    library_path = join(extraction_path, 'libraries', library)
    file_system.remove_file_if_it_exists(library_path)

    if library_symbols_table:
        library_symbols_table_path = join(extraction_path, 'symbols_tables', library_symbols_table)
        file_system.remove_file_if_it_exists(library_symbols_table_path)

    library_interface = yield_descriptor.get_library_interface(artifact_identifer)
    if library_interface:
        library_interface_path = join(extraction_path, 'libraries_interfaces', library_interface)
        file_system.remove_file_if_it_exists(library_interface_path)

    file_system.remove_file_if_it_exists(package_path)
