from praline.common import PluginScope
from praline.common.exception import PralinefileValidationException
from praline.common.pralinefile.validation.plugins_validator import validate_plugins

from unittest import TestCase


class PluginsValidatorTest(TestCase):
    def test_valid_plugins(self):
        pralinefile = {
            'plugins': [
                {'source': 'praline_plugins/test.py', 'scope': 'public'},
                {'source': 'praline_plugins/private/test.py', 'scope': 'private'},
                {'source': 'generate.py'},
            ]
        }

        validate_plugins(pralinefile)

        self.assertEqual(pralinefile['plugins'], [
            {'source': 'praline_plugins/test.py', 'scope': PluginScope.public},
            {'source': 'praline_plugins/private/test.py', 'scope': PluginScope.private},
            {'source': 'generate.py', 'scope': PluginScope.private},
        ])

    def test_missing_plugins(self):
        pralinefile = {}

        validate_plugins(pralinefile)

        self.assertEqual(pralinefile['plugins'], [])

    def test_invalid_plugins(self):
        for plugins in [
            None,
            {'source': 'test.py'},
            ['test.py'],
            [{'scope': 'public'}],
            [{'source': 5}],
            [{'source': 'test.txt'}],
            [{'source': '/test.py'}],
            [{'source': 'C:/test.py'}],
            [{'source': '../test.py'}],
            [{'source': 'praline_plugins/../../test.py'}],
            [{'source': 'praline_plugins\\test.py'}],
            [{'source': 'test.py', 'scope': 'main'}],
            [{'source': 'test.py', 'scope': ['public']}],
            [{'source': 'test.py', 'name': 'test'}],
            [{'source': 'test.py', 'scope': 'public'}, {'source': 'test.py', 'scope': 'private'}],
        ]:
            with self.subTest(plugins=plugins):
                self.assertRaises(PralinefileValidationException, validate_plugins, {'plugins': plugins})
