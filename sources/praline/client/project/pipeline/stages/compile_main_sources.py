from praline.client.project.pipeline.stage_definition import StageArguments, stage


@stage(
    requirements=[
        'project_directories', 'external_headers',
        'generated_main_headers', 'main_headers',
        'generated_main_sources', 'main_sources',
        'formatted_sources',
    ],
    output=['main_objects']
)
def compile_main_sources(arguments: StageArguments):
    resources = arguments.resources

    headers = []
    headers.extend(resources['external_headers'])
    headers.extend(resources['generated_main_headers'])
    headers.extend(resources['main_headers'])

    sources = []
    sources.extend(resources['generated_main_sources'])
    sources.extend(resources['main_sources'])

    resources['main_objects'] = arguments.compiler.compile_sources_using_cache(
        headers, sources, arguments.cache, arguments.progress_bar_supplier, main_sources=True)
