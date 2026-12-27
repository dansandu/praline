from praline.common import ArtifactPrefix
from praline.common.compiling.compiler import Compiler
from praline.common.file_system import basename

from typing import List, Optional


def find_artifact_file(prefix: ArtifactPrefix, files: List[str]) -> Optional[str]:
    # The separator is needed because the name of an artifact can start with the name of another artifact.
    return next((file for file in files if basename(file).startswith(prefix.prefix + '-')), None)


def find_library(compiler: Compiler, organization: str, artifact: str, libraries: List[str]) -> Optional[str]:
    """Returns the path of the artifact's library from the given paths, or None if it's missing."""
    yield_descriptor = compiler.compiler_strategy.get_yield_descriptor()
    return find_artifact_file(yield_descriptor.get_library_prefix(ArtifactPrefix(f'{organization}-{artifact}')), libraries)


def find_executable(compiler: Compiler, organization: str, artifact: str, executables: List[str]) -> Optional[str]:
    """Returns the path of the artifact's executable from the given paths, or None if it's missing."""
    yield_descriptor = compiler.compiler_strategy.get_yield_descriptor()
    return find_artifact_file(
        yield_descriptor.get_executable_prefix(ArtifactPrefix(f'{organization}-{artifact}')), executables)
