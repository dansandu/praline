from praline.client.project.pipeline.stage_definition import StageArguments, stage

from typing import Optional


def skip_reason(arguments: StageArguments) -> Optional[str]:
    if len(arguments.resources['main_objects']) == 0:
        return "There are no main object files to link into a library"
    return None


@stage(
    requirements=[
        'project_directories', 'external_libraries', 'external_libraries_interfaces', 'main_objects',
    ],
    output=['main_library', 'main_library_interface', 'main_library_symbols_table'],
    skip_reason=skip_reason
)
def link_main_library(arguments: StageArguments):
    resources = arguments.resources

    main_objects                  = resources['main_objects']
    external_libraries            = resources['external_libraries']
    external_libraries_interfaces = resources['external_libraries_interfaces']

    (resources['main_library'],
     resources['main_library_interface'],
     resources['main_library_symbols_table']) = arguments.compiler.link_library_using_cache(
         main_objects,
         external_libraries,
         external_libraries_interfaces,
         arguments.cache,
         arguments.progress_bar_supplier)
