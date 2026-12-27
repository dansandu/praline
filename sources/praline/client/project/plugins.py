from praline.client.project.pipeline.program_arguments import packages_command
from praline.client.project.pipeline.stage_definition import Stage, collected_resources
from praline.common import ArtifactManifest, ArtifactPlugin, PluginScope, plugin_interface_version
from praline.common.exception import PluginException
from praline.common.file_system import FileSystem, join
from praline.common.package import get_plugin_package_path
from praline.common.pralinefile import read_pralinefile
from praline.common.project_structure import ProjectStructure

from dataclasses import asdict, dataclass, replace
from types import ModuleType
from typing import Any, Dict, List, Optional, Tuple
import json
import logging
import sys
import traceback


logger = logging.getLogger(__name__)


plugin_index_file_name = 'plugins.json'


@dataclass(frozen=True)
class Plugin:
    organization: str
    artifact: str
    path: str
    interface_version: int

    @property
    def supplier(self) -> str:
        return f"{self.organization}-{self.artifact}"


def get_project_plugins(project_directory: str,
                        organization: str,
                        artifact: str,
                        plugins: Tuple[ArtifactPlugin, ...],
                        scope: PluginScope) -> List[Plugin]:
    return [Plugin(organization, artifact, join(project_directory, plugin.source), plugin.interface_version)
            for plugin in plugins if plugin.scope == scope]


def get_package_plugins(artifact_manifest: ArtifactManifest, external_root: str) -> List[Plugin]:
    """Returns the public plugins of a package extracted in the given directory."""
    organization = artifact_manifest.organization
    artifact     = artifact_manifest.artifact
    return [
        Plugin(organization, artifact, join(external_root, get_plugin_package_path(organization, artifact, plugin.source)),
               plugin.interface_version)
        for plugin in artifact_manifest.plugins if plugin.scope == PluginScope.public
    ]


def remove_plugin_index(file_system: FileSystem, external_root: str):
    file_system.remove_file_if_it_exists(join(external_root, plugin_index_file_name))


def write_plugin_index(file_system: FileSystem, external_root: str, plugins: List[Plugin]):
    """Records the plugins of the pulled dependencies, so that they can be loaded without reading every package."""
    with file_system.open_file(join(external_root, plugin_index_file_name), 'wb') as writer:
        writer.write(json.dumps([asdict(plugin) for plugin in plugins], indent=4).encode())


def read_plugin_index(file_system: FileSystem, external_root: str) -> Optional[List[Plugin]]:
    """Returns the plugins of the pulled dependencies, or None if the dependencies haven't been pulled."""
    path = join(external_root, plugin_index_file_name)
    if not file_system.exists(path):
        return None
    with file_system.open_file(path, 'rb') as reader:
        return [Plugin(**plugin) for plugin in json.loads(reader.read())]


def load_plugin(file_system: FileSystem, plugin: Plugin) -> List[Stage]:
    logger.debug(f"Loading plugin '{plugin.path}' of {plugin.supplier}")

    if plugin.interface_version != plugin_interface_version:
        raise PluginException(
            f"Plugin '{plugin.path}' of {plugin.supplier} was packaged for version {plugin.interface_version} of the "
            f"plugin interface but praline uses version {plugin_interface_version} -- deploy {plugin.supplier} again "
            "with a compatible praline version")

    if not file_system.is_file(plugin.path):
        raise PluginException(f"Plugin '{plugin.path}' of {plugin.supplier} was not found")

    with file_system.open_file(plugin.path, 'rb') as reader:
        source = reader.read()

    # The source is executed directly, instead of being imported, because importing would write bytecode directories next
    # to the plugin.
    module = ModuleType(f"praline_plugins:{plugin.path}")
    module.__file__ = plugin.path
    sys.modules[module.__name__] = module
    try:
        exec(compile(source, plugin.path, 'exec'), vars(module))
    except Exception as exception:
        del sys.modules[module.__name__]
        lines = [frame.lineno for frame in traceback.extract_tb(exception.__traceback__) if frame.filename == plugin.path]
        location = f" at line {lines[-1]}" if lines else ''
        raise PluginException(
            f"Plugin '{plugin.path}' of {plugin.supplier} couldn't be loaded{location}: {type(exception).__name__}: "
            f"{exception}") from exception

    # Stages imported from other modules are ignored.
    stages = [
        replace(value.stage, supplier=plugin.supplier) for value in vars(module).values()
        if isinstance(getattr(value, 'stage', None), Stage) and value.__module__ == module.__name__
    ]
    if not stages:
        raise PluginException(f"Plugin '{plugin.path}' of {plugin.supplier} doesn't define any stage")
    return stages


