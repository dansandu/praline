from praline.common import ArtifactManifest
from praline.common.exception import RemoteRepositoryException
from praline.common.file_system import basename, FileSystem
from praline.common.manifest_serialization import artifact_manifest_to_dictionary
from typing import Dict, List

import requests


def raise_remote_repository_exception(response: requests.Response) -> None:
    raise RemoteRepositoryException(f"request failed with status code {response.status_code}: {response.text.strip()}")


class RemoteProxy:
    def __init__(self, file_system: FileSystem, remote_repository: str):
        self.file_system       = file_system
        self.remote_repository = remote_repository.rstrip('/')

    def __repr__(self) -> str:
        return f'RemoteProxy({self.remote_repository})'

    def list_packages(self) -> List[str]:
        try:
            response = requests.get(f'{self.remote_repository}/packages')
        except requests.ConnectionError as exception:
            raise RemoteRepositoryException(f"couldn't connect to {self.remote_repository}") from exception
        if response.status_code != 200:
            raise_remote_repository_exception(response)
        return response.json()

    def pull_package(self, package_path: str) -> None:
        response = requests.get(f'{self.remote_repository}/package/{basename(package_path)}', stream=True)
        if response.status_code == 200:
            with self.file_system.open_file(package_path, 'wb') as package:
                self.file_system.copyfileobj(response.raw, package)
        else:
            raise_remote_repository_exception(response)

    def push_package(self, package_path: str, overwrite: bool = False) -> None:
        package = basename(package_path)
        headers = {'Content-type': 'application/octet-stream', 'Slug': package}
        parameters = {'overwrite': 'true'} if overwrite else {}
        with self.file_system.open_file(package_path, 'rb') as f:
            response = requests.put(f'{self.remote_repository}/package/{package}',
                                    data=f,
                                    headers=headers,
                                    params=parameters)
        if response.status_code not in (200, 201):
            raise_remote_repository_exception(response)

    def solve_dependencies(self, artifact_manifest: ArtifactManifest) -> Dict[str, str]:
        payload = {'artifact_manifest': artifact_manifest_to_dictionary(artifact_manifest)}
        response = requests.get(f'{self.remote_repository}/solve-dependencies', json=payload)
        if response.status_code != 200:
            raise_remote_repository_exception(response)
        return response.json()
