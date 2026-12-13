from praline.client.project.pipeline.stages.deploy import deploy
from praline.client.project.pipeline.stage_definition import StageArguments
from praline.common.testing.progress_bar_mock import ProgressBarSupplierMock

from unittest import TestCase
from unittest.mock import Mock


class DeployStageTest(TestCase):
    def deploy_package(self, overwrite: bool) -> Mock:
        remote_proxy = Mock()

        stage_arguments = StageArguments(
            program_arguments={'global': {}, 'byStage': {'overwrite': overwrite}},
            remote_proxy=remote_proxy,
            resources={'package': 'package.tar.gz'},
            progress_bar_supplier=ProgressBarSupplierMock(self, expected_resolution=0)
        )

        deploy(stage_arguments)

        return remote_proxy

    def test_deploy_stage_without_overwrite(self):
        remote_proxy = self.deploy_package(overwrite=False)

        remote_proxy.push_package.assert_called_once_with('package.tar.gz', overwrite=False)

    def test_deploy_stage_with_overwrite(self):
        remote_proxy = self.deploy_package(overwrite=True)

        remote_proxy.push_package.assert_called_once_with('package.tar.gz', overwrite=True)
