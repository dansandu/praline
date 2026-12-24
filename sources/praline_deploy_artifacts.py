#!/usr/bin/env python3
from praline.client.deploy_artifacts import (
    ArtifactIdentifier, DeployArtifactException, parse_artifact_identifier, verify_development_version
)
from praline.common.file_system import FileSystem
from praline.common.pralinefile import read_pralinefile

from argparse import ArgumentParser
from typing import List

import os.path
import requests
import subprocess
import sys
import tarfile
import tempfile
import traceback


description = """
Downloads the given version of each artifact from GitHub, then builds it and deploys it to the remote repository,
overwriting the existing package. The latest snapshot is deployed by using develop as the version. Artifacts are built
in the given order, so each artifact must come after its dependencies. The script stops at the first artifact that fails.
"""


def get_arguments():
    parser = ArgumentParser(description=description)
    parser.add_argument('artifacts',
                        nargs='+',
                        type=parse_artifact_identifier,
                        metavar='artifact',
                        help="The artifacts to deploy, in build order. Each one has the form "
                             "<organization>-<artifact>-<version>, where the version is a tag of the GitHub "
                             "repository, or <organization>-<artifact>-develop, which uses the develop branch.")
    parser.add_argument('--build-mode',
                        dest='build_mode',
                        choices=['debug', 'release'],
                        default='debug',
                        help="The mode used to build the artifacts. Defaults to debug.")
    return parser.parse_args()


def download_sources(identifier: ArtifactIdentifier, directory: str) -> str:
    url = identifier.archive_url
    response = requests.get(url, stream=True)
    if response.status_code != 200:
        raise DeployArtifactException(f"downloading {url} failed with status code {response.status_code}")

    with tarfile.open(fileobj=response.raw, mode='r|gz') as archive:
        if hasattr(tarfile, 'data_filter'):
            archive.extractall(directory, filter='data')
        else:
            archive.extractall(directory)

    entries = os.listdir(directory)
    if len(entries) != 1 or not os.path.isdir(os.path.join(directory, entries[0])):
        raise DeployArtifactException(f"the archive {url} must contain exactly one top level directory")
    return os.path.join(directory, entries[0])


def deploy_artifact(identifier: ArtifactIdentifier, build_mode: str) -> None:
    praline_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'praline.py')
    with tempfile.TemporaryDirectory() as directory:
        project_directory = download_sources(identifier, directory)
        pralinefile = read_pralinefile(FileSystem(), os.path.join(project_directory, 'Pralinefile'))
        verify_development_version(identifier, pralinefile)
        # The archive has no git history to verify.
        command = [sys.executable, praline_path, f'--build-mode={build_mode}', '--skip=verify_release_commits',
                   'deploy', '--overwrite']
        status = subprocess.run(command, cwd=project_directory).returncode
        if status != 0:
            raise DeployArtifactException(f"building {identifier} failed with status {status}")


def deploy_artifacts(identifiers: List[ArtifactIdentifier], build_mode: str) -> None:
    for identifier in identifiers:
        print(f"Building {identifier}", flush=True)
        deploy_artifact(identifier, build_mode)


if __name__ == '__main__':
    try:
        arguments = get_arguments()
        deploy_artifacts(arguments.artifacts, arguments.build_mode)
    except DeployArtifactException as exception:
        print(f"error: {exception}", file=sys.stderr)
        exit(1)
    except KeyboardInterrupt:
        print("error: the deployment was interrupted", file=sys.stderr)
        exit(1)
    except Exception:
        traceback.print_exc()
        exit(1)
