from praline.client.project.pipeline.stage_definition import StageArguments
from praline.client.project.pipeline.stage_resources import StageResources
from praline.client.project.pipeline.stages.verify_release_commits import verify_release_commits
from praline.client.release import finish_release, prepare_release
from praline.common.exception import DirectUserMessageException, ReleaseException
from praline.common.file_system import FileSystem, join
from praline.common.project_structure import ProjectStructure
from praline.common.testing.progress_bar_mock import ProgressBarSupplierMock

from tempfile import TemporaryDirectory
from unittest import TestCase
import os
import subprocess


class VerifyReleaseCommitsStageTest(TestCase):
    def setUp(self):
        temporary_directory = TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.root = self.directory = temporary_directory.name
        self.git('init', '--quiet', '--initial-branch=develop')
        self.git('config', 'user.name', 'Tester')
        self.git('config', 'user.email', 'tester@example.com')
        self.git('config', 'commit.gpgsign', 'false')

    def git(self, *arguments: str) -> str:
        return subprocess.run(
            ['git', '-C', self.root, *arguments], check=True, capture_output=True, text=True).stdout.strip()

    def write(self, name: str, text: str):
        with open(join(self.directory, name), 'w') as writer:
            writer.write(text)

    def commit(self, message: str, version: str = None):
        if version != None:
            self.write('Pralinefile', f"organization: candyco\nartifact: chocolaterie\nversion: {version}\n")
        self.git('add', '.')
        self.git('commit', '--quiet', '--allow-empty', '--message', message)

    def commit_release(self, version: str, next_version: str):
        self.commit(f"Set version to {version}", version)
        self.commit(f"Set version to {next_version}", next_version)

    def verify(self, skip: bool = False, is_target_stage: bool = True) -> bool:
        with StageResources('verify_release_commits', {}, ['release_commits_verified']) as resources:
            verify_release_commits(StageArguments(
                is_target_stage=is_target_stage,
                file_system=FileSystem(),
                program_arguments={'global': {'skip_release_verification': skip}, 'byStage': {}},
                project_structure=ProjectStructure(self.directory, 'candyco', 'chocolaterie'),
                resources=resources,
                progress_bar_supplier=ProgressBarSupplierMock(self, expected_resolution=0)
            ))
        return resources['release_commits_verified']

    def assertProblems(self, *expected_problems: str):
        with self.assertRaises(ReleaseException) as context:
            self.verify()
        problems = [line for line in str(context.exception).splitlines() if line.startswith('- ')]
        self.assertEqual(len(problems), len(expected_problems), problems)
        for problem, expected_problem in zip(problems, expected_problems):
            self.assertIn(expected_problem, problem)

    def test_valid_releases(self):
        self.commit('Initial commit', '1.0.0.SNAPSHOT')
        self.commit('Add chocolate')
        self.commit_release('1.0.0', '2.0.0.SNAPSHOT')
        self.commit('Add caramel')
        self.commit_release('2.0.0', '2.0.1.SNAPSHOT')

        self.assertTrue(self.verify())

    def test_release_script(self):
        self.commit('Initial commit', '2.0.0.SNAPSHOT')
        finish_release(FileSystem(), prepare_release(FileSystem(), self.directory, '2.1.0.SNAPSHOT'))
        self.git('checkout', '--quiet', 'develop')
        self.git('merge', '--quiet', '--no-ff', '--message', 'Merge the release', 'version/2.0.0')

        self.verify()

    def test_first_version_must_be_a_snapshot(self):
        self.commit('Initial commit', '1.0.0')
        self.commit('Use snapshot version', '1.0.0.SNAPSHOT')
        self.commit_release('1.0.0', '2.0.0.SNAPSHOT')

        self.assertProblems('sets the first version to 1.0.0 but the first version must be a snapshot')

    def test_release_that_changes_other_files(self):
        self.commit('Initial commit', '1.0.0.SNAPSHOT')
        self.write('caramel.cpp', '')
        self.commit_release('1.0.0', '2.0.0.SNAPSHOT')

        self.assertProblems('must change only the Pralinefile but it also changes caramel.cpp')

    def test_old_branch_merged_after_release(self):
        self.commit('Initial commit', '1.0.0.SNAPSHOT')
        self.git('checkout', '--quiet', '-b', 'feature/caramel')
        self.commit('Add caramel')
        self.git('checkout', '--quiet', 'develop')
        self.commit_release('1.0.0', '2.0.0.SNAPSHOT')
        self.git('merge', '--quiet', '--no-ff', '--message', 'Merge caramel', 'feature/caramel')

        self.verify()

    def test_project_in_subdirectory(self):
        self.directory = join(self.root, 'chocolaterie')
        os.mkdir(self.directory)
        self.commit('Initial commit', '1.0.0.SNAPSHOT')
        self.commit('Release', '1.0.0')
        self.commit('Set version to 2.0.0.SNAPSHOT', '2.0.0.SNAPSHOT')

        self.assertProblems("its message isn't exactly 'Set version to 1.0.0'")

    def test_only_develop_is_verified(self):
        self.commit('Initial commit', '1.0.0.SNAPSHOT')
        self.git('checkout', '--quiet', '-b', 'feature/caramel')
        self.commit('Release', '1.0.0')

        self.verify()

    def test_wrong_message(self):
        self.commit('Initial commit', '1.0.0.SNAPSHOT')
        self.commit('Release 1.0.0', '1.0.0')
        self.commit('Set version to 2.0.0.SNAPSHOT', '2.0.0.SNAPSHOT')
        self.commit('Set version to 2.0.0\n\nAlso add caramel', '2.0.0')
        self.commit('Set version to 3.0.0.SNAPSHOT', '3.0.0.SNAPSHOT')

        self.assertProblems("its message isn't exactly 'Set version to 1.0.0'",
                            "its message isn't exactly 'Set version to 2.0.0'")

    def test_message_without_version_change(self):
        self.commit('Initial commit', '1.0.0.SNAPSHOT')
        self.commit('Set version to 1.0.0')

        self.assertProblems("doesn't change the version to 1.0.0")

    def test_release_set_by_multiple_commits(self):
        self.commit('Initial commit', '1.0.0.SNAPSHOT')
        self.commit_release('1.0.0', '2.0.0.SNAPSHOT')
        self.commit('Undo the release', '1.0.0.SNAPSHOT')
        self.commit_release('1.0.0', '2.0.0.SNAPSHOT')

        self.assertProblems('version 1.0.0 must be set by one commit')

    def test_release_that_does_not_succeed_its_snapshot(self):
        self.commit('Initial commit', '1.0.0.SNAPSHOT')
        self.commit_release('1.1.0', '2.0.0.SNAPSHOT')

        self.assertProblems('must succeed version 1.1.0.SNAPSHOT but it succeeds 1.0.0.SNAPSHOT')

    def test_release_that_does_not_precede_later_snapshot(self):
        self.commit('Initial commit', '1.0.0.SNAPSHOT')
        self.commit('Set version to 1.0.0', '1.0.0')
        self.assertProblems('must be immediately followed')

        self.commit('Add caramel')
        self.commit('Set version to 2.0.0.SNAPSHOT', '2.0.0.SNAPSHOT')
        self.assertProblems('must be immediately followed')

    def test_release_followed_by_same_snapshot(self):
        self.commit('Initial commit', '1.0.0.SNAPSHOT')
        self.commit_release('1.0.0', '1.0.0.SNAPSHOT')

        self.assertProblems('must be immediately followed')

    def test_missing_develop_branch(self):
        self.commit('Initial commit', '1.0.0.SNAPSHOT')
        self.git('branch', '--move', 'main')

        self.assertRaisesRegex(ReleaseException, "branch 'develop' doesn't exist", self.verify)

    def test_shallow_clone(self):
        self.commit('Initial commit', '1.0.0.SNAPSHOT')
        self.commit_release('1.0.0', '2.0.0.SNAPSHOT')
        clone = join(self.root, 'clone')
        self.git('clone', '--quiet', '--depth=1', f"file://{self.root}", clone)
        self.directory = clone

        self.assertRaisesRegex(ReleaseException, 'shallow clone', self.verify)

    def test_project_without_repository(self):
        with TemporaryDirectory() as directory:
            self.directory = directory

            self.assertRaisesRegex(ReleaseException, 'not in a git repository', self.verify)
            self.assertFalse(self.verify(skip=True, is_target_stage=False))

    def test_skipped_target_stage(self):
        self.assertRaises(DirectUserMessageException, self.verify, skip=True)
