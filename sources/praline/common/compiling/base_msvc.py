from praline.common import (
    Architecture, ArtifactManifest, ArtifactPrefix, ExportedSymbols, BuildMode, Platform,
    get_project_building_macro, get_project_export_macro
)
from praline.common.project_structure import ProjectStructure
from praline.common.compiling.compiler import ICompilingStrategy, IYieldDescriptor
from praline.common.exception import (
    CompilationException, CompilerInstantiationException, LinkingException, PreprocessingException
)
from praline.common.file_system import FileSystem, join, directory_name
from typing import Any, Dict, List

import logging
import os.path


logger = logging.getLogger(__name__)


def get_msvc_machine(architecture: Architecture) -> str:
    if architecture == Architecture.x32:
        return 'X86'
    elif architecture == Architecture.x64:
        return 'X64'
    elif architecture ==Architecture.arm:
        return 'ARM'
    else:
        raise CompilerInstantiationException(f"Unrecognized architecture '{architecture}'")


def get_environment_file(environment_directory: str, architecture: Architecture) -> str:
    if architecture == Architecture.x32:
        batfile = 'vcvars32.bat'
    elif architecture == Architecture.x64:
        batfile = 'vcvars64.bat'
    elif architecture ==Architecture.arm:
        batfile = 'vcvarsall.bat'
    else:
        raise CompilerInstantiationException(f"Unrecognized architecture '{architecture}'")
    return os.path.join(environment_directory, batfile)


class BaseMsvcYieldDescriptor(IYieldDescriptor):
    def get_object(self, source_relative_path: str) -> str:
        return super().get_object(source_relative_path) + '.obj'

    def get_executable_and_symbols_table(self, artifact_identifier: str) -> str:
        return artifact_identifier + '.exe', artifact_identifier + '.exe.pdb'

    def get_library_and_symbols_table(self, artifact_identifier: str) -> str:
        return artifact_identifier + '.dll', artifact_identifier + '.dll.pdb'

    def get_library_interface(self, artifact_identifier: str) -> str:
        return artifact_identifier + '.lib'

    def get_executable_prefix(self, artifact_prefix: ArtifactPrefix) -> ArtifactPrefix:
        return artifact_prefix

    def get_library_prefix(self, artifact_prefix: ArtifactPrefix) -> ArtifactPrefix:
        return artifact_prefix


