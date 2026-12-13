from praline.client.project.pipeline.stage_definition import StageArguments, stage


program_arguments = [
    {
        'name': '--overwrite',
        'action': 'store_true',
        'dest': 'overwrite',
        'help': "Overwrite the package if it already exists in the remote repository.",
        'default': False
    }
]


@stage(requirements=['package'], exposed=True, program_arguments=program_arguments)
def deploy(arguments: StageArguments):
    package   = arguments.resources['package']
    overwrite = arguments.program_arguments['byStage']['overwrite']

    with arguments.progress_bar_supplier.create(resolution=0) as progress_bar:
        progress_bar.update_description(package)
        arguments.remote_proxy.push_package(package, overwrite=overwrite)
