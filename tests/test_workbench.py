from pathlib import Path
import unittest

from serve_querypatch import Workbench


class WorkbenchTests(unittest.TestCase):
    def test_example_replays_verified_recorded_answer(self):
        workbench = Workbench()
        status, response = workbench.repair(workbench.configuration()['example'])
        self.assertEqual(status, 200)
        self.assertEqual(response['source'], 'recorded')
        self.assertEqual(response['verification'], 'fixtures_passed')
        self.assertIn('UNION ALL', response['answer']['corrected_sql'])

    def test_example_mode_rejects_edits_instead_of_fabricating_a_repair(self):
        workbench = Workbench()
        status, response = workbench.repair({**workbench.example, 'sql': 'SELECT 1'})
        self.assertEqual(status, 409)
        self.assertNotIn('answer', response)

    def test_model_response_is_returned_as_unverified_with_error_in_prompt(self):
        workbench = Workbench(adapter=Path('adapter'))

        def complete(messages):
            self.assertIn('SQLite error: no such column', messages[1]['content'])
            return {
                'status': 'needs_clarification',
                'corrected_sql': None,
                'explanation': 'Which column identifies a dispatch?',
                'error_type': 'ambiguous',
            }

        workbench.complete = complete
        status, response = workbench.repair({**workbench.example, 'error': 'no such column'})
        self.assertEqual(status, 200)
        self.assertEqual(response['source'], 'model')
        self.assertEqual(response['verification'], 'unverified')
        self.assertEqual(response['answer']['status'], 'needs_clarification')

    def test_invalid_input_and_invalid_model_output_have_no_answer(self):
        workbench = Workbench(adapter=Path('adapter'))
        workbench.complete = lambda messages: 'invalid JSON'
        self.assertEqual(workbench.repair({**workbench.example, 'schema': ' '})[0], 400)
        status, response = workbench.repair(workbench.example)
        self.assertEqual(status, 502)
        self.assertNotIn('answer', response)


if __name__ == '__main__':
    unittest.main()
