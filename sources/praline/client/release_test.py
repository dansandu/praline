from praline.client.release import (
    abort_release, finish_release, get_next_pralinefile, get_release_pralinefile, make_release, prepare_release
)
from praline.common import ArtifactVersion
from praline.common.exception import ReleaseException
from praline.common.file_system import FileSystem, join

from tempfile import TemporaryDirectory
from textwrap import dedent
from unittest import TestCase
import subprocess


snapshot_pralinefile = dedent("""\
    organization: candyco
    artifact: chocolaterie
    version: 2.0.0.SNAPSHOT
    dependencies:
    - organization: candyco
      artifact: chocolate
      version: 1.4.0.SNAPSHOT
    - artifact: caramel
      version: '3.0.1'
      organization: candyco
      scope: test
    - version: "1.0.0.SNAPSHOT" # comment
      organization: candyco
      artifact: sugar
    """)


release_pralinefile = dedent("""\
    organization: candyco
    artifact: chocolaterie
    version: 2.0.0
    dependencies:
    - organization: candyco
      artifact: chocolate
      version: 1.4.0
    - artifact: caramel
      version: '3.0.1'
      organization: candyco
      scope: test
    - version: "1.0.0" # comment
      organization: candyco
      artifact: sugar
    """)


next_pralinefile = dedent("""\
    organization: candyco
    artifact: chocolaterie
    version: 2.1.0.SNAPSHOT
    dependencies:
    - organization: candyco
      artifact: chocolate
      version: 1.4.0
    - artifact: caramel
      version: '3.0.1'
      organization: candyco
      scope: test
    - version: "1.0.0" # comment
      organization: candyco
      artifact: sugar
    """)


class ReleasePralinefileTest(TestCase):
    def test_get_release_pralinefile(self):
        self.assertEqual(get_release_pralinefile(snapshot_pralinefile), release_pralinefile)

    def test_get_release_pralinefile_without_dependencies(self):
        pralinefile = "organization: candyco\nartifact: chocolaterie\nversion: 0.3.1.SNAPSHOT\n"

        expected = "organization: candyco\nartifact: chocolaterie\nversion: 0.3.1\n"

        self.assertEqual(get_release_pralinefile(pralinefile), expected)

    def test_get_release_pralinefile_with_unsupported_format(self):
        pralinefile = dedent("""\
            organization: candyco
            artifact: chocolaterie
            version: 2.0.0.SNAPSHOT
            dependencies: [{organization: candyco, artifact: chocolate, version: 1.4.0.SNAPSHOT}]
            """)

        self.assertRaises(ReleaseException, get_release_pralinefile, pralinefile)

    def test_get_next_pralinefile(self):
        next_version = ArtifactVersion.from_string('2.1.0.SNAPSHOT')

        self.assertEqual(get_next_pralinefile(release_pralinefile, next_version), next_pralinefile)


def git(directory: str, *arguments: str) -> str:
    return subprocess.run(
        ['git', '-C', directory, *arguments], check=True, capture_output=True, text=True).stdout.strip()


