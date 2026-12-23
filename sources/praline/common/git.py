from praline.common.exception import GitException
from praline.common.file_system import FileSystem

from dataclasses import dataclass
from typing import List, Optional


@dataclass(frozen=True)
class Commit:
    identifier: str
    parents: List[str]
    message: str

    def __str__(self) -> str:
        title = self.message.partition('\n')[0]
        return f"{self.identifier[:10]} '{title}'"


class Git:
    def __init__(self, file_system: FileSystem, directory: str):
        self.file_system = file_system
        self.directory   = directory

    def execute(self, *arguments: str):
        try:
            return self.file_system.execute(['git', '-C', self.directory, *arguments])
        except FileNotFoundError as exception:
            raise GitException("Couldn't find the git executable in the path") from exception

    def run(self, *arguments: str) -> str:
        status, stdout, stderror = self.execute(*arguments)
        if status != 0:
            raise GitException(
                f"Command 'git {' '.join(arguments)}' failed with status {status}: {stderror.decode().strip()}")
        return stdout.decode().strip()

    def succeeds(self, *arguments: str) -> bool:
        status, _, _ = self.execute(*arguments)
        return status == 0

    def is_repository(self) -> bool:
        return self.succeeds('rev-parse', '--git-dir')

    def is_shallow_repository(self) -> bool:
        return self.run('rev-parse', '--is-shallow-repository') == 'true'

    def branch_exists(self, branch: str) -> bool:
        return self.succeeds('rev-parse', '--verify', '--quiet', f"refs/heads/{branch}")

    def tag_exists(self, tag: str) -> bool:
        return self.succeeds('rev-parse', '--verify', '--quiet', f"refs/tags/{tag}")

    def get_changed_tracked_files(self) -> List[str]:
        return self.run('diff', '--name-only', 'HEAD').splitlines()

    def get_commits(self, branch: str) -> List[Commit]:
        """Returns the commits of the branch such that parents always precede their children."""
        log = self.run('log', '--no-show-signature', '--topo-order', '--reverse', '-z', '--format=%H%n%P%n%B',
                       f"refs/heads/{branch}", '--')
        commits = []
        for entry in log.split('\0'):
            identifier, _, remainder = entry.partition('\n')
            parents, _, message = remainder.partition('\n')
            commits.append(Commit(identifier, parents.split(), message.strip()))
        return commits

    def get_identifiers_of_commits_changing_file(self, branch: str, path: str) -> List[str]:
        return self.run('log', '--no-show-signature', '--full-history', '--format=%H', f"refs/heads/{branch}", '--',
                        path).splitlines()

    def get_files_changed_by_commit(self, commit: str) -> List[str]:
        """Returns the paths relative to the root of the repository."""
        files = self.run('diff-tree', '--root', '--no-commit-id', '--no-renames', '--name-only', '-r', '-z', commit)
        return [path for path in files.split('\0') if path]

    def get_repository_path(self, path: str) -> str:
        """Converts a path relative to the directory into a path relative to the root of the repository."""
        return self.run('rev-parse', '--show-prefix') + path

    def read_file(self, commit: str, path: str) -> Optional[bytes]:
        """Returns the contents of the file in the given commit, or None if the commit doesn't have the file."""
        status, stdout, _ = self.execute('show', f"{commit}:./{path}")
        return stdout if status == 0 else None
