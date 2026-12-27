from praline.common import ArtifactDependency, ArtifactManifest, ArtifactPlugin
from praline.common.project_structure import ProjectStructure
from praline.common.compiling.compiler import Compiler
from praline.common.compiling.compiler_factory import instantiate_compiler
from praline.common.file_system import FileSystem

from typing import Any, Dict

import os.path
import yaml


resources_directory = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'resources')


def read_configuration(file_name: str) -> Dict[str, Any]:
    """Reads the given configuration file (e.g. praline-client.config) from the resources directory."""
    with open(os.path.join(resources_directory, file_name), 'r') as f:
        return yaml.load(f.read(), Loader=yaml.SafeLoader)


def get_compiler(
    file_system: FileSystem, 
    configuration: Dict[str, Any], 
    program_arguments: Dict[str, Any], 
    pralinefile: Dict[str, Any]
) -> Compiler:
    organization = pralinefile['organization']
    artifact     = pralinefile['artifact']
    version      = pralinefile['version']

    build_mode = program_arguments['global']['build_mode']
    if build_mode == None:
        build_mode = pralinefile['build_modes'][0]

    architecture = program_arguments['global']['architecture']
    if architecture == None:
        architectures = pralinefile['architectures']
        preferred_architecture = file_system.get_architecture()
        if preferred_architecture in architectures:
            architecture = preferred_architecture
        else:
            architecture = architectures[0]

    platform = program_arguments['global']['platform']
    if platform == None:
        platforms = pralinefile['platforms']
        preferred_platform = file_system.get_platform()
        if preferred_platform in platforms:
            platform = preferred_platform
        else:
            platform = platforms[0]

    exported_symbols = program_arguments['global']['exported_symbols']
    if exported_symbols == None:
        exported_symbols = pralinefile['exported_symbols']

    artifact_type = program_arguments['global']['artifact_type']
    if artifact_type == None:
        artifact_type = pralinefile['artifact_type']

    dependencies = []
    for dependency in pralinefile['dependencies']:
        dependencies.append(ArtifactDependency(**dependency))

    artifact_manifest = ArtifactManifest(
        organization=organization,
        artifact=artifact,
        version=version,
        build_mode=build_mode,
        architecture=architecture,
        platform=platform,
        compiler=None,
        exported_symbols=exported_symbols,
        artifact_type=artifact_type,
        dependencies=dependencies,
        plugins=tuple(ArtifactPlugin(**plugin) for plugin in pralinefile['plugins'])
    )
    
    project_structure = ProjectStructure(file_system.get_working_directory(), organization, artifact)
    
    compiler_name = program_arguments['global']['compiler']
    fallback_compilers = pralinefile['compilers']
    compiler = instantiate_compiler(
        file_system,
        configuration,
        artifact_manifest, 
        project_structure,
        compiler_name, 
        fallback_compilers
    )

    return compiler
