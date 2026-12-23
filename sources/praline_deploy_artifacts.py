#!/usr/bin/env python3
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
overwriting the existing package. Artifacts are built in the given order, so each artifact must come after its
dependencies. The script stops at the first artifact that fails.
"""


class DeployArtifactException(Exception):
    pass


def get_arguments():
    parser = ArgumentParser(description=description)
    parser.add_argument('version',
                        help="The version of the artifacts, which must be a tag of each GitHub repository.")
    parser.add_argument('--artifacts',
                        dest='artifacts',
                        nargs='+',
                        required=True,
                        help="The artifacts to deploy, in build order (e.g. --artifacts journey service_runner).")
    parser.add_argument('--build-mode',
                        dest='build_mode',
                        choices=['debug', 'release'],
                        default='debug',
                        help="The mode used to build the artifacts. Defaults to debug.")
    parser.add_argument('--organization',
                        dest='organization',
                        default='dansandu',
                        help="The GitHub organization that owns the artifact repositories. Defaults to dansandu.")
    return parser.parse_args()


def download_sources(organization: str, artifact: str, version: str, directory: str) -> str:
    url = f'https://github.com/{organization}/{artifact}/archive/refs/tags/{version}.tar.gz'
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


def deploy_artifact(organization: str, artifact: str, version: str, build_mode: str) -> None:
    praline_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'praline.py')
    with tempfile.TemporaryDirectory() as directory:
        project_directory = download_sources(organization, artifact, version, directory)
        # The archive has no git history to verify.
        command = [sys.executable, praline_path, f'--mode={build_mode}', '--skip-release-verification', 'deploy',
                   '--overwrite']
        status = subprocess.run(command, cwd=project_directory).returncode
        if status != 0:
            raise DeployArtifactException(f"building {artifact} {version} failed with status {status}")


def deploy_artifacts(organization: str, artifacts: List[str], version: str, build_mode: str) -> None:
    for artifact in artifacts:
        print(f"Building {artifact} {version}", flush=True)
        deploy_artifact(organization, artifact, version, build_mode)


if __name__ == '__main__':
    try:
        arguments = get_arguments()
        deploy_artifacts(arguments.organization, arguments.artifacts, arguments.version, arguments.build_mode)
    except DeployArtifactException as exception:
        print(f"error: {exception}", file=sys.stderr)
        exit(1)
    except KeyboardInterrupt:
        print("error: the deployment was interrupted", file=sys.stderr)
        exit(1)
    except Exception:
        traceback.print_exc()
        exit(1)
