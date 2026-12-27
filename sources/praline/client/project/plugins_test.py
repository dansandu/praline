from praline.client.project.pipeline.stage_definition import Stage
from praline.client.project.pipeline.stage_registry import get_stages
from praline.client.project.plugins import (
    Plugin, add_plugin_stages, get_installed_stages, get_project_plugins, load_plugin, read_plugin_index, remove_plugin_index,
    write_plugin_index
)
from praline.common import ArtifactPlugin, PluginScope, plugin_interface_version
from praline.common.exception import PluginException
from praline.common.testing.file_system_mock import FileSystemMock

from os.path import join
from typing import Dict, List
from unittest import TestCase


def get_plugin_source(*names: str, output: str = 'checks_passed') -> bytes:
    stages = [f"@stage(output=['{output}'], exposed=True)\ndef {name}(arguments: StageArguments):\n    pass\n"
              for name in names]
    return '\n'.join(['from praline.plugin import StageArguments, stage', *stages]).encode()


class PluginsTest(TestCase):
    def create_plugins(self, artifact: str, *sources: bytes) -> List[Plugin]:
        plugins = []
        for source in sources:
            path = join('plugins', f'plugin{len(self.file_system.files)}.py')
            self.file_system.files[path] = source
            plugins.append(Plugin('org', artifact, path, plugin_interface_version))
        return plugins

    def setUp(self):
        self.file_system = FileSystemMock(directories={'plugins'})

    def add_plugin_stages(self, dependency_plugins=[], public_plugins=[], private_plugins=[]) -> Dict[str, Stage]:
        return add_plugin_stages(self.file_system, get_stages(), dependency_plugins, public_plugins, private_plugins)

    def test_load_plugin(self):
        source = get_plugin_source('first', 'second') + b'\nfrom praline.client.project.pipeline.stages.clean import clean'

        stages = load_plugin(self.file_system, *self.create_plugins('art', source))

        self.assertEqual([stage.name for stage in stages], ['first', 'second'])
        self.assertEqual([stage.supplier for stage in stages], ['org-art', 'org-art'])
        self.assertEqual(stages[0].output, ['checks_passed'])
        self.assertTrue(stages[0].exposed)

    def test_load_invalid_plugin(self):
        for source, message in [
            (b'', "doesn't define any stage"),
            (b'\nx = 1 +', 'SyntaxError'),
            (b'import praline.plugin\n\nraise ValueError("wrong value")', 'at line 3: ValueError: wrong value'),
            (b'from praline.plugin import nonexistent', 'at line 1: ImportError'),
        ]:
            with self.subTest(message=message):
                self.assertRaisesRegex(
                    PluginException, message, load_plugin, self.file_system, *self.create_plugins('art', source))

    def test_load_missing_plugin(self):
        plugin = Plugin('org', 'art', join('plugins', 'missing.py'), plugin_interface_version)

        self.assertRaisesRegex(PluginException, 'was not found', load_plugin, self.file_system, plugin)

    def test_plugin_with_another_interface_version_is_not_executed(self):
        self.create_plugins('art', b'raise RuntimeError()')

        plugin = Plugin('org', 'art', join('plugins', 'plugin0.py'), plugin_interface_version + 1)

        self.assertRaisesRegex(PluginException, 'deploy org-art again', load_plugin, self.file_system, plugin)

    def test_add_plugin_stages(self):
        stages = self.add_plugin_stages(
            dependency_plugins=self.create_plugins('dependency', get_plugin_source('inherited')),
            public_plugins=self.create_plugins('art', get_plugin_source('shared', 'public')),
            private_plugins=self.create_plugins('art', get_plugin_source('shared') + b'\nshared.stage.output.append("x")')
        )

        self.assertEqual(set(stages) - set(get_stages()), {'inherited', 'shared', 'public'})
        self.assertEqual(stages['inherited'].supplier, 'org-dependency')
        self.assertEqual(stages['shared'].output, ['checks_passed', 'x'])
        self.assertIsNone(stages['clean'].supplier)

    def test_stage_name_conflicts(self):
        def create(artifact, name):
            return self.create_plugins(artifact, get_plugin_source(name))

        for message, plugins in [
            ("'clean' of org-a is already defined by praline", {'dependency_plugins': create('a', 'clean')}),
            ("'clean' of org-a is already defined by praline", {'private_plugins': create('a', 'clean')}),
            ("'packages' of org-a has a name reserved", {'public_plugins': create('a', 'packages')}),
            ("'x' of org-b is already defined by org-a", {'dependency_plugins': create('a', 'x') + create('b', 'x')}),
            ("'x' of org-b is already defined by org-a", {
                'dependency_plugins': create('a', 'x'), 'public_plugins': create('b', 'x')}),
            ("'x' of org-b is already defined by org-a", {
                'dependency_plugins': create('a', 'x'), 'private_plugins': create('b', 'x')}),
            ("'x' of org-a is already defined by another plugin of org-a", {
                'private_plugins': create('a', 'x') + create('a', 'x')}),
        ]:
            with self.subTest(message=message):
                with self.assertRaisesRegex(PluginException, message):
                    self.add_plugin_stages(**plugins)

    def test_resource_supplier_conflicts(self):
        def create(artifact, name, output):
            return self.create_plugins(artifact, get_plugin_source(name, output=output))

        for message, plugins in [
            ("'x' of org-a supplies resource 'project_directories' .* 'setup_project' of praline", {
                'dependency_plugins': create('a', 'x', 'project_directories')}),
            ("'y' of org-b supplies resource 'r' .* 'x' of org-a", {
                'dependency_plugins': create('a', 'x', 'r') + create('b', 'y', 'r')}),
            ("'y' of org-b supplies resource 'r' .* 'x' of org-b", {
                'public_plugins': create('b', 'x', 'r'), 'private_plugins': create('b', 'y', 'r')}),
            ("'x' of org-b supplies resource 'main_sources' .* 'load_project_files' of praline", {
                'public_plugins': create('b', 'x', 'main_sources'), 'private_plugins': create('b', 'x', 'r')}),
        ]:
            with self.subTest(message=message):
                with self.assertRaisesRegex(PluginException, message):
                    self.add_plugin_stages(**plugins)

        # A private stage can supply the same resource as the public stage that it replaces.
        stages = self.add_plugin_stages(
            public_plugins=create('b', 'x', 'r'), private_plugins=create('b', 'x', 'r'))

        self.assertEqual(stages['x'].output, ['r'])

    def test_get_project_plugins(self):
        plugins = (ArtifactPlugin('a.py', PluginScope.public), ArtifactPlugin('b.py', PluginScope.private))

        self.assertEqual(get_project_plugins('project', 'org', 'art', plugins, PluginScope.public),
                         [Plugin('org', 'art', join('project', 'a.py'), plugin_interface_version)])

    def test_get_installed_stages(self):
        pralinefile = b"""\
            organization: org
            artifact: art
            version: 1.0.0
            plugins:
            - source: own.py
            """

        dependencies = b"""dependencies:
            - organization: org
              artifact: dependency
              version: 1.0.0
            """

        external_root = join('project', 'target', 'external')

        def get_plugin_stages(files, index=None):
            file_system = FileSystemMock(
                directories={external_root}, files={join('project', path): contents for path, contents in files.items()},
                working_directory='project')
            if index != None:
                write_plugin_index(file_system, external_root, index)
            stages, notice = get_installed_stages(file_system, get_stages())
            return set(stages) - set(get_stages()), notice

        own = get_plugin_source('own')

        self.assertEqual(get_plugin_stages({}), (set(), None))
        self.assertEqual(get_plugin_stages({'Pralinefile': pralinefile, 'own.py': own}), ({'own'}, None))

        stages, notice = get_plugin_stages({'Pralinefile': pralinefile + dependencies, 'own.py': own})
        self.assertEqual(stages, {'own'})
        self.assertIn("haven't been pulled", notice)

        plugin_path = join('target', 'external', 'inherited.py')
        stages, notice = get_plugin_stages(
            {'Pralinefile': pralinefile + dependencies, 'own.py': own, plugin_path: get_plugin_source('inherited')},
            [Plugin('org', 'dependency', join('project', plugin_path), plugin_interface_version)])
        self.assertEqual((stages, notice), ({'own', 'inherited'}, None))

        for files, message in [
            ({'Pralinefile': pralinefile}, 'was not found'),
            ({'Pralinefile': pralinefile, 'own.py': b'x ='}, 'SyntaxError'),
            ({'Pralinefile': b'version: 1'}, 'mandatory artifact field'),
        ]:
            with self.subTest(message=message):
                with self.assertLogs('praline.client.project.plugins', 'WARNING') as logs:
                    stages, notice = get_plugin_stages(files)
                self.assertEqual(stages, set())
                self.assertIn(message, notice)
                self.assertIn(message, logs.output[0])

    def test_plugin_index(self):
        self.assertIsNone(read_plugin_index(self.file_system, 'plugins'))

        plugins = [Plugin('org', 'art', 'a.py', 3)]

        write_plugin_index(self.file_system, 'plugins', plugins)
        self.assertEqual(read_plugin_index(self.file_system, 'plugins'), plugins)

        remove_plugin_index(self.file_system, 'plugins')
        self.assertIsNone(read_plugin_index(self.file_system, 'plugins'))
