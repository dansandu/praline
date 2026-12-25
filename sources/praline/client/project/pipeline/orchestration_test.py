from praline.client.project.pipeline.orchestration import create_pipeline, invoke_stage, requires_dependencies
from praline.client.project.pipeline.stage_definition import Stage, StageArguments
from praline.common.exception import (
    CyclicStagesException, DirectUserMessageException, InvalidCollectedResourceException, MultipleSuppliersException,
    UnsatisfiableStageException
)
from praline.common.testing.file_system_mock import FileSystemMock
from praline.common.project_structure import ProjectStructure

import pickle
from os.path import join
from unittest import TestCase


class OrchestrationTest(TestCase):
    def setUp(self):
        self.program_arguments = {'global': {'skipped_stages': []}, 'byStage': {}}

    def create_stage(self, name, requirements, output, exposed=False, cacheable=False, invoker=lambda _: None,
                     skip_reason=lambda _: None):
        return Stage(
            name=name,
            requirements=requirements,
            output=output,
            program_arguments=[],
            exposed=exposed,
            skippable=False,
            cacheable=cacheable,
            skip_reason=skip_reason,
            invoker=invoker
        )

    def test_create_pipeline(self):
        #
        #        F
        #       / \
        #      D   E
        #     /    |\
        #    A     B C
        #
        stages = {
            'A': self.create_stage('A',         [], ['a']),
            'B': self.create_stage('B',         [], ['b']),
            'C': self.create_stage('C',         [], ['c']),
            'D': self.create_stage('D',      ['a'], ['d']),
            'E': self.create_stage('E', ['b', 'c'], ['e']),
            'F': self.create_stage('F', ['d', 'e'],    []),
        }

        pipeline = create_pipeline('F', stages)

        self.assertEqual(pipeline, ['A', 'D', 'B', 'C', 'E', 'F'])

    def test_create_pipeline_with_skipped_stage(self):
        #
        #        F
        #       / \
        #      D   E
        #     / \ / \
        #    A   B   C
        #
        stages = {
            'A': self.create_stage('A',         [], ['a']),
            'B': self.create_stage('B',         [], ['b']),
            'C': self.create_stage('C',         [], ['c']),
            'D': self.create_stage('D', ['a', 'b'], ['d']),
            'E': self.create_stage('E', ['b', 'c'], ['e']),
            'F': self.create_stage('F', ['d', 'e'],    []),
        }

        self.assertEqual(create_pipeline('F', stages, ['D']), ['D', 'B', 'C', 'E', 'F'])

    def test_create_pipeline_with_skipped_target_stage(self):
        stages = {'A': self.create_stage('A', [], ['a'])}

        self.assertRaises(DirectUserMessageException, create_pipeline, 'A', stages, ['A'])

    def test_create_pipeline_with_cycles(self):
        #
        #   -> C
        #   |  |
        #   |  B
        #   |  |
        #   -- A
        #
        stages = {
            'A': self.create_stage('A', ['c'], ['a']),
            'B': self.create_stage('B', ['a'], ['b']),
            'C': self.create_stage('C', ['b'], ['c']),
        }

        self.assertRaises(CyclicStagesException, create_pipeline, 'C', stages)

    def test_create_pipeline_with_multiple_suppliers(self):
        stages     = {
            'A': self.create_stage('A',    [], ['x']),
            'B': self.create_stage('B',    [], ['x']),
            'C': self.create_stage('C', ['x'], ['c']),
        }

        self.assertRaises(MultipleSuppliersException, create_pipeline, 'C', stages)

    def test_create_pipeline_with_no_suppliers(self):
        stages     = {
            'A': self.create_stage('A',              [], ['a']),
            'B': self.create_stage('B',              [], ['b']),
            'C': self.create_stage('C', ['a', 'b', 'x'], ['c']),
        }

        self.assertRaises(UnsatisfiableStageException, create_pipeline, 'C', stages)

    def test_create_pipeline_with_collected_resources(self):
        stages = {
            'A': self.create_stage('A', [], ['generated_main_headers', 'generated_main_sources']),
            'B': self.create_stage('B', [], ['generated_main_sources']),
            'C': self.create_stage('C', ['generated_main_headers', 'generated_main_sources', 'checks_passed'], []),
        }

        self.assertEqual(create_pipeline('C', stages), ['A', 'B', 'C'])

    def invoke_stage_with_collected_resource(self, suppliers, skipped_stages=[]):
        def consume(arguments: StageArguments):
            self.collected = arguments.resources['checks_passed']

        def create_supplier(name, value, skip_reason):
            def supply(arguments: StageArguments):
                arguments.resources['checks_passed'] = value

            return self.create_stage(name, [], ['checks_passed'], invoker=supply, skip_reason=lambda _: skip_reason)

        stages = {name: create_supplier(name, value, skip_reason) for name, value, skip_reason in suppliers}
        stages['consumer'] = self.create_stage('consumer', ['checks_passed'], [], invoker=consume)

        project_structure = ProjectStructure('project', 'org', 'art')

        file_system = FileSystemMock({project_structure.project_directory},
                                     working_directory=project_structure.project_directory)

        self.program_arguments['global']['skipped_stages'] = skipped_stages

        invoke_stage(file_system, None, self.program_arguments, None, project_structure, None, None, 'consumer', stages)

        return self.collected

    def test_invoke_stage_with_collected_resource(self):
        self.assertEqual(self.invoke_stage_with_collected_resource([]), [])

        suppliers = [('A', ['a', 'b'], None), ('B', ['c'], None), ('C', ['d'], 'not needed')]

        self.assertEqual(self.invoke_stage_with_collected_resource(suppliers), ['a', 'b', 'c'])
        self.assertEqual(self.invoke_stage_with_collected_resource(suppliers, skipped_stages=['A']), ['c'])

    def test_invoke_stage_with_invalid_collected_resource(self):
        self.assertRaises(
            InvalidCollectedResourceException, self.invoke_stage_with_collected_resource, [('A', 'a', None)])

    def test_requires_dependencies(self):
        stages = {
            'pull_dependencies': self.create_stage('pull_dependencies', [], ['external_headers']),
            'compile':           self.create_stage('compile', ['external_headers'], ['objects']),
            'package':           self.create_stage('package', ['objects'], []),
            'clean':             self.create_stage('clean', [], []),
        }

        self.assertTrue(requires_dependencies('pull_dependencies', stages))
        self.assertTrue(requires_dependencies('package', stages))
        self.assertTrue(requires_dependencies('stage_of_a_plugin', stages))
        self.assertFalse(requires_dependencies('package', stages, ['compile']))
        self.assertFalse(requires_dependencies('package', stages, ['package']))
        self.assertFalse(requires_dependencies('clean', stages))

    def test_invoke_stage(self):
        #
        #       A
        #     /   \
        #   B       C -> D
        #   |     / |
        #   E <- F  G    H
        #
        def ai(arguments: StageArguments):
            self.assertEqual(len(arguments.cache), 0)
            self.assertEqual(arguments.resources['b'], 'b_value')
            self.assertEqual(arguments.resources['c'], 'c_value')
            self.assertEqual(len(arguments.program_arguments['byStage']), 0)
            arguments.resources['a'] = 'a_value'

        def bi(arguments: StageArguments):
            self.assertEqual(len(arguments.cache), 0)
            self.assertEqual(arguments.resources['e'], 'e_value')
            self.assertEqual(len(arguments.program_arguments['byStage']), 0)
            arguments.resources['b'] = 'b_value'

        def ci(arguments: StageArguments):
            self.assertEqual(len(arguments.cache), 0)
            self.assertEqual(arguments.resources['d'], 'd_value')
            self.assertEqual(arguments.resources['f'], 'f_value')
            self.assertEqual(arguments.resources['g'], 'g_value')
            self.assertEqual(arguments.program_arguments['byStage']['some-argument'], 'some_value')
            arguments.resources['c'] = arguments.cache['c'] = 'c_value'

        def di(arguments: StageArguments):
            self.assertEqual(len(arguments.cache), 0)
            self.assertEqual(len(arguments.program_arguments['byStage']), 0)
            arguments.resources['d'] = arguments.cache['d'] = 'd_value'

        def ei(arguments: StageArguments):
            self.assertEqual(len(arguments.cache), 0)
            self.assertEqual(len(arguments.program_arguments['byStage']), 0)
            arguments.resources['e'] = arguments.cache['e'] = 'e_value'

        def fi(arguments: StageArguments):
            self.assertEqual(len(arguments.cache), 0)
            self.assertEqual(arguments.resources['e'], 'e_value')
            self.assertEqual(len(arguments.program_arguments['byStage']), 0)
            arguments.resources['f'] = arguments.cache['f'] = 'f_value'

        def gi(arguments: StageArguments):
            self.assertEqual(len(arguments.cache), 0)
            self.assertEqual(len(arguments.program_arguments['byStage']), 0)
            arguments.resources['g'] = arguments.cache['g'] = 'g_value'

        def hi(arguments: StageArguments):
            self.fail("stage H shouldn't be invoked")

        stages = {
            'A': self.create_stage('A',      ['b', 'c'], ['a'], False, False, ai),
            'B': self.create_stage('B',           ['e'], ['b'], False, False, bi),
            'C': self.create_stage('C', ['d', 'f', 'g'], ['c'], True,  True,  ci),
            'D': self.create_stage('D',              [], ['d'], False, True,  di),
            'E': self.create_stage('E',              [], ['e'], False, False, ei),
            'F': self.create_stage('F',           ['e'], ['f'], False, False, fi),
            'G': self.create_stage('G',              [], ['g'], False, True,  gi),
            'H': self.create_stage('H',              [], ['h'], False, False, hi),
        }

        project_structure = ProjectStructure('project', 'org', 'art')

        file_system = FileSystemMock({
                project_structure.project_directory
            },
            working_directory=project_structure.project_directory
        )

        program_arguments = {
            'global': {'skipped_stages': []},
            'byStage': {'C': { 'some-argument': 'some_value' }}
        }

        invoke_stage(file_system, None, program_arguments, None, project_structure, None, None, 'A', stages)

        cache_path = join('project', 'target', 'cache.pickle')

        expected_cache = {
            'C': {'c': 'c_value'},
            'D': {'d': 'd_value'},
            'G': {'g': 'g_value'},
        }

        self.assertEqual(pickle.loads(file_system.files[cache_path]), expected_cache)

    def test_invoke_stage_with_skipped_stage(self):
        def ai(arguments: StageArguments):
            self.assertIsNone(arguments.resources['b'])
            self.assertIsNone(arguments.resources['x'])
            arguments.resources['a'] = 'a_value'
            invoked.append('A')

        def fail(arguments: StageArguments):
            self.fail("skipped stages and their requirements shouldn't be invoked")

        invoked = []

        stages = {
            'A': self.create_stage('A', ['b', 'x'],      ['a'], cacheable=True, invoker=ai),
            'B': self.create_stage('B',      ['c'], ['b', 'x'], cacheable=True, invoker=fail),
            'C': self.create_stage('C',         [],      ['c'], cacheable=True, invoker=fail),
        }

        project_structure = ProjectStructure('project', 'org', 'art')
        cache_path        = join('project', 'target', 'cache.pickle')

        file_system = FileSystemMock(
            {project_structure.project_directory, project_structure.target_root},
            files={cache_path: pickle.dumps({'B': {'b': 'cached'}})},
            working_directory=project_structure.project_directory
        )

        self.program_arguments['global']['skipped_stages'] = ['B']

        invoke_stage(file_system, None, self.program_arguments, None, project_structure, None, None, 'A', stages)

        self.assertEqual(invoked, ['A'])
        self.assertEqual(pickle.loads(file_system.files[cache_path]), {'A': {}, 'B': {'b': 'cached'}})

    def invoke_stage_with_skip_reason(self, target_stage: str):
        def ai(arguments: StageArguments):
            self.assertIsNone(arguments.resources['b'])
            self.assertIsNone(arguments.resources['x'])
            arguments.resources['a'] = 'a_value'
            self.invoked.append('A')

        def bi(arguments: StageArguments):
            self.fail("stage B shouldn't be invoked")

        def ci(arguments: StageArguments):
            arguments.resources['c'] = 'c_value'
            self.invoked.append('C')

        self.invoked = []

        stages = {
            'A': self.create_stage('A', ['b', 'x'],      ['a'], invoker=ai),
            'B': self.create_stage('B',      ['c'], ['b', 'x'], invoker=bi,
                                   skip_reason=lambda arguments: f"c is {arguments.resources['c']}"),
            'C': self.create_stage('C',         [],      ['c'], invoker=ci),
        }

        project_structure = ProjectStructure('project', 'org', 'art')

        file_system = FileSystemMock({project_structure.project_directory},
                                     working_directory=project_structure.project_directory)

        invoke_stage(file_system, None, self.program_arguments, None, project_structure, None, None, target_stage,
                     stages)

    def test_invoke_stage_with_skip_reason(self):
        self.invoke_stage_with_skip_reason('A')

        self.assertEqual(self.invoked, ['C', 'A'])

    def test_invoke_target_stage_with_skip_reason(self):
        self.assertRaisesRegex(DirectUserMessageException, 'c is c_value', self.invoke_stage_with_skip_reason, 'B')

        self.assertEqual(self.invoked, ['C'])

    def test_invoke_stage_with_state_of_previous_pipeline(self):
        def create_invoker(name, resource, value):
            def invoker(arguments: StageArguments):
                invoked.append(name)
                arguments.resources[resource] = value
            return invoker

        def consume(arguments: StageArguments):
            self.assertEqual(arguments.resources['a'], 'a_value')
            self.assertEqual(arguments.resources['checks_passed'], ['b', 'c'])
            self.assertIsNone(arguments.resources['s'])
            invoked.append('D')

        invoked = []

        stages = {
            'S': self.create_stage('S',                            [],             ['s']),
            'A': self.create_stage('A',                         ['s'],             ['a'], invoker=create_invoker('A', 'a', 'a_value')),
            'B': self.create_stage('B',                         ['a'], ['checks_passed'], invoker=create_invoker('B', 'checks_passed', ['b'])),
            'C': self.create_stage('C',                         ['a'], ['checks_passed'], invoker=create_invoker('C', 'checks_passed', ['c'])),
            'D': self.create_stage('D', ['a', 's', 'checks_passed'],                  [], invoker=consume),
        }

        project_structure = ProjectStructure('project', 'org', 'art')

        file_system = FileSystemMock({project_structure.project_directory},
                                     working_directory=project_structure.project_directory)

        self.program_arguments['global']['skipped_stages'] = ['S']

        state = None
        for target_stage in ['B', 'D', 'B']:
            state = invoke_stage(file_system, None, self.program_arguments, None, project_structure, None, None,
                                 target_stage, stages, state)

        self.assertEqual(invoked, ['A', 'B', 'C', 'D'])

    def test_invoke_stage_with_cycles(self):
        #
        #        A
        #        |
        #   B -> C
        #    ^   |
        #     \_ |
        #        D
        #
        stages = {
            'A': self.create_stage('A', ['c'], ['a']),
            'B': self.create_stage('B', ['c'], ['b']),
            'C': self.create_stage('C', ['d'], ['c']),
            'D': self.create_stage('D', ['b'], ['d']),
        }

        working_directory = 'project'

        file_system = FileSystemMock({working_directory}, working_directory=working_directory)

        self.assertRaises(CyclicStagesException, invoke_stage, file_system, None, self.program_arguments, None, None, None, None, 'A', stages)

    def test_invoke_stage_with_unsatisfiable_nonexistent_stage(self):
        stages = {
            'A': self.create_stage('A', ['b', 'c'], ['a']),
            'B': self.create_stage('B',      ['d'], ['b']),
            'C': self.create_stage('C',      ['d'], ['c']),
            'D': self.create_stage('D',         [],    []),
        }

        working_directory = 'project'

        file_system = FileSystemMock({working_directory}, working_directory=working_directory)

        self.assertRaises(UnsatisfiableStageException, invoke_stage, file_system, None, self.program_arguments, None, None, None, None, 'A', stages)
