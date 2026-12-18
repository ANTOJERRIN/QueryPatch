"""Export development prompts and score saved model predictions. No API calls.

python score_grounded.py export
python score_grounded.py score predictions.jsonl --model exact-model-and-revision
python score_grounded.py self-check
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3

from build_grounded_data import equivalent
from querypatch import SYSTEM, execute_readonly, validate_output

ROOT = Path(__file__).resolve().parent


def dev_cases():
    cases = map(json.loads,(ROOT/'data/grounded/fixtures.jsonl').read_text(encoding='utf-8').splitlines())
    return [case for case in cases if case['split'] == 'dev']


def load_predictions(path, cases):
    known = {c['id'] for c in cases}; predictions = {}
    with Path(path).open(encoding='utf-8-sig') as stream:
        for line in stream:
            if not line.strip():
                continue
            row = json.loads(line)
            key = row['id']
            if key not in known:
                raise ValueError('Unknown prediction id: '+str(key))
            if key in predictions:
                raise ValueError('Duplicate prediction id: '+str(key))
            predictions[key] = row['output']
    return predictions


def judge(case, output, *, rubric=False, prediction_present=True):
    result = {
        'id': case['id'], 'template': case['template'], 'json_valid': False,
        'correct': False, 'executes': False, 'error_type_matches': False,
    }
    reference = case['reference']
    is_repair = reference['status'] == 'fixed'
    details = {
        'outcome': 'invalid_response' if prediction_present else 'missing_prediction',
        'expected_status': reference['status'],
        'response_status': None,
        'fixtures': [{'index': index, 'status': 'not_run'}
                     for index in range(1, len(case['fixtures']) + 1)] if is_repair else [],
    } if rubric else None
    if rubric:
        result['rubric'] = details

    try:
        answer = validate_output(output)
    except (ValueError, TypeError) as error:
        result['error'] = str(error)
        return result

    result['json_valid'] = True
    result['error_type_matches'] = answer['error_type'] == reference['error_type']
    status_matches = answer['status'] == reference['status']
    if rubric:
        details['response_status'] = answer['status']
        details['outcome'] = 'status_mismatch'

    if not status_matches:
        return result
    if not is_repair:
        result['correct'] = True
        if rubric:
            details['outcome'] = 'clarification'
        return result

    matches = []
    for index, fixture in enumerate(case['fixtures']):
        try:
            columns, rows = execute_readonly(case['schema'], fixture['sql'], answer['corrected_sql'])
            columns_match = columns == fixture['expected_columns']
            rows_match = columns_match and equivalent(rows, fixture['expected_rows'])
        except (ValueError, TypeError, sqlite3.Error) as error:
            result['error'] = str(error)
            if rubric:
                sqlite_code = getattr(error, 'sqlite_errorcode', None)
                status = {
                    sqlite3.SQLITE_AUTH: 'read_only_rejection',
                    sqlite3.SQLITE_INTERRUPT: 'execution_limit',
                }.get(sqlite_code, 'execution_error')
                if status == 'execution_error' and str(error) in {'interrupted', 'Result limit exceeded'}:
                    status = 'execution_limit'
                if status == 'execution_error' and str(error) == 'not authorized':
                    status = 'read_only_rejection'
                details['fixtures'][index]['status'] = status
                details['outcome'] = status
            return result

        matches.append(rows_match)
        if rubric:
            if not columns_match:
                status = 'column_mismatch'
            else:
                status = 'match' if rows_match else 'row_mismatch'
            details['fixtures'][index]['status'] = status

    result['executes'] = True
    result['correct'] = all(matches)
    if rubric:
        details['outcome'] = 'verified_repair' if result['correct'] else 'result_mismatch'
    return result


def evaluate(cases, predictions, *, rubric=False):
    return [judge(case, predictions.get(case['id']), rubric=rubric,
                  prediction_present=case['id'] in predictions)
            for case in cases]


def rubric_summary(results):
    return {
        'version': 1,
        'outcomes': dict(sorted(Counter(row['rubric']['outcome'] for row in results).items())),
        'explanations': 'manual_review',
    }


def score(cases, predictions, model, *, rubric=False):
    results = evaluate(cases, predictions, rubric=rubric)
    categories = {}
    for name in sorted({c['template'] for c in cases}):
        subset = [r for r in results if r['template']==name]
        categories[name] = {'correct':sum(r['correct'] for r in subset),'total':len(subset)}
    report = {'suite':'template_based_development_only','model':model,'total':len(cases),
            'missing':len(cases)-len(predictions),'json_valid':sum(r['json_valid'] for r in results),
            'correct':sum(r['correct'] for r in results),'per_template':categories,'results':results,
            'limitations':'Shared train/dev semantic templates and schema structure. Not an independent final benchmark. Explanations are not graded.'}

    if rubric:
        report['rubric'] = rubric_summary(results)
    return report


def export(cases):
    output=[]
    for case in cases:
        output.append({'id':case['id'],'messages':[{'role':'system','content':SYSTEM},{'role':'user','content':case['prompt']}]})
    path=ROOT/'data/grounded/dev_prompts.jsonl'
    path.write_text(''.join(json.dumps(r)+'\n' for r in output),encoding='utf-8')
    return path


def self_check(cases):
    references = {c['id']:c['reference'] for c in cases}
    assert score(cases,references,'reference_control')['correct']==len(cases)
    mutation_count=0
    for case in cases:
        if case['template'] in {'already_correct','clarification'}: continue
        answer={**case['reference'],'corrected_sql':case['candidate_sql']}
        assert not judge(case,answer)['correct'],case['id']
        mutation_count+=1
    assert score(cases,{},'missing_control')['correct']==0
    fixed=next(c for c in cases if c['template']=='null_filter')
    invalid=['not json', {'status':'fixed'}, {**fixed['reference'],'corrected_sql':'SELECT 1; SELECT 2;'},
             {**fixed['reference'],'corrected_sql':'SELECT 1 WHERE 0;'},
             {**fixed['reference'],'corrected_sql':'DELETE FROM '+fixed['schema'].split('CREATE TABLE ')[1].split('(')[0]}]
    for answer in invalid: assert not judge(fixed,answer)['correct']
    print(f'PASS: {len(cases)} reference outputs; {mutation_count} faulty candidate controls; missing-output and malformed/write/multi-statement controls. No model evaluated.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['export','score','self-check'])
    parser.add_argument('predictions',nargs='?')
    parser.add_argument('--model')
    parser.add_argument('--rubric', action='store_true', help='Include versioned evaluation details')
    parser.add_argument('--output',default=str(ROOT/'reports/dev_score.json'))
    args=parser.parse_args(); cases=dev_cases()
    if args.command=='export': print(export(cases))
    elif args.command=='self-check': self_check(cases)
    else:
        if not args.predictions or not args.model: parser.error('score requires predictions.jsonl and --model')
        report=score(cases,load_predictions(args.predictions,cases),args.model,rubric=args.rubric)
        Path(args.output).write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps({k:v for k,v in report.items() if k!='results'},indent=2))


if __name__=='__main__': main()
