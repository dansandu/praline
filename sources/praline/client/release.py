from praline.common import ArtifactVersion
from praline.common.exception import ReleaseException
from praline.common.file_system import FileSystem, join
from praline.common.pralinefile import parse_pralinefile

from dataclasses import dataclass
from typing import Callable, List
import logging
import re


logger = logging.getLogger(__name__)


pralinefile_name = 'Pralinefile'


release_source_branch = 'develop'


# Matches the version field of the artifact (no indentation) and of each dependency (indented or list item).
version_line_pattern = re.compile(
    r"^(?P<prefix>(?P<indentation>[ \t]*(?:-[ \t]+)?)version:[ \t]*)"
    r"(?P<quote>['\"]?)(?P<version>[^'\"\s#]+)(?P=quote)",
    re.MULTILINE
)


@dataclass(frozen=True)
class Release:
    project_directory: str
    original_branch: str
    release_version: ArtifactVersion
    next_version: ArtifactVersion

    @property
    def branch(self) -> str:
        return get_release_branch(self.release_version)

    @property
    def tag(self) -> str:
        return str(self.release_version)


def get_release_branch(release_version: ArtifactVersion) -> str:
    return f"version/{release_version}"


def get_release_version(version: ArtifactVersion) -> ArtifactVersion:
    return ArtifactVersion(version.major, version.minor, version.patch, False)


def get_dependency_versions(pralinefile_text: str) -> List[str]:
    return [str(dependency['version']) for dependency in parse_pralinefile(pralinefile_text).get('dependencies', [])]


def replace_versions(pralinefile_text: str, replace_artifact_version, replace_dependency_version) -> str:
    def replace(match: re.Match) -> str:
        replacer = replace_dependency_version if match['indentation'] else replace_artifact_version
        version = replacer(match['version'])
        return f"{match['prefix']}{match['quote']}{version}{match['quote']}"

    return version_line_pattern.sub(replace, pralinefile_text)


def verify_versions(pralinefile_text: str, expected_version: ArtifactVersion, expected_dependency_versions: List[str]):
    pralinefile = parse_pralinefile(pralinefile_text)
    actual_version = str(pralinefile['version'])
    actual_dependency_versions = [str(dependency['version']) for dependency in pralinefile.get('dependencies', [])]
    if actual_version != str(expected_version) or actual_dependency_versions != expected_dependency_versions:
        raise ReleaseException(
            f"Couldn't update the versions in the {pralinefile_name} -- expected version {expected_version} and "
            f"dependency versions {expected_dependency_versions} but got version {actual_version} and dependency "
            f"versions {actual_dependency_versions}")


def get_release_pralinefile(pralinefile_text: str) -> str:
    def to_release(version: str) -> str:
        return str(get_release_version(ArtifactVersion.from_string(version)))

    release_version = get_release_version(parse_pralinefile(pralinefile_text)['version'])
    release_dependency_versions = [to_release(version) for version in get_dependency_versions(pralinefile_text)]
    release_text = replace_versions(pralinefile_text, to_release, to_release)
    verify_versions(release_text, release_version, release_dependency_versions)
    return release_text


def get_next_pralinefile(pralinefile_text: str, next_version: ArtifactVersion) -> str:
    dependency_versions = get_dependency_versions(pralinefile_text)
    next_text = replace_versions(pralinefile_text, lambda _: str(next_version), lambda version: version)
    verify_versions(next_text, next_version, dependency_versions)
    return next_text


class Git:
    def __init__(self, file_system: FileSystem, directory: str):
        self.file_system = file_system
        self.directory   = directory

    def execute(self, *arguments: str):
        return self.file_system.execute(['git', '-C', self.directory, *arguments])

    def run(self, *arguments: str) -> str:
        status, stdout, stderror = self.execute(*arguments)
        if status != 0:
            raise ReleaseException(
                f"Command 'git {' '.join(arguments)}' failed with status {status}: {stderror.decode().strip()}")
        return stdout.decode().strip()

    def succeeds(self, *arguments: str) -> bool:
        status, _, _ = self.execute(*arguments)
        return status == 0

    def branch_exists(self, branch: str) -> bool:
        return self.succeeds('rev-parse', '--verify', '--quiet', f"refs/heads/{branch}")

    def tag_exists(self, tag: str) -> bool:
        return self.succeeds('rev-parse', '--verify', '--quiet', f"refs/tags/{tag}")

    def get_changed_tracked_files(self) -> List[str]:
        return self.run('diff', '--name-only', 'HEAD').splitlines()


def read_text(file_system: FileSystem, path: str) -> str:
    with file_system.open_file(path, 'r') as reader:
        return reader.read()


def write_text(file_system: FileSystem, path: str, text: str):
    with file_system.open_file(path, 'w') as writer:
        writer.write(text)