def add_stages(file_system: FileSystem, stages: Dict[str, Stage], plugins: List[Plugin]) -> Dict[str, Stage]:
    result = dict(stages)
    for plugin in plugins:
        for stage in load_plugin(file_system, plugin):
            if stage.name == packages_command:
                raise PluginException(f"Stage '{stage.name}' of {plugin.supplier} has a name reserved by praline")
            if stage.name in result:
                supplier = result[stage.name].supplier
                raise PluginException(
                    f"Stage '{stage.name}' of {plugin.supplier} is already defined by "
                    f"{'another plugin of ' + supplier if supplier == plugin.supplier else supplier or 'praline'}")
            result[stage.name] = stage
    return result


def check_resource_suppliers(stages: Dict[str, Stage]):
    """Verifies that only the collected resources are supplied by more than one stage. The stages of the plugins must come
    after the stages of praline."""
    suppliers = {}
    for stage in stages.values():
        for resource in stage.output:
            if resource in collected_resources:
                continue
            if resource in suppliers:
                other = suppliers[resource]
                raise PluginException(
                    f"Stage '{stage.name}' of {stage.supplier} supplies resource '{resource}' which is already supplied "
                    f"by stage '{other.name}' of {other.supplier or 'praline'}")
            suppliers[resource] = stage


def add_plugin_stages(file_system: FileSystem,
                      stages: Dict[str, Stage],
                      dependency_plugins: List[Plugin],
                      public_plugins: List[Plugin],
                      private_plugins: List[Plugin]) -> Dict[str, Stage]:
    """Returns the given stages together with the stages of the dependencies and of the project. No plugin can redefine
    an existing stage, except that a private stage replaces the public stage of the project with the same name. This
    allows a project to build itself differently than its dependents.

    No plugin can supply a resource of another stage either, unless it's a collected resource. This also prevents the
    stages of plugins from being needed to pull the dependencies, which contain the plugins."""
    inherited_stages = add_stages(file_system, stages, dependency_plugins)
    public_stages    = add_stages(file_system, inherited_stages, public_plugins)
    private_stages   = add_stages(file_system, inherited_stages, private_plugins)
    project_stages   = {**public_stages, **private_stages}

    # The public stages are checked separately because dependents use them even if they are replaced in this project.
    check_resource_suppliers(public_stages)
    check_resource_suppliers(project_stages)

    return project_stages


def get_project_stages(file_system: FileSystem,
                       stages: Dict[str, Stage],
                       project_structure: ProjectStructure,
                       pralinefile: Dict[str, Any]) -> Dict[str, Stage]:
    """Returns the given stages together with the stages defined by the plugins of the project and of its pulled
    dependencies."""
    plugins = tuple(ArtifactPlugin(**plugin) for plugin in pralinefile['plugins'])

    def get_plugins(scope: PluginScope) -> List[Plugin]:
        return get_project_plugins(project_structure.project_directory, pralinefile['organization'],
                                   pralinefile['artifact'], plugins, scope)

    return add_plugin_stages(
        file_system,
        stages,
        read_plugin_index(file_system, project_structure.external_root) or [],
        get_plugins(PluginScope.public),
        get_plugins(PluginScope.private)
    )


def get_installed_stages(file_system: FileSystem, stages: Dict[str, Stage]) -> Tuple[Dict[str, Stage], Optional[str]]:
    """Returns the stages available without pulling the dependencies and, if some of them might be missing, a notice
    with the reason. It never fails because it's used by the help message and by commands which can fix the problem, such
    as clean. The working directory doesn't have to contain a project."""
    try:
        project_directory = file_system.get_working_directory()
        pralinefile_path  = join(project_directory, 'Pralinefile')
        if not file_system.exists(pralinefile_path):
            return stages, None

        pralinefile       = read_pralinefile(file_system, pralinefile_path)
        project_structure = ProjectStructure(project_directory, pralinefile['organization'], pralinefile['artifact'])
        project_stages    = get_project_stages(file_system, stages, project_structure, pralinefile)

        if pralinefile['dependencies'] and read_plugin_index(file_system, project_structure.external_root) is None:
            return project_stages, ("The stages defined by the plugins of the dependencies are missing because the "
                                    "dependencies haven't been pulled.\nRun 'praline.py pull_dependencies' to pull them.")
        return project_stages, None
    except Exception as exception:
        logger.warning(f"The plugins couldn't be loaded: {exception}")
        return stages, f"The stages defined by plugins are missing because of an error:\n{exception}"
