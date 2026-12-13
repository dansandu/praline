from praline.common import ArtifactManifest, CompilerType, Platform, get_duplicates
from praline.common.compiling.clang import ClangCompilingStrategySupplier
from praline.common.compiling.clang_cl import ClangClCompilingStrategySupplier
from praline.common.compiling.compiler import Compiler, ICompilingStrategySupplier
from praline.common.compiling.gcc import GccCompilingStrategySupplier
from praline.common.compiling.msvc import MsvcCompilingStrategySupplier
from praline.common.exception import CompilerInstantiationException, NoSupportedCompilerFoundException
from praline.common.file_system import FileSystem
from praline.common.project_structure import ProjectStructure

from typing import Any, Dict, List


def get_compiling_strategy_suppliers() -> List[ICompilingStrategySupplier]:
    suppliers = [
        ClangCompilingStrategySupplier(),
        ClangClCompilingStrategySupplier(),
        GccCompilingStrategySupplier(),
        MsvcCompilingStrategySupplier(),
    ]
    duplicates = get_duplicates(suppliers, lambda a, b: a.get_type() == b.get_type())
    if duplicates:
        raise RuntimeError(f"Multiple compilers defined with the same type '{suppliers[duplicates[0][0]].get_type()}'")
    return suppliers


def get_compiling_strategy_supplier(compiler_type: CompilerType) -> ICompilingStrategySupplier:
    suppliers = get_compiling_strategy_suppliers()
    matching  = [supplier for supplier in suppliers if supplier.get_type() == compiler_type]
    if not matching:
        raise RuntimeError(f"No compiler with type '{compiler_type}' was found")
    return matching[0]


def get_preferred_compiler(file_system: FileSystem) -> CompilerType:
    platform = file_system.get_platform()
    if platform == Platform.windows:
        return CompilerType.msvc
    elif platform == Platform.linux:
        return CompilerType.gcc
    elif platform == Platform.darwin:
        return CompilerType.clang
    else:
        None


def instantiate_compiler(file_system: FileSystem,
                         configuration: Dict[str, Any],
                         artifact_manifest: ArtifactManifest,
                         project_structure: ProjectStructure,
                         compiler_name: CompilerType,
                         fallback_compilers: List[CompilerType]) -> Compiler:
    manifest           = vars(artifact_manifest)
    final_manifest     = None
    compiling_strategy = None
    if compiler_name:
        manifest['compiler'] = compiler_name
        final_manifest       = ArtifactManifest(**manifest)
        supplier             = get_compiling_strategy_supplier(compiler_name)
        compiling_strategy   = supplier.instantiate(file_system, configuration, final_manifest, project_structure)
    else:
        preferred_compiler = get_preferred_compiler(file_system)
        compilers = fallback_compilers[:]
        if preferred_compiler in fallback_compilers:
            compilers.remove(preferred_compiler)
            compilers = [preferred_compiler] + compilers

        messages = []
        for candidate in compilers:
            try:
                manifest['compiler'] = candidate
                final_manifest       = ArtifactManifest(**manifest)
                supplier             = get_compiling_strategy_supplier(candidate)
                compiling_strategy   = supplier.instantiate(file_system, configuration, final_manifest, project_structure)
                break
            except CompilerInstantiationException as e:
                messages.append(str(e))

        if compiling_strategy == None:
            raise NoSupportedCompilerFoundException(f"No suitable compiler was found:\n" + '\n'.join(messages))

    return Compiler(file_system, project_structure, final_manifest, compiling_strategy)
