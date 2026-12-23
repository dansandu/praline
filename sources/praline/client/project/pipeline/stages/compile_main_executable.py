from praline.client.project.pipeline.stage_definition import StageArguments, stage

from typing import Optional


def skip_reason(arguments: StageArguments) -> Optional[str]:
    if arguments.resources['main_executable_source'] == None:
        return "There is no main executable source to compile"
    return None


@stage(
    requirements=[
        'project_directories', 'external_headers', 'main_farseer_cpp_headers', 'main_headers', 
        'main_executable_source', 'formatted_sources',
    ],
    output=['main_executable_object'],
    skip_reason=skip_reason
)
def compile_main_executable(arguments: StageArguments):
    resources = arguments.resources

    headers = []
    headers.extend(resources['external_headers'])
    headers.extend(resources['main_farseer_cpp_headers'])
    headers.extend(resources['main_headers'])

    main_executable_source = resources['main_executable_source']

    objects = arguments.compiler.compile_sources_using_cache(
        headers, [main_executable_source], arguments.cache, 
        arguments.progress_bar_supplier, main_sources=True)
    
    resources['main_executable_object'] = objects[0]
