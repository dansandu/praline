from praline.client.project.pipeline.stage_definition import StageArguments, stage

from typing import Optional


def skip_reason(arguments: StageArguments) -> Optional[str]:
    if len(arguments.resources['test_objects']) == 0:
        return "There are no test object files to link into a library"
    return None


@stage(
    requirements=[
        'project_directories', 'external_libraries', 'external_libraries_interfaces',
        'main_objects', 'test_objects',
    ],
    output=['test_library', 'test_library_interface', 'test_library_symbols_table'],
    skip_reason=skip_reason
)
def link_test_library(arguments: StageArguments):
    compiler          = arguments.compiler
    resources         = arguments.resources
    cache             = arguments.cache

    main_objects                  = resources['main_objects']
    test_objects                  = resources['test_objects']
    external_libraries            = resources['external_libraries']
    external_libraries_interfaces = resources['external_libraries_interfaces']

    objects = main_objects + test_objects

    (resources['test_library'], 
     resources['test_library_interface'],
     resources['test_library_symbols_table']) = compiler.link_library_using_cache(
        objects, external_libraries, external_libraries_interfaces, cache, 
        arguments.progress_bar_supplier, test_library=True)
