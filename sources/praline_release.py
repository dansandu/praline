#!/usr/bin/env python3
from praline.client.release import make_release
from praline.common.configuration import read_configuration
from praline.common.exception import GitException, ReleaseException
from praline.common.file_system import FileSystem, directory_name, join
from praline.common.logging_configuration import configure_logging

from argparse import ArgumentParser
import os.path
import sys
import traceback


description = """
Releases the snapshot version of the praline project in the working directory. If the current version is
2.0.0.SNAPSHOT, the branch version/2.0.0 is created from develop with two commits: 'Set version to 2.0.0', which also
removes the snapshot suffix from the dependency versions, and 'Set version to <next-version>'. The project is packaged
with the release version before anything is committed. If any step fails, the branch is removed and develop is checked
out again. Nothing is pushed or tagged: the release commit must be tagged after the branch is merged, because merging
by rebasing changes its hash.
"""


def get_arguments():
    parser = ArgumentParser(description=description)
    parser.add_argument('--next-version',
                        dest='next_version',
                        required=True,
                        help="The snapshot version set after the release (e.g. 2.1.0.SNAPSHOT).")
    parser.add_argument('praline_arguments',
                        nargs='*',
                        metavar='-- praline-arguments',
                        help="Global praline arguments used to package the release (e.g. -- --skip-formatting).")
    return parser.parse_args()


def get_build_command(file_system: FileSystem, praline_arguments: list):
    praline_path = join(directory_name(os.path.abspath(__file__)), 'praline.py')
    command = [sys.executable, praline_path, *praline_arguments, 'package']

    def build():
        status = file_system.execute(command, interactive=True)
        if status != 0:
            raise ReleaseException(f"Packaging the release failed with status {status}")

    return build


if __name__ == '__main__':
    try:
        arguments         = get_arguments()
        configure_logging(read_configuration('praline-client.config'))
        file_system       = FileSystem()
        project_directory = file_system.get_working_directory()

        release = make_release(file_system,
                               project_directory,
                               arguments.next_version,
                               get_build_command(file_system, arguments.praline_arguments))

        print(f"Released version {release.release_version} on branch '{release.branch}' and set the next "
              f"version to {release.next_version}. Push the branch with: git push origin {release.branch}")
    except (GitException, ReleaseException) as exception:
        print(f"error: {exception}", file=sys.stderr)
        exit(1)
    except KeyboardInterrupt:
        print("error: the release was interrupted and undone", file=sys.stderr)
        exit(1)
    except Exception:
        traceback.print_exc()
        exit(1)
