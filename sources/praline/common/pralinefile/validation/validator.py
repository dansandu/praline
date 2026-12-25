from praline.common.exception import PralinefileValidationException
from praline.common.pralinefile.validation.allowed_fields_validator import validate_allowed_fields
from praline.common.pralinefile.validation.architectures_validator import validate_architecture
from praline.common.pralinefile.validation.artifact_type_validator import validate_artifact_type
from praline.common.pralinefile.validation.artifact_validator import validate_artifact
from praline.common.pralinefile.validation.build_modes_validator import validate_build_modes
from praline.common.pralinefile.validation.compilers_validator import validate_compilers
from praline.common.pralinefile.validation.exported_symbols_validator import validate_exported_symbols
from praline.common.pralinefile.validation.main_service_validator import validate_main_service
from praline.common.pralinefile.validation.organization_validator import validate_organization
from praline.common.pralinefile.validation.platforms_validator import validate_platforms
from praline.common.pralinefile.validation.plugins_validator import validate_plugins
from praline.common.pralinefile.validation.scope_validator import validate_scope
from praline.common.pralinefile.validation.test_service_validator import validate_test_service
from praline.common.pralinefile.validation.unique_dependencies_validator import validate_unique_dependencies
from praline.common.pralinefile.validation.version_validator import validate_version

from typing import Any, Callable, Dict, List


def get_validators() -> List[Callable[[Dict[str, Any]], None]]:
    return [
        validate_allowed_fields,
        validate_architecture,
        validate_artifact_type,
        validate_artifact,
        validate_build_modes,
        validate_compilers,
        validate_exported_symbols,
        validate_main_service,
        validate_organization,
        validate_platforms,
        validate_plugins,
        validate_scope,
        validate_test_service,
        validate_unique_dependencies,
        validate_version,
    ]


def validate(pralinefile):
    if not isinstance(pralinefile, dict):
        raise PralinefileValidationException(
            f"Pralinefile has invalid type '{type(pralinefile)}' -- type must be dictionary")
    for validator in get_validators():
        validator(pralinefile)