class BaseMsvcCompilingStrategy(ICompilingStrategy):
    def __init__(
        self,
        file_system: FileSystem,
        configuration: Dict[str, Any],
        artifact_manifest: ArtifactManifest,
        project_structure: ProjectStructure,
        compiler_name: str
    ):
        msvc_environment_key = 'msvc-environment'

        if msvc_environment_key in configuration:
            environment_directory = configuration[msvc_environment_key]
        else:
            raise RuntimeError(f"The field '{msvc_environment_key}' must set in the configuration to use the MSVC compiler")

        self.compiler_name     = compiler_name
        self.file_system       = file_system
        self.artifact_manifest = artifact_manifest
        self.project_structure = project_structure
        self.environment_file  = get_environment_file(environment_directory, artifact_manifest.architecture)
        self.machine           = get_msvc_machine(artifact_manifest.architecture)

        project_building_macro = get_project_building_macro(artifact_manifest.organization, artifact_manifest.artifact)
        normalized_project_sources_root = self.project_structure.sources_root.replace('\\', '/')
        normalized_project_root = self.project_structure.project_directory.replace('\\', '/')

        self.compiler_flags  = [
            '/analyze-', '/permissive-', '/GS', '/Gd', '/FC', '/sdl', '/fp:precise',
            '/EHsc', '/diagnostics:caret', '/errorReport:none', '/std:c++23preview', '/nologo', '/WX',
            '/W3', '/Zc:wchar_t', '/Zc:inline', '/Zc:forScope', '/Oy-', '/wd4251', '/D_CONSOLE',
            '/D_UNICODE', '/DUNICODE', f'/D{project_building_macro}',
            f'/DPRALINE_SOURCES_ROOT="{normalized_project_sources_root}"',
            f'/DPRALINE_PROJECT_ROOT="{normalized_project_root}"',
        ]

        self.linker_flags = [
            '/DYNAMICBASE', '/NXCOMPAT', '/INCREMENTAL:NO', '/MANIFEST:NO', '/ERRORREPORT:NONE',
            '/NOLOGO', '/TLBID:1', '/WX'
        ]

        self.extra_libraries_interfaces = [
            'kernel32.lib', 'user32.lib', 'gdi32.lib', 'winspool.lib', 'comdlg32.lib',
            'advapi32.lib', 'shell32.lib', 'ole32.lib', 'oleaut32.lib', 'uuid.lib',
            'odbc32.lib', 'odbccp32.lib', 'ws2_32.lib', 'ntdll.lib',
        ]

        if artifact_manifest.build_mode == BuildMode.debug:
            self.compiler_flags.extend(['/MDd', '/RTC1', '/Z7', '/Od', '/D_DEBUG'])
            self.linker_flags.extend(['/DEBUG:FULL'])
        elif artifact_manifest.build_mode == BuildMode.release:
            self.compiler_flags.extend(['/MD', '/O2', '/DNDEBUG'])
            self.linker_flags.extend(['/DEBUG:NONE'])
        else:
            raise CompilerInstantiationException(f"Unrecognized build mode '{artifact_manifest.build_mode}'")

        if artifact_manifest.platform != Platform.windows:
            raise CompilerInstantiationException(
                f"The {compiler_name} compiler does not support the '{artifact_manifest.platform}' platform")

        if not file_system.exists(self.environment_file):
            raise CompilerInstantiationException(
                f"The {compiler_name} compiler could not find environment configuration batch file")

        if compiler_name != 'cl' and file_system.which(compiler_name) == None:
            raise CompilerInstantiationException(
                f"The {compiler_name} compiler could not find the {compiler_name} executable in the PATH")

        if artifact_manifest.exported_symbols == ExportedSymbols.all:
            raise CompilerInstantiationException(
                f"The {compiler_name} compiler does not support currently exporting all symbols")

    def get_yield_descriptor(self) -> IYieldDescriptor:
        return BaseMsvcYieldDescriptor()

    def preprocess(self, headers: List[str], source_path: str, main_source: bool) -> bytes:
        include_paths = [
            '/I', self.project_structure.main_sources_root,
            '/I', self.project_structure.main_generated_sources_root,
            '/I', self.project_structure.external_headers_root
        ]
        if not main_source:
            include_paths.extend(['/I', self.project_structure.test_sources_root])
            include_paths.extend(['/I', self.project_structure.test_generated_sources_root])

        status, stdout, stderror = self.file_system.execute(
            [self.environment_file, '>nul', '2>&1', '&&', self.compiler_name, '/EP', source_path] +
            self.compiler_flags +
            include_paths
        )

        if  status != 0 or (self.compiler_name != 'cl' and len(stderror) > 0):
            raise PreprocessingException(status, stderror)

        return stdout

    def compile(self, headers: List[str], source_path: str, object_path: str, main_source: bool) -> None:
        include_paths = [
            '/I', self.project_structure.main_sources_root,
            '/I', self.project_structure.main_generated_sources_root,
            '/I', self.project_structure.external_headers_root,
        ]
        if not main_source:
            include_paths.extend(['/I', self.project_structure.test_sources_root])
            include_paths.extend(['/I', self.project_structure.test_generated_sources_root])

        status, stdout, stderror = self.file_system.execute(
            [self.environment_file, '>nul', '2>&1', '&&', self.compiler_name, f'/Fo{object_path}', '/c', source_path] +
            self.compiler_flags +
            include_paths
        )

        if  status != 0 or len(stderror) > 0:
            raise CompilationException(status, stdout, stderror)

    def link_executable(self,
                        objects: List[str],
                        libraries: List[str],
                        libraries_interfaces: List[str],
                        executable: str,
                        symbols_table: str) -> None:
        library_interface = executable[:-4] + '.lib'
        export_file       = executable[:-4] + '.exp'

        output_directory = directory_name(executable)
        link_executable_rsp_file = join(output_directory, 'link_executable.rsp')

        link_executable_arguments = ' '.join(
            [
                f'/OUT:{executable}',
                f'/MACHINE:{self.machine}',
                f'/IMPLIB:{library_interface}',
                f'/PDB:{symbols_table}'
            ] +
            self.linker_flags +
            objects +
            self.extra_libraries_interfaces +
            libraries_interfaces
        )

        with self.file_system.open_file(link_executable_rsp_file, 'w') as f:
            f.write(link_executable_arguments)

        status, stdout, stderror = self.file_system.execute(
            [self.environment_file, '>nul', '2>&1', '&&', 'lld-link', f'@{link_executable_rsp_file}']
        )

        if  status != 0 or len(stderror) > 0:
            raise LinkingException(status, stdout, stderror)

        if self.file_system.exists(export_file):
            self.file_system.remove_file(export_file)

        if self.file_system.exists(library_interface):
            self.file_system.remove_file(library_interface)


    def link_library(self,
                     objects: List[str],
                     external_libraries: List[str],
                     external_libraries_interfaces: List[str],
                     library: str,
                     library_interface: str,
                     symbols_table: str) -> None:
        export_file = library_interface[:-4] + '.exp'

        output_directory = directory_name(library)
        link_library_rsp_file = join(output_directory, 'link_library.rsp')

        link_library_arguments = ' '.join(
            [
                f'/OUT:{library}', '/DLL',
                f'/IMPLIB:{library_interface}',
                f'/MACHINE:{self.machine}',
                f'/PDB:{symbols_table}'
            ] +
            self.linker_flags +
            objects +
            self.extra_libraries_interfaces +
            external_libraries_interfaces
        )

        with self.file_system.open_file(link_library_rsp_file, 'w') as f:
            f.write(link_library_arguments)

        status, stdout, stderror = self.file_system.execute(
            [self.environment_file, '>nul', '2>&1', '&&', 'lld-link', f'@{link_library_rsp_file}']
        )

        if  status != 0 or len(stderror) > 0:
            raise LinkingException(status, stdout, stderror)

        if self.file_system.exists(export_file):
            self.file_system.remove_file(export_file)

        if not self.file_system.exists(library_interface):
            project_export_macro = get_project_export_macro(
                self.artifact_manifest.organization, self.artifact_manifest.artifact
            )

            logger.warn(f"No library interface file '{library_interface}' was created because there are no symbols "
                        f"to export -- use {project_export_macro} to export symbols")
