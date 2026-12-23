from praline.common.exception import GitException
from praline.common.file_system import FileSystem

from typing import List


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

    def branch_exists(self, branch: str) -> bool:
        return self.succeeds('rev-parse', '--verify', '--quiet', f"refs/heads/{branch}")

    def tag_exists(self, tag: str) -> bool:
        return self.succeeds('rev-parse', '--verify', '--quiet', f"refs/tags/{tag}")

    def get_changed_tracked_files(self) -> List[str]:
        return self.run('diff', '--name-only', 'HEAD').splitlines()