def prepare_release(file_system: FileSystem, project_directory: str, next_version: str) -> Release:
    git              = Git(file_system, project_directory)
    pralinefile_path = join(project_directory, pralinefile_name)
    pralinefile_text = read_text(file_system, pralinefile_path)

    current_version = parse_pralinefile(pralinefile_text)['version']
    if not current_version.snapshot:
        raise ReleaseException(f"Cannot release version {current_version} because it is not a snapshot")

    try:
        parsed_next_version = ArtifactVersion.from_string(next_version)
    except ValueError:
        raise ReleaseException(f"The next version '{next_version}' is not valid")
    if not parsed_next_version.snapshot:
        raise ReleaseException(f"The next version {parsed_next_version} must be a snapshot")

    release_version = get_release_version(current_version)
    release_number  = (release_version.major, release_version.minor, release_version.patch)
    next_number     = (parsed_next_version.major, parsed_next_version.minor, parsed_next_version.patch)
    if next_number <= release_number:
        raise ReleaseException(
            f"The next version {parsed_next_version} must be greater than the release version {release_version}")

    if not git.succeeds('ls-files', '--error-unmatch', pralinefile_name):
        raise ReleaseException(f"The {pralinefile_name} must be tracked by git to make a release")

    changed_files = git.get_changed_tracked_files()
    if changed_files:
        raise ReleaseException(
            f"Cannot release with uncommitted changes in the working tree: {', '.join(changed_files)}")

    if not git.succeeds('symbolic-ref', '--quiet', 'HEAD'):
        raise ReleaseException(f"Cannot release from a detached HEAD -- check out the '{release_source_branch}' branch")
    original_branch = git.run('symbolic-ref', '--short', 'HEAD')
    if original_branch != release_source_branch:
        raise ReleaseException(
            f"Cannot release from the branch '{original_branch}' -- check out the '{release_source_branch}' branch")

    release = Release(project_directory, original_branch, release_version, parsed_next_version)

    if git.branch_exists(release.branch):
        raise ReleaseException(f"Cannot release because the branch '{release.branch}' already exists")

    if git.tag_exists(release.tag):
        raise ReleaseException(f"Cannot release because the tag '{release.tag}' already exists")

    release_text = get_release_pralinefile(pralinefile_text)

    git.run('checkout', '-b', release.branch)
    write_text(file_system, pralinefile_path, release_text)

    logger.info(f"Prepared release {release.release_version} on branch '{release.branch}'")

    return release


def finish_release(file_system: FileSystem, release: Release):
    git              = Git(file_system, release.project_directory)
    pralinefile_path = join(release.project_directory, pralinefile_name)
    release_version  = release.release_version
    next_version     = release.next_version

    pralinefile_repository_path = git.run('ls-files', '--full-name', '--error-unmatch', pralinefile_name)
    other_changed_files = [path for path in git.get_changed_tracked_files() if path != pralinefile_repository_path]
    if other_changed_files:
        raise ReleaseException(
            f"The build changed files other than the {pralinefile_name}: {', '.join(other_changed_files)} -- "
            "commit these changes before releasing")

    git.run('commit', '--message', f"Set version to {release_version}", '--', pralinefile_name)
    git.run('tag', '--annotate', '--message', f"Version {release_version}", str(release_version))

    pralinefile_text = read_text(file_system, pralinefile_path)
    write_text(file_system, pralinefile_path, get_next_pralinefile(pralinefile_text, next_version))

    git.run('commit', '--message', f"Set version to {next_version}", '--', pralinefile_name)

    logger.info(f"Finished release {release_version} with next version {next_version}")


def abort_release(file_system: FileSystem, release: Release):
    git = Git(file_system, release.project_directory)

    steps = [
        ('restore the Pralinefile', lambda: git.run('checkout', 'HEAD', '--', pralinefile_name)),
        (f"check out branch '{release.original_branch}'", lambda: git.run('checkout', release.original_branch)),
        (f"delete branch '{release.branch}'",
            lambda: git.branch_exists(release.branch) and git.run('branch', '--delete', '--force', release.branch)),
        (f"delete tag '{release.tag}'",
            lambda: git.tag_exists(release.tag) and git.run('tag', '--delete', release.tag)),
    ]

    for description, step in steps:
        try:
            step()
        except Exception as exception:
            file_system.print(f"Failed to {description} while aborting the release: {exception}")
            return

    logger.info(f"Aborted release {release.release_version}")


def make_release(file_system: FileSystem,
                 project_directory: str,
                 next_version: str,
                 build_command: Callable[[], None]) -> Release:
    """Prepares the release, builds the project with the release version and commits both versions. Every change is
    undone if any step fails or is interrupted."""
    release = prepare_release(file_system, project_directory, next_version)
    try:
        build_command()
        finish_release(file_system, release)
    except BaseException:
        abort_release(file_system, release)
        raise
    return release
