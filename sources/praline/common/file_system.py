from praline.common import Architecture, Platform
from praline.common.exception import ProcessExecutionException

import os
import os.path
import pathlib
import platform
import re
import shutil
import subprocess
import sys
import tarfile

from logging import getLogger
from typing import Any, IO, List, Dict


logger = getLogger(__name__)


terminal_escape_sequence = re.compile(r'\x1B\[[0-?]*[ -/]*[@-~]')


def directory_name(path : str) -> str:
    return os.path.dirname(path)


def join(path: str, *paths: str) -> str:
    return os.path.join(path, *paths)


def relative_path(path: str, start: str) -> str:
    return os.path.relpath(path, start)


def get_separator() -> str:
    return os.path.sep


def basename(path: str) -> str:
    return os.path.basename(path)


def normalized_path(path: str) -> str:
    return os.path.normpath(path)


def common_path(paths: List[str]) -> str:
    return os.path.commonpath(paths)


def get_path_without_extension(path: str) -> str:
    index = path.rfind('.')
    if index >= 0:
        return path[:index]
    else:
        return path


def is_subpath(root, path):
    return pathlib.Path(root) in pathlib.Path(path).parents


class FileSystem:
    def execute(self, 
                command: List[str], 
                add_to_library_path: List[str] = [], 
                interactive: bool = False, 
                add_to_env: Dict[str, str] = {},
                log_error_output: bool = False):
        """Runs the command and returns its status, together with its output if it's not interactive. The output of an
        interactive command goes to the terminal. If log_error_output is set, the standard error of an interactive
        command is still displayed as it's written, but it's also logged without terminal escape sequences. It's logged
        with the info level because the console handler would display it again if it was logged as an error."""
        if log_error_output and not interactive:
            raise ValueError("The error output can be logged only for interactive commands")

        environment = dict(os.environ)
        if add_to_library_path:
            if sys.platform == 'linux' or sys.platform == 'darwin':
                environment['LD_LIBRARY_PATH'] = os.pathsep + os.pathsep.join(add_to_library_path)
            elif sys.platform == 'win32':
                environment['PATH'] += os.pathsep + os.pathsep.join(add_to_library_path)
            else:
                raise RuntimeError(f"Couldn't change library path -- unsupported platform '{sys.platform}'")
        
        for key, value in add_to_env.items():
            if key in environment:
                raise RuntimeError(f"Variable '{key}' already present in environment")
            else:
                environment[key] = value
        
        logger.debug(f"Creating subprocess with arguments {command} and environment {environment}")

        if log_error_output:
            process = subprocess.Popen(command, shell=(os.name == 'nt'), stderr=subprocess.PIPE, env=environment)
            stderror = bytearray()
            with process.stderr:
                while chunk := process.stderr.read1():
                    sys.stderr.buffer.write(chunk)
                    sys.stderr.buffer.flush()
                    stderror += chunk
            process.wait()
            if stderror:
                text = stderror.decode(errors='replace').replace('\r\n', '\n').rstrip()
                logger.info(f"Command {command} wrote to standard error:\n{terminal_escape_sequence.sub('', text)}")
            return process.returncode
        elif interactive:
            process = subprocess.Popen(command, shell=(os.name == 'nt'), env=environment)
            process.wait()
            return process.returncode
        else:
            process = subprocess.Popen(command, 
                                       shell=(os.name == 'nt'), 
                                       stdout=subprocess.PIPE, 
                                       stderr=subprocess.PIPE, 
                                       env=environment)
            stdout, stderror = process.communicate()
            return process.returncode, stdout, stderror

    def execute_and_fail_on_bad_return(self, 
                                       command: List[str], 
                                       add_to_library_path: List[str] = [], 
                                       interactive: bool = False, 
                                       add_to_env: Dict[str, str] = {},
                                       log_error_output: bool = False):
        if interactive:
            status = self.execute(command, 
                                  add_to_library_path=add_to_library_path, 
                                  interactive=True, 
                                  add_to_env=add_to_env,
                                  log_error_output=log_error_output)
            
            if status != 0:
                raise ProcessExecutionException(status, stdout=b'', stderror=b'')
        else:
            status, stdout, stderror = self.execute(command, 
                                                    add_to_library_path=add_to_library_path, 
                                                    add_to_env=add_to_env,
                                                    log_error_output=log_error_output)
            if status != 0 or stderror:
                raise ProcessExecutionException(status, stdout, stderror)

    def exists(self, path: str) -> bool:
        return path != None and os.path.exists(path)

    def is_file(self, path: str) -> bool:
        return os.path.isfile(path)

    def is_directory(self, path: str) -> bool:
        return os.path.isdir(path)

    def create_file_if_missing(self, path: str, contents: str = '') -> None:
        if not os.path.exists(path):
            logger.debug(f"Creating file '{path}'")
            os.makedirs(name=directory_name(path), exist_ok=True)
            with open(path, 'w') as f:
                f.write(contents)
        elif not self.is_file(path):
            raise RuntimeError(f"Path '{path}' already exists and is not a file")

    def create_directory_if_missing(self, path: str) -> None:
        if not self.exists(path):
            logger.debug(f"Creating directory '{path}'")
            os.makedirs(path)
        elif not self.is_directory(path):
            raise RuntimeError(f"Path '{path}' already exists and is not a directory")

    def list_directory(self, directory: str, hidden: bool = False) -> List[str]:
        return [entry for entry in os.scandir(directory) if hidden or not entry.name.startswith('.')]

    def files_in_directory(self, directory: str, hidden: bool = False) -> List[str]:
        return [join(r, f) for r, _, files in os.walk(directory) for f in files if hidden or not f.startswith('.')]

    def open_file(self, path: str, mode: str) -> IO[Any]:
        return open(path, mode)

    def get_working_directory(self) -> str:
        return os.getcwd()

    def remove_directory_recursively(self, directory: str) -> None:
        shutil.rmtree(directory)

    def remove_directory_recursively_if_it_exists(self, directory: str) -> None:
        if self.exists(directory):
            self.remove_directory_recursively(directory)

    def remove_file(self, path) -> None:
        os.remove(path)

    def remove_file_if_it_exists(self, path) -> None:
        if self.exists(path):
            self.remove_file(path)

    def which(self, thing: str) -> str:
        directories = os.environ["PATH"].split(os.pathsep)
        current = directory_name(thing)
        if current:
            directories.append(current)
        for directory in directories:
            if self.exists(directory):
                for entry in os.scandir(directory):
                    path = join(directory, entry.name)
                    if thing == os.path.splitext(entry.name)[0] and os.access(path, os.X_OK) and entry.is_file():
                        return entry.path
        return None

    def get_architecture(self) -> str:
        m = platform.machine()
        if m == 'i386':
            return Architecture.x32
        elif m == 'AMD64' or m == 'x86_64':
            return Architecture.x64
        else:
            raise RuntimeError(f"Unrecognized architecture '{m}'")

    def get_platform(self) -> str:
        if sys.platform == 'win32':
            return Platform.windows
        elif sys.platform == 'linux':
            return Platform.linux
        elif sys.platform == 'darwin':
            return Platform.darwin
        else:
            raise RuntimeError(f"Unrecognized platform '{sys.platform}'")

    def open_tarfile(self, path: str, mode: str):
        return tarfile.open(path, mode)

    def copyfileobj(self, source, destination):
        shutil.copyfileobj(source, destination)

    def print(self, *args, **kwargs):
        print(*args, **kwargs)
