from praline.common import PluginScope, get_duplicates
from praline.common.exception import PralinefileValidationException

from typing import Any, Dict
import re


allowed_plugin_fields = ['source', 'scope']


# Only relative paths with forward slashes that stay inside the project are allowed because the path is also used to
# extract the plugin from the package.
source_pattern = re.compile(r"(?:\w[\w.-]*/)*\w[\w.-]*\.py", re.ASCII)


def validate_plugins(pralinefile: Dict[str, Any]):
    pralinefile['plugins'] = plugins = pralinefile.get('plugins', [])

    if not isinstance(plugins, list):
        raise PralinefileValidationException(
            f"Pralinefile plugins field has invalid type '{type(plugins)}' -- type must be list")

    allowed_scopes = [scope.value for scope in PluginScope]

    for plugin in plugins:
        if not isinstance(plugin, dict):
            raise PralinefileValidationException(
                f"Pralinefile plugin has invalid type '{type(plugin)}' -- type must be dictionary")

        for field in plugin:
            if field not in allowed_plugin_fields:
                raise PralinefileValidationException(
                    f"Pralinefile plugin has unrecognized field '{field}' -- allowed fields are {allowed_plugin_fields}")

        source = plugin.get('source')
        if not isinstance(source, str) or not source_pattern.fullmatch(source):
            raise PralinefileValidationException(
                f"Pralinefile plugin source '{source}' is not valid -- it must be the path of a python file relative to "
                "the project directory (e.g. praline_plugins/test.py)")

        scope = plugin.get('scope', PluginScope.private.value)
        if scope not in allowed_scopes:
            raise PralinefileValidationException(
                f"Pralinefile plugin scope '{scope}' is not recognized -- allowed scopes are {allowed_scopes}")
        plugin['scope'] = PluginScope(scope)

    if get_duplicates(plugins, lambda a, b: a['source'] == b['source']):
        raise PralinefileValidationException("Pralinefile cannot have multiple plugins with the same source")
