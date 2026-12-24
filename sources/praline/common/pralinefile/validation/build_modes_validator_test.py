from praline.common.pralinefile.validation.build_modes_validator import validate_build_modes
from praline.common.exception import PralinefileValidationException
from unittest import TestCase


class BuildModesValidatorTest(TestCase):
    def test_valid_build_modes(self):
        pralinefile = {
            'organization': 'candyco',
            'artifact': 'chocolaterie',
            'build_modes': ['debug', 'release'],
            'version': '1.5.0'
        }
        validate_build_modes(pralinefile)

    def test_invalid_build_modes_type(self):
        pralinefile = {
            'organization': 'candyco',
            'artifact': 'chocolaterie',
            'build_modes': 'debug',
            'version': '1.5.0'
        }

        self.assertRaises(PralinefileValidationException, validate_build_modes, pralinefile)

    def test_invalid_build_modes_value(self):
        pralinefile = {
            'organization': 'candyco',
            'artifact': 'chocolaterie',
            'build_modes': ['debugrelease'],
            'version': '1.5.0'
        }

        self.assertRaises(PralinefileValidationException, validate_build_modes, pralinefile)

    def test_invalid_empty_build_modes(self):
        pralinefile = {
            'organization': 'candyco',
            'artifact': 'chocolaterie',
            'build_modes': [],
            'version': '1.5.0'
        }
        
        self.assertRaises(PralinefileValidationException, validate_build_modes, pralinefile)

    def test_valid_unset_build_modes_field(self):
        pralinefile = {
            'organization': 'candyco',
            'artifact': 'chocolaterie',
            'version': '1.5.0'
        }
        
        validate_build_modes(pralinefile)
