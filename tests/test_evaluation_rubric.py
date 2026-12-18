import unittest

from score_grounded import dev_cases, evaluate, judge, rubric_summary
from score_heldout import CASES


class EvaluationRubricTests(unittest.TestCase):
    def test_primary_score_and_legacy_report_are_preserved(self):
        case = CASES[0]
        answer = {**case['reference'], 'corrected_sql': case['candidate_sql']}
        legacy = judge(case, answer)
        detailed = judge(case, answer, rubric=True)
        detail = detailed.pop('rubric')
        self.assertEqual(legacy, detailed)
        self.assertEqual(detail['outcome'], 'result_mismatch')
        self.assertEqual(detail['fixtures'][0]['status'], 'row_mismatch')

    def test_distinguishes_blocked_query_and_unvisited_fixture(self):
        case = CASES[0]
        answer = {**case['reference'], 'corrected_sql': 'DELETE FROM readings'}
        detail = judge(case, answer, rubric=True)['rubric']
        self.assertEqual(detail['outcome'], 'read_only_rejection')
        self.assertEqual(detail['fixtures'][1]['status'], 'not_run')

    def test_distinguishes_missing_prediction_and_explicit_invalid_output(self):
        results = evaluate(CASES[:2], {CASES[1]['id']: None}, rubric=True)
        self.assertEqual(rubric_summary(results)['outcomes'],
                         {'invalid_response': 1, 'missing_prediction': 1})

    def test_clarification_and_repair_have_distinct_pass_outcomes(self):
        clarification = next(case for case in dev_cases()
                             if case['reference']['status'] == 'needs_clarification')
        repair = CASES[0]
        outcomes = [judge(case, case['reference'], rubric=True)['rubric']['outcome']
                    for case in (clarification, repair)]
        self.assertEqual(outcomes, ['clarification', 'verified_repair'])


if __name__ == '__main__':
    unittest.main()
