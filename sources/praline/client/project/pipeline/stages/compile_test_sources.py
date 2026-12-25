from praline.client.project.pipeline.stage_definition import StageArguments, stage


@stage(
    requirements=[
        'project_directories', 'external_headers',
        'main_headers', 'generated_main_headers',
        'test_headers', 'generated_test_headers',
        'test_sources', 'generated_test_sources',
        'formatted_sources',
    ],
    output=['test_objects']
)
def compile_test_sources(arguments: StageArguments):
    resources = arguments.resources

    headers = []
    headers.extend(resources['external_headers'])
    headers.extend(resources['generated_main_headers'])
    headers.extend(resources['generated_test_headers'])
    headers.extend(resources['main_headers'])
    headers.extend(resources['test_headers'])

    sources = []
    sources.extend(resources['generated_test_sources'])
    sources.extend(resources['test_sources'])

    resources['test_objects'] = arguments.compiler.compile_sources_using_cache(
        headers, sources, arguments.cache, arguments.progress_bar_supplier, main_sources=False)
