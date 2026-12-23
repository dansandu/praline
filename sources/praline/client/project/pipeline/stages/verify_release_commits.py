from praline.client.project.pipeline.stage_definition import StageArguments, stage
from praline.client.release import pralinefile_name, release_source_branch
from praline.common import ArtifactVersion
from praline.common.exception import ReleaseException
from praline.common.git import Commit, Git

from typing import Dict, List, Optional
import re
import yaml


release_message_pattern = re.compile(r"Set version to (?P<version>\d+\.\d+\.\d+)")


def parse_version(version: Optional[str]) -> Optional[ArtifactVersion]:
    try:
        return ArtifactVersion.from_string(version) if version != None else None
    except ValueError:
        return None


def is_release(version: Optional[str]) -> bool:
    parsed_version = parse_version(version)
    return parsed_version != None and not parsed_version.snapshot


def is_later_snapshot(version: Optional[str], release_version: str) -> bool:
    snapshot = parse_version(version)
    release  = parse_version(release_version)
    return (
        snapshot != None and
        snapshot.snapshot and
        (snapshot.major, snapshot.minor, snapshot.patch) > (release.major, release.minor, release.patch)
    )


def read_version(git: Git, commit: str) -> Optional[str]:
    """Returns the version as it is written in the Pralinefile, or None if the commit has no Pralinefile. The rest of
    the file isn't validated because old commits may use a format which is no longer supported."""
    contents = git.read_file(commit, pralinefile_name)
    if contents == None:
        return None
    try:
        pralinefile = yaml.load(contents, Loader=yaml.SafeLoader)
    except yaml.YAMLError:
        return ''
    return str(pralinefile.get('version', '')) if isinstance(pralinefile, dict) else ''


def get_versions(git: Git, commits: List[Commit]) -> Dict[str, Optional[str]]:
    changed = set(git.get_identifiers_of_commits_changing_file(release_source_branch, pralinefile_name))
    versions = {}
    for commit in commits:
        if commit.identifier in changed:
            versions[commit.identifier] = read_version(git, commit.identifier)
        else:
            versions[commit.identifier] = versions[commit.parents[0]] if commit.parents else None
    return versions


def find_release_problems(git: Git, commits: List[Commit], versions: Dict[str, Optional[str]]) -> List[str]:
    children = {commit.identifier: [] for commit in commits}
    for commit in commits:
        for parent in commit.parents:
            children[parent].append(commit.identifier)

    pralinefile_repository_path = git.get_repository_path(pralinefile_name)

    problems = []
    releases = {}
    for commit in commits:
        version = versions[commit.identifier]
        previous_versions = [versions[parent] for parent in commit.parents if versions[parent] != None]

        if not previous_versions and is_release(version):
            problems.append(f"commit {commit} sets the first version to {version} but the first version must be a "
                            "snapshot")
            continue

        if version in previous_versions or not is_release(version):
            match = release_message_pattern.fullmatch(commit.message)
            if match:
                problems.append(f"commit {commit} doesn't change the version to {match['version']}")
            continue

        releases.setdefault(version, []).append(commit)

        expected_message = f"Set version to {version}"
        if commit.message != expected_message:
            problems.append(f"commit {commit} changes the version to {version} but its message isn't exactly "
                            f"'{expected_message}'")

        if f"{version}.SNAPSHOT" not in previous_versions:
            problems.append(f"commit {commit} must succeed version {version}.SNAPSHOT but it succeeds "
                            f"{', '.join(previous_versions)}")

        other_files = [path for path in git.get_files_changed_by_commit(commit.identifier)
                       if path != pralinefile_repository_path]
        if other_files:
            problems.append(f"commit {commit} must change only the {pralinefile_name} but it also changes "
                            f"{', '.join(other_files)}")

        if not any(is_later_snapshot(versions[child], version) for child in children[commit.identifier]):
            problems.append(f"commit {commit} must be immediately followed by a commit that sets a later snapshot "
                            "version")

    for version, release_commits in releases.items():
        if len(release_commits) > 1:
            problems.append(f"version {version} must be set by one commit but it is set by "
                            f"{', '.join(str(commit) for commit in release_commits)}")

    return problems


@stage(output=['release_commits_verified'], exposed=True, cacheable=False)
def verify_release_commits(arguments: StageArguments):
    resources = arguments.resources

    if arguments.skipOrExceptionIf(
        arguments.program_arguments['global']['skip_release_verification'],
        "Cannot verify the release commits because the skip-release-verification flag was used"
    ):
        resources['release_commits_verified'] = False
        return

    git = Git(arguments.file_system, arguments.project_structure.project_directory)

    def fail(reason: str):
        raise ReleaseException(f"{reason}\nUse the --skip-release-verification flag to skip this verification.")

    with arguments.progress_bar_supplier.create(resolution=0):
        if not git.is_repository():
            fail("Cannot verify the release commits because the project is not in a git repository")

        if git.is_shallow_repository():
            fail("Cannot verify the release commits of a shallow clone -- fetch the whole history")

        if not git.branch_exists(release_source_branch):
            fail(f"Cannot verify the release commits because the branch '{release_source_branch}' doesn't exist")

        commits  = git.get_commits(release_source_branch)
        problems = find_release_problems(git, commits, get_versions(git, commits))
        if problems:
            fail(f"The release commits on the branch '{release_source_branch}' are not valid:\n" +
                 '\n'.join(f"- {problem}" for problem in problems))

    resources['release_commits_verified'] = True
