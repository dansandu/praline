from praline.common import BuildMode
from praline.common.exception import PralinefileValidationException
from typing import Any, Dict


def validate_build_modes(pralinefile: Dict[str, Any]):
    allowed_build_modes = [build_mode.value for build_mode in BuildMode]
    build_modes = pralinefile.get('build_modes', allowed_build_modes)
    if not isinstance(build_modes, list):
        raise PralinefileValidationException(
            f"Pralinefile build_modes field has invalid type '{type(build_modes)}' -- type must be list")
    if not build_modes:
        raise PralinefileValidationException("Pralinefile build_modes field cannot be empty")
    converted_build_modes = []
    for build_mode in build_modes:
        if build_mode not in allowed_build_modes:
            raise PralinefileValidationException(
                f"Pralinefile build mode '{build_mode}' is not recognized -- allowed build modes are " +
                str(allowed_build_modes))
        converted_build_modes.append(BuildMode(build_mode))
    pralinefile['build_modes'] = converted_build_modes
