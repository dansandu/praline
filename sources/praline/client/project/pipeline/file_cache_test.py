from praline.client.project.pipeline.file_cache import FileCache
from praline.common.testing.file_system_mock import FileSystemMock
from unittest import TestCase

import json
from os.path import join


class InterruptCacheWritingError(Exception):
    pass


class CacheTest(TestCase):
    def test_key_retrieval_with_fresh_cache(self):
        file_path   = 'my_file'
        file_system = FileSystemMock()

        with FileCache(file_system, file_path, active=True) as cache:
            self.assertRaises(KeyError, cache.__getitem__, 'myKey')
    
    def test_key_retrieval_with_existing_cache(self):
        directory   = 'my'
        file_path   = join(directory, 'cache')
        data        = json.dumps({'myKey': 38}).encode()
        file_system = FileSystemMock(
            directories={
                directory
            }, 
            files={
                file_path: data
            }
        )

        with FileCache(file_system, file_path, active=True) as cache:
            self.assertEqual(cache['myKey'], 38)

        with FileCache(file_system, file_path, active=True) as cache:
            self.assertEqual(cache['myKey'], 38)

    def test_key_adding_with_fresh_cache(self):
        file_path   = join('my', 'cache')
        file_system = FileSystemMock()

        with FileCache(file_system, file_path, active=True) as cache:
            cache['dragon'] = 'blue'
            self.assertEqual(cache['dragon'], 'blue')

        with FileCache(file_system, file_path, active=True) as cache:
            cache['cat'] = 'black'
            self.assertEqual(cache['cat'], 'black')
            self.assertEqual(cache['dragon'], 'blue')

    def test_key_adding_with_existing_cache(self):
        directory   = 'my'
        file_path   = join('my', 'cache')
        data        = json.dumps({'someKey': 'someValue'}).encode()
        file_system = FileSystemMock(
            directories={
                directory
            }, 
            files={
                file_path: data
            }
        )

        with FileCache(file_system, file_path, active=True) as cache:
            cache['otherKey'] = 'otherValue'
            self.assertEqual(cache['someKey'], 'someValue')
            self.assertEqual(cache['otherKey'], 'otherValue')

        with FileCache(file_system, file_path, active=True) as cache:
            self.assertEqual(cache['someKey'], 'someValue')
            self.assertEqual(cache['otherKey'], 'otherValue')
        
    def test_key_update_with_existing_cache(self):
        directory   = 'my'
        file_path   = join(directory, 'cache')
        data        = json.dumps({'car': 'red'}).encode()
        file_system = FileSystemMock(
            directories={
                directory
            },
            files={
                file_path: data
            }
        )

        with FileCache(file_system, file_path, active=True) as cache:
            cache['car'] = 'yellow'
            self.assertEqual(cache['car'], 'yellow')

        with FileCache(file_system, file_path, active=True) as cache:
            self.assertEqual(cache['car'], 'yellow')

    def test_key_retrieval_with_default(self):
        directory   = 'my'
        file_path   = join(directory, 'cache')
        data        = json.dumps({'bike': 'green'}).encode()
        file_system = FileSystemMock(
            directories={
                directory
            },
            files={
                file_path: data
            }
        )

        with FileCache(file_system, file_path, active=True) as cache:
            self.assertEqual(cache.get('bike'), 'green')
            self.assertEqual(cache.get('bicycle'), None)
            self.assertEqual(cache.get('scooter', 'white'), 'white')

    def test_previously_added_keys_are_preserved_on_exception(self):
        file_path   = join('my', 'cache')
        file_system = FileSystemMock()

        try:
            with FileCache(file_system, file_path, active=True) as cache:
                cache['whale'] = 'blue'
                cache['dog']   = 'grey'

                raise InterruptCacheWritingError()
        except InterruptCacheWritingError:
            with FileCache(file_system, file_path, active=True) as cache:
                self.assertEqual(cache.get('whale'), 'blue')
                self.assertEqual(cache.get('dog'), 'grey')

    def test_invalid_cache_is_ignored(self):
        file_path = join('my', 'cache')

        for contents in [b'', b'{"key": ', b'\x80\x04\x95', b'[]']:
            with self.subTest(contents=contents):
                file_system = FileSystemMock(directories={'my'}, files={file_path: contents})

                with self.assertLogs('praline.client.project.pipeline.file_cache', 'WARNING'):
                    with FileCache(file_system, file_path, active=True) as cache:
                        self.assertIsNone(cache.get('key'))
                        cache['key'] = 'value'

                self.assertEqual(json.loads(file_system.files[file_path]), {'key': 'value'})

    def test_unsupported_value_preserves_the_file(self):
        file_path   = join('my', 'cache')
        file_system = FileSystemMock(directories={'my'}, files={file_path: b'{"key": "value"}'})

        with self.assertRaises(TypeError):
            with FileCache(file_system, file_path, active=True) as cache:
                cache['key'] = {1, 2}

        self.assertEqual(file_system.files[file_path], b'{"key": "value"}')

    def test_non_active_cache(self):
        file_path   = join('my', 'cache')
        file_system = FileSystemMock()

        with FileCache(file_system, file_path, active=False) as cache:
            cache['blue'] = 'sky'
        
        self.assertEqual(len(file_system.files), 0)
        
        self.assertEqual(len(file_system.directories), 0)
