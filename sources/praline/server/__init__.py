from flask import Flask, send_from_directory, request, Response, jsonify
from praline.common.configuration import read_configuration
from praline.common.file_system import FileSystem, join
from praline.common.hashing import hash_archive
from praline.common.logging_configuration import configure_logging
from praline.common.manifest_serialization import InvalidArtifactManifestException, artifact_manifest_from_dictionary
from praline.common.package import PackageError, get_package_dependencies_recursively, get_packages_from_directory
from typing import Dict
from werkzeug.exceptions import HTTPException


def text_response(message: str, status: int) -> Response:
    return Response(message, status=status, mimetype='text/plain')


def create_app() -> Flask:
    """Application factory, found by 'flask run' when FLASK_APP is praline.server."""
    configuration = read_configuration('praline-server.config')
    configure_logging(configuration)

    file_system = FileSystem()

    server = Flask(__name__, root_path=file_system.get_working_directory())

    repository_path = join(configuration['repository'], 'packages')

    @server.errorhandler(PackageError)
    def handle_package_error(exception: PackageError) -> Response:
        server.logger.warning(f"{type(exception).__name__}: {exception}")
        return text_response(str(exception), 400)

    @server.errorhandler(HTTPException)
    def handle_http_exception(exception: HTTPException) -> Response:
        return text_response(exception.description, exception.code)

    @server.errorhandler(Exception)
    def handle_unexpected_exception(exception: Exception) -> Response:
        server.logger.exception("Unexpected error while handling the request")
        return text_response("internal server error -- check the server logs for details", 500)

    @server.route('/packages', methods=['GET'])
    def packages() -> Response:
        file_system.create_directory_if_missing(repository_path)
        return jsonify(sorted(get_packages_from_directory(file_system, repository_path)))

    @server.route('/package/<package>', methods=['GET', 'PUT'])
    def package(package) -> Response:
        file_system.create_directory_if_missing(repository_path)
        if request.method == 'GET':
            if not file_system.exists(join(repository_path, package)):
                return text_response(f"package '{package}' was not found", 404)
            return send_from_directory(repository_path, package, as_attachment=True)
        elif request.method == 'PUT':
            package_path = join(repository_path, package)
            overwrite    = request.args.get('overwrite', 'false').lower() == 'true'
            exists       = file_system.exists(package_path)
            if exists and not overwrite:
                message = (f"package '{package}' already exists -- use snapshots, increment the version or deploy "
                           "with --overwrite and try again")
                return text_response(message, 409)
            with open(package_path, 'wb') as f:
                f.write(request.stream.read())
            if exists:
                return text_response(f"successfully overwrote package '{package}'", 200)
            return text_response(f"successfully created package '{package}'", 201)

    @server.route('/solve-dependencies', methods=['GET'])
    def solve_dependencies() -> Dict[str, str]:
        file_system.create_directory_if_missing(repository_path)
        payload = request.get_json()
        try:
            artifact_manifest = artifact_manifest_from_dictionary(
                payload.get('artifact_manifest') if isinstance(payload, dict) else None)
        except InvalidArtifactManifestException as exception:
            return text_response(
                f"the manifest is invalid or incompatible with the praline version of the server -- {exception}", 400)

        dependencies = get_package_dependencies_recursively(file_system, artifact_manifest, repository_path)
        dependencies_with_hashes = {d: hash_archive(file_system, join(repository_path, d)) for d in dependencies}
        return jsonify(dependencies_with_hashes)

    return server
