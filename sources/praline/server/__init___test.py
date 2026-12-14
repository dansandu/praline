from praline.server import create_app

from os.path import join
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import os


class ServerTest(TestCase):
    def test_packages(self):
        with TemporaryDirectory() as repository:
            packages_directory = join(repository, 'packages')
            os.makedirs(packages_directory)
            for file_name in ['org-art-x64-linux-gcc-debug-2.0.0.tar.gz',
                              'org-art-x64-linux-gcc-debug-1.0.0.tar.gz',
                              'not-a-package.tar.gz']:
                with open(join(packages_directory, file_name), 'wb'):
                    pass

            configuration = {'repository': repository, 'logging': {'version': 1}}
            with patch('praline.server.read_configuration', return_value=configuration):
                client = create_app().test_client()

            response = client.get('/packages')

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_json(), [
                'org-art-x64-linux-gcc-debug-1.0.0.tar.gz',
                'org-art-x64-linux-gcc-debug-2.0.0.tar.gz',
            ])

    def test_packages_of_empty_repository(self):
        with TemporaryDirectory() as repository:
            configuration = {'repository': repository, 'logging': {'version': 1}}
            with patch('praline.server.read_configuration', return_value=configuration):
                client = create_app().test_client()

            response = client.get('/packages')

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_json(), [])
