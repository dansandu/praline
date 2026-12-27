# Praline
Simple C++ build tool and dependency manager. Requirements for different platforms:
- MacOS requires the Clang compiler
- Windows requires an installation of Microsoft Visual Studio
- Linux requires the GCC compiler

All platforms need Python 3.9 or later with the following packages. Run the command inside a terminal to install them:
```bash
python3.9 -m pip install flask requests pyyaml
```
## Quick setup
Clone the project to a desired directory and run the following command inside the directory:
```bash
./praline-server.sh
```
The command starts the Praline package manager server. By default, packages are stored inside the `repository/packages` directory but you can change it in the `resources/praline-server.config` file.
## Building your first artifact
Create a directory named `hello_world` and add a file named `Pralinefile` inside it with the following contents:
```yaml
organization: my_organization
artifact: hello_world
version: 1.0.0
```
Praline uses the file to build and manage artifacts for the project. Next, open the terminal in the directory and run the following commands:
```bash
export PATH=$PATH:<path to cloned repo>/sources
praline.py --artifact-type=executable --skip=format,verify_release_commits main
```
The first command adds the `praline.py` script to the path so you can easily invoke it inside the terminal. The second command invokes the script and builds the project as an executable artifact by specifying the `--artifact-type=executable` flag. The `--skip` flag lists the stages to skip. You can omit the `format` stage from the list if the `clang-format` executable path is set in the `resources/praline-client.config` file using the `clang-format-executable-path` key, or if the environment `PATH` variable contains the path to the executable. The `verify_release_commits` stage is skipped because the directory is not a git repository. After running the command the terminal should print `Hello, world!`

## Dependency scopes

```yaml
dependencies:
- organization: my_organization
  artifact: my_library
  version: 1.0.0
- organization: my_organization
  artifact: my_test_framework
  version: 1.0.0
  scope: test
```
The `scope` of a dependency can be `main` (the default) or `test`. Main dependencies are transitive: projects that depend on the artifact also pull its main dependencies. Test dependencies are pulled only when building the artifact itself, so a project must declare every artifact needed by its own tests. An artifact used by the main sources must have the `main` scope, even if the tests use it too.

## Plugins

```yaml
plugins:
- source: praline_plugins/check_headers.py
  scope: public
```
An artifact can add its own stages to praline with plugins, which are python files listed in the Pralinefile by their path relative to the project directory. The `scope` of a plugin can be `private` (the default), which means that only the artifact can use it, or `public`, which means that the plugin is packaged and can also be used by the projects that pull the artifact, following the same rules as the dependency scopes. Each plugin defines at least one stage:
```python
from praline.plugin import DirectUserMessageException, StageArguments, stage


@stage(requirements=['main_headers'], output=['checks_passed'], exposed=True)
def check_headers(arguments: StageArguments):
    file_system = arguments.file_system
    for header in arguments.resources['main_headers']:
        with file_system.open_file(header, 'r') as reader:
            if not reader.read().startswith('#pragma once'):
                raise DirectUserMessageException(f"Header '{header}' must start with #pragma once")
    arguments.resources['checks_passed'] = ['check_headers']
```
An exposed stage can be run as a command, such as `praline.py check_headers`. Any stage can require the resources supplied by other stages. The following resources can be supplied by any number of stages, including none, and each one must supply a list:
- `checks_passed` is required by the `main` and `package` stages, so the stages that supply it run before the project is run or packaged.
  A project without such stages is packaged without running any test.
- `generated_main_headers`, `generated_main_sources`, `generated_test_headers` and `generated_test_sources` are compiled together with the sources of the project. The generated main headers are also packaged.

Plugins must import praline functionality only from the `praline.plugin` module and cannot import other files of the artifact. If a new version of praline changes this interface in a way that breaks plugins, the packages containing them must be deployed again. A stage can keep values between runs in the `arguments.cache` dictionary, whose keys must be strings and whose values must be supported by JSON.

A plugin cannot define a stage with the same name as a stage of praline, of a dependency or of another plugin. The exception is that a private stage replaces the public stage with the same name of the same artifact, so an artifact can use a different stage than its dependents. A plugin also cannot supply a resource already supplied by another stage, except for the resources listed above. The stages of plugins always run after the dependencies are pulled because the dependencies contain the plugins.

The stages defined by plugins are listed by `praline.py --help`. The help message doesn't pull the dependencies, so run `praline.py pull_dependencies` first to list their stages too. Plugins are executed whenever praline runs, even for the help message, so depend only on artifacts that you trust.

