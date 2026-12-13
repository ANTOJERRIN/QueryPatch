"""Export development prompts and score saved model predictions. No API calls.

python score_grounded.py export
python score_grounded.py score predictions.jsonl --model exact-model-and-revision
python score_grounded.py self-check
"""
import argparse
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


def judge(case, output):
    result = {'id':case['id'], 'template':case['template'], 'json_valid':False,
              'correct':False, 'executes':False, 'error_type_matches':False}
    try:
        answer = validate_output(output); result['json_valid'] = True
        reference = case['reference']
        result['error_type_matches'] = answer['error_type'] == reference['error_type']
        if reference['status'] == 'needs_clarification':
            result['correct'] = answer['status'] == 'needs_clarification'
            return result
        if answer['status'] != 'fixed': return result
        matches = []
        for fixture in case['fixtures']:
            columns, rows = execute_readonly(case['schema'], fixture['sql'], answer['corrected_sql'])
            matches.append(columns == fixture['expected_columns'] and equivalent(rows,fixture['expected_rows']))
        result['executes'] = True
        result['correct'] = all(matches)
    except (ValueError, TypeError, sqlite3.Error) as exc:
        result['error'] = str(exc)
    return result


def score(cases, predictions, model):
    results = [judge(c,predictions.get(c['id'])) for c in cases]
    categories = {}
    for name in sorted({c['template'] for c in cases}):
        subset = [r for r in results if r['template']==name]
        categories[name] = {'correct':sum(r['correct'] for r in subset),'total':len(subset)}
    return {'suite':'template_based_development_only','model':model,'total':len(cases),
            'missing':len(cases)-len(predictions),'json_valid':sum(r['json_valid'] for r in results),
            'correct':sum(r['correct'] for r in results),'per_template':categories,'results':results,
            'limitations':'Shared train/dev semantic templates and schema structure. Not an independent final benchmark. Explanations are not graded.'}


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
    parser.add_argument('--output',default=str(ROOT/'reports/dev_score.json'))
    args=parser.parse_args(); cases=dev_cases()
    if args.command=='export': print(export(cases))
    elif args.command=='self-check': self_check(cases)
    else:
        if not args.predictions or not args.model: parser.error('score requires predictions.jsonl and --model')
        report=score(cases,load_predictions(args.predictions,cases),args.model)
        Path(args.output).write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps({k:v for k,v in report.items() if k!='results'},indent=2))


if __name__=='__main__': main()