class ReleaseGitTest(TestCase):
    def setUp(self):
        self.temporary_directory = TemporaryDirectory()
        self.directory = self.temporary_directory.name
        self.file_system = FileSystem()
        self.pralinefile_path = join(self.directory, 'Pralinefile')

        git(self.directory, 'init', '--quiet', '--initial-branch=develop')
        git(self.directory, 'config', 'user.name', 'Tester')
        git(self.directory, 'config', 'user.email', 'tester@example.com')
        git(self.directory, 'config', 'commit.gpgsign', 'false')
        git(self.directory, 'config', 'tag.gpgsign', 'false')
        self.write('Pralinefile', snapshot_pralinefile)
        self.write('source.cpp', 'int main() {}\n')
        git(self.directory, 'add', '.')
        git(self.directory, 'commit', '--quiet', '--message', 'Initial commit')
        self.initial_commit = git(self.directory, 'rev-parse', 'HEAD')

    def tearDown(self):
        self.temporary_directory.cleanup()

    def write(self, name: str, text: str):
        with open(join(self.directory, name), 'w') as writer:
            writer.write(text)

    def read(self, name: str) -> str:
        with open(join(self.directory, name), 'r') as reader:
            return reader.read()

    def assertUntouched(self):
        self.assertEqual(git(self.directory, 'symbolic-ref', '--short', 'HEAD'), 'develop')
        self.assertEqual(git(self.directory, 'rev-parse', 'HEAD'), self.initial_commit)
        self.assertEqual(git(self.directory, 'branch', '--list', 'version/*'), '')
        self.assertEqual(git(self.directory, 'tag', '--list'), '')
        self.assertEqual(self.read('Pralinefile'), snapshot_pralinefile)

    def test_release(self):
        release = prepare_release(self.file_system, self.directory, '2.1.0.SNAPSHOT')

        self.assertEqual(release.branch, 'version/2.0.0')
        self.assertEqual(release.tag, '2.0.0')
        self.assertEqual(release.original_branch, 'develop')
        self.assertEqual(git(self.directory, 'symbolic-ref', '--short', 'HEAD'), 'version/2.0.0')
        self.assertEqual(self.read('Pralinefile'), release_pralinefile)

        finish_release(self.file_system, release)

        self.assertEqual(self.read('Pralinefile'), next_pralinefile)
        self.assertEqual(git(self.directory, 'status', '--porcelain'), '')
        self.assertEqual(
            git(self.directory, 'log', '--format=%s', 'develop..HEAD'),
            'Set version to 2.1.0.SNAPSHOT\nSet version to 2.0.0')
        self.assertEqual(git(self.directory, 'rev-parse', '2.0.0^{commit}'), git(self.directory, 'rev-parse', 'HEAD~1'))
        self.assertEqual(git(self.directory, 'cat-file', '-t', '2.0.0'), 'tag')
        self.assertEqual(git(self.directory, 'show', '2.0.0:Pralinefile') + '\n', release_pralinefile)
        self.assertEqual(git(self.directory, 'diff', '--name-only', 'develop', 'HEAD'), 'Pralinefile')
        self.assertEqual(git(self.directory, 'diff', '--name-only', 'HEAD~1', 'HEAD'), 'Pralinefile')

    def test_abort_after_prepare(self):
        release = prepare_release(self.file_system, self.directory, '2.1.0.SNAPSHOT')

        abort_release(self.file_system, release)

        self.assertUntouched()

    def test_abort_after_finish(self):
        release = prepare_release(self.file_system, self.directory, '2.1.0.SNAPSHOT')
        finish_release(self.file_system, release)

        abort_release(self.file_system, release)

        self.assertUntouched()

    def test_finish_with_other_changes_keeps_them_after_abort(self):
        release = prepare_release(self.file_system, self.directory, '2.1.0.SNAPSHOT')
        self.write('source.cpp', 'int main()\n{\n}\n')

        self.assertRaises(ReleaseException, finish_release, self.file_system, release)

        abort_release(self.file_system, release)

        self.assertUntouched()
        self.assertEqual(self.read('source.cpp'), 'int main()\n{\n}\n')

    def test_prepare_with_uncommitted_changes(self):
        self.write('source.cpp', 'int main() { return 0; }\n')

        self.assertRaises(ReleaseException, prepare_release, self.file_system, self.directory, '2.1.0.SNAPSHOT')

    def test_prepare_ignores_untracked_files(self):
        self.write('notes.txt', 'some notes\n')

        prepare_release(self.file_system, self.directory, '2.1.0.SNAPSHOT')

    def test_prepare_with_existing_branch(self):
        git(self.directory, 'branch', 'version/2.0.0')

        self.assertRaises(ReleaseException, prepare_release, self.file_system, self.directory, '2.1.0.SNAPSHOT')

    def test_prepare_with_existing_tag(self):
        git(self.directory, 'tag', '2.0.0')

        self.assertRaises(ReleaseException, prepare_release, self.file_system, self.directory, '2.1.0.SNAPSHOT')

    def test_prepare_with_detached_head(self):
        git(self.directory, 'checkout', '--quiet', '--detach')

        self.assertRaises(ReleaseException, prepare_release, self.file_system, self.directory, '2.1.0.SNAPSHOT')

    def test_prepare_from_other_branch(self):
        git(self.directory, 'checkout', '--quiet', '-b', 'feature/chocolate')

        self.assertRaises(ReleaseException, prepare_release, self.file_system, self.directory, '2.1.0.SNAPSHOT')

        self.assertEqual(git(self.directory, 'symbolic-ref', '--short', 'HEAD'), 'feature/chocolate')
        self.assertEqual(git(self.directory, 'branch', '--list', 'version/*'), '')

    def test_prepare_with_invalid_next_version(self):
        for next_version in ['2.1.0', '2.0.0.SNAPSHOT', '1.9.9.SNAPSHOT', '2.1.SNAPSHOT', '2.+1.0.SNAPSHOT']:
            self.assertRaises(ReleaseException, prepare_release, self.file_system, self.directory, next_version)
            self.assertUntouched()

    def test_prepare_with_release_version(self):
        self.write('Pralinefile', release_pralinefile)
        git(self.directory, 'commit', '--quiet', '--all', '--message', 'Set version to 2.0.0')

        self.assertRaises(ReleaseException, prepare_release, self.file_system, self.directory, '2.1.0.SNAPSHOT')

    def test_make_release(self):
        built_pralinefiles = []

        release = make_release(self.file_system,
                               self.directory,
                               '2.1.0.SNAPSHOT',
                               lambda: built_pralinefiles.append(self.read('Pralinefile')))

        self.assertEqual(built_pralinefiles, [release_pralinefile])
        self.assertEqual(release.branch, 'version/2.0.0')
        self.assertEqual(git(self.directory, 'symbolic-ref', '--short', 'HEAD'), 'version/2.0.0')
        self.assertEqual(self.read('Pralinefile'), next_pralinefile)
        self.assertEqual(git(self.directory, 'rev-parse', '2.0.0^{commit}'), git(self.directory, 'rev-parse', 'HEAD~1'))

    def test_make_release_with_failed_build(self):
        def build():
            raise RuntimeError("Build failed")

        self.assertRaises(RuntimeError, make_release, self.file_system, self.directory, '2.1.0.SNAPSHOT', build)

        self.assertUntouched()

    def test_make_release_with_interrupted_build(self):
        def build():
            raise KeyboardInterrupt()

        self.assertRaises(KeyboardInterrupt, make_release, self.file_system, self.directory, '2.1.0.SNAPSHOT', build)

        self.assertUntouched()

    def test_make_release_with_formatted_sources(self):
        formatted_source = 'int main()\n{\n}\n'

        self.assertRaises(ReleaseException,
                          make_release,
                          self.file_system,
                          self.directory,
                          '2.1.0.SNAPSHOT',
                          lambda: self.write('source.cpp', formatted_source))

        self.assertUntouched()
        self.assertEqual(self.read('source.cpp'), formatted_source)
