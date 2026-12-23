from praline.client.project.pipeline.stage_definition import StageArguments, stage
from praline.common import get_library_export_header
from praline.common.exception import IllformedProjectException
from praline.common.file_system import FileSystem, join


def check_unique(file_system: FileSystem, root: str, organization: str, artifact: str):
    if len(file_system.list_directory(root)) != 1:
        raise IllformedProjectException(
            f"Directory '{root}'  must only contain the '{organization}' organization directory")
    if len(file_system.list_directory(join(root, organization))) != 1:
        raise IllformedProjectException(
            f"Directory '{join(root, organization)}' must only contain the '{artifact}'  artifact directory")


@stage(requirements=['release_commits_verified'], output=['project_directories'])
def setup_project(arguments: StageArguments):
    file_system       = arguments.file_system
    project_structure = arguments.project_structure
    artifact_manifest = arguments.artifact_manifest
    resources         = arguments.resources

    for directory in vars(project_structure).values():
        file_system.create_directory_if_missing(directory)

    organization = artifact_manifest.organization
    artifact     = artifact_manifest.artifact

    check_unique(file_system, project_structure.main_resources_root, organization, artifact)
    check_unique(file_system, project_structure.main_sources_root, organization, artifact)
    
    check_unique(file_system, project_structure.test_resources_root, organization, artifact)
    check_unique(file_system, project_structure.test_sources_root, organization, artifact)

    library_export_header_file = join(project_structure.main_sources_domain_root, 'library_export.hpp')
    library_export_header_contents = get_library_export_header(organization, artifact)

    file_system.create_file_if_missing(library_export_header_file, library_export_header_contents)

    resources['project_directories'] = True
