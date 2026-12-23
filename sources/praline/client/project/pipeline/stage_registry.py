from praline.client.project.pipeline.stage_definition import Stage
from praline.client.project.pipeline.stages.clean import clean
from praline.client.project.pipeline.stages.compile_main_executable import compile_main_executable
from praline.client.project.pipeline.stages.compile_main_sources import compile_main_sources
from praline.client.project.pipeline.stages.compile_test_executable import compile_test_executable
from praline.client.project.pipeline.stages.compile_test_sources import compile_test_sources
from praline.client.project.pipeline.stages.deploy import deploy
from praline.client.project.pipeline.stages.format import format
from praline.client.project.pipeline.stages.generate_main_farseer_cpp_sources import generate_main_farseer_cpp_sources
from praline.client.project.pipeline.stages.generate_test_farseer_cpp_sources import generate_test_farseer_cpp_sources
from praline.client.project.pipeline.stages.link_main_executable import link_main_executable
from praline.client.project.pipeline.stages.link_main_library import link_main_library
from praline.client.project.pipeline.stages.link_test_executable import link_test_executable
from praline.client.project.pipeline.stages.link_test_library import link_test_library
from praline.client.project.pipeline.stages.load_clang_format import load_clang_format
from praline.client.project.pipeline.stages.load_project_files import load_project_files
from praline.client.project.pipeline.stages.load_test_service import load_test_service
from praline.client.project.pipeline.stages.main import main
from praline.client.project.pipeline.stages.package import package
from praline.client.project.pipeline.stages.pull_dependencies import pull_dependencies
from praline.client.project.pipeline.stages.setup_project import setup_project
from praline.client.project.pipeline.stages.test import test
from praline.client.project.pipeline.stages.verify_release_commits import verify_release_commits
from praline.common.exception import StageNameConflictException

from typing import Dict


def get_stages() -> Dict[str, Stage]:
    stage_functions = [
        clean,
        compile_main_executable,
        compile_main_sources,
        compile_test_executable,
        compile_test_sources,
        deploy,
        format,
        generate_main_farseer_cpp_sources,
        generate_test_farseer_cpp_sources,
        link_main_executable,
        link_main_library,
        link_test_executable,
        link_test_library,
        load_clang_format,
        load_project_files,
        load_test_service,
        main,
        package,
        pull_dependencies,
        setup_project,
        test,
        verify_release_commits,
    ]
    stages = {}
    for function in stage_functions:
        stage = function.stage
        if stage.name in stages:
            raise StageNameConflictException(f"Multiple stage definitions named '{stage.name}'")
        stages[stage.name] = stage
    return stages