Plugins can use the `find_library` and `find_executable` functions to run the artifacts that they need:
```python
runner = find_executable(arguments.compiler, 'my_organization', 'my_runner', arguments.resources['external_executables'])
```

Plugins that run an interactive command can set `log_error_output` to also write its standard error to `praline-client.log`. The standard output, such as a progress bar, is only displayed:
```python
arguments.file_system.execute_and_fail_on_bad_return([runner], interactive=True, log_error_output=True)
```

## Skipping stages

```bash
praline.py --skip=test,format deploy
```
The global `--skip` flag takes a comma-separated list of stages to skip and must be given before the command. The `format` and `verify_release_commits` stages can be skipped, together with the skippable stages defined by plugins, such as the `test` stage of a test framework. Skipping an unknown stage is an error, so `test` can be skipped only by projects that depend on a test framework. The stages needed only by a skipped stage don't run either, so skipping `test` means that the tests are not even compiled, and skipping `format` means that `clang-format` is not needed. The stage given as the command cannot be skipped.

## Releasing a version

```bash
praline_release.py --next-version=2.1.0.SNAPSHOT
```
Run this script in the project directory on the `develop` branch. If the current version in the Pralinefile is `2.0.0.SNAPSHOT`, it creates the branch `version/2.0.0` with two commits that change only the Pralinefile. The first commit, `Set version to 2.0.0`, sets the release version and drops the `.SNAPSHOT` suffix from the dependency versions. The second commit, `Set version to 2.1.0.SNAPSHOT`, sets the next version and leaves the dependency versions unchanged. Before anything is committed, the project is packaged with the release version by running `praline.py package`; global praline arguments can be passed after `--` (e.g. `praline_release.py --next-version=2.1.0.SNAPSHOT -- --skip=format`). The working tree must have no uncommitted changes to tracked files, and the build must not change any file other than the Pralinefile. If any step fails, the branch is removed and `develop` is checked out again. Nothing is pushed or tagged. After the pull request is merged, tag the `Set version to 2.0.0` commit on `develop` with `2.0.0`; tagging it earlier would be redundant because merging by rebasing changes the commit hash.

## Verifying release commits

```bash
praline.py verify_release_commits
```
The `verify_release_commits` stage runs automatically before the project is set up, so it is part of every build. It checks the history of the local `develop` branch, whichever branch is checked out:
- The first version in the Pralinefile must be a snapshot.
- Each change of the version to a release version such as `2.0.0` must be made by exactly one commit with the message `Set version to 2.0.0`.
- The release commit must change only the Pralinefile.
- The release commit must succeed the version `2.0.0.SNAPSHOT` and must be immediately followed by a commit that sets a later snapshot version.

The stage needs the whole history, so it fails in shallow clones, in projects without a git repository and in repositories without a local `develop` branch. Skip the stage to build such projects (e.g. `praline.py --skip=verify_release_commits package`).

## Deploying artifacts

```bash
praline.py deploy --overwrite
```
The `deploy` stage packages the project and pushes the package to the remote repository. The server refuses to replace a package that already exists unless the `--overwrite` flag is used.

Each package contains a `.manifest` file in JSON format with a `format_version`. A manifest with another format version, or with missing or unknown fields, is an error. If a new version of praline changes the format then all packages must be deployed again.

## Listing packages

```bash
praline.py packages --organization my_organization --build-mode release
```
The `packages` command prints the packages in the remote repository, one per line, sorted by name and then by version. It doesn't need a Pralinefile, so it can run in any directory. The list can be narrowed with the `--organization`, `--artifact`, `--architecture`, `--platform`, `--compiler` and `--build-mode` filters, which must be given after `packages`.

```bash
praline_deploy_artifacts.py dansandu-journey-2.0.0 dansandu-service_runner-develop --build-mode=release
```
The script downloads each artifact from GitHub, then builds and deploys it with `praline.py --build-mode=release --skip=verify_release_commits deploy --overwrite`. Each artifact has the form `<organization>-<artifact>-<version>`, which downloads the tag of a release version, or `<organization>-<artifact>-develop`, which downloads the `develop` branch and requires its version to be a snapshot. Artifacts are built in the given order, so each artifact must come after its dependencies. The build mode can be `debug` (the default) or `release`. The script stops at the first artifact that fails.
