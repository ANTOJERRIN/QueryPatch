"""QueryPatch's offline SQLite smoke evaluator. Standard library only.

This is a development smoke suite, NOT an unseen benchmark or model score.
Run: python querypatch.py self-check
     python querypatch.py export
     python querypatch.py score predictions.jsonl
Predictions: one JSON object per line, {"id": "null_filter", "output": {...}}.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3

SYSTEM = ('You are QueryPatch, a SQLite 3 read-only query repair assistant. '
          'Use only the supplied schema and intent. Return exactly one JSON object '
          'with status (fixed or needs_clarification), corrected_sql (string or null), '
          'explanation (concise English), and error_type (string). Ask for clarification '
          'when a necessary fact is missing. Preserve already correct queries. '
          'Do not claim execution or fabricate tables, columns, or results.')

PEOPLE_SCHEMA = 'CREATE TABLE people(id INTEGER PRIMARY KEY, name TEXT, score INTEGER);'
PEOPLE_FIXTURES = [
    "INSERT INTO people VALUES(1,'Asha',NULL),(2,'Ben',0),(3,'Chen',50),(4,'Dee',50);",
    "INSERT INTO people VALUES(1,'Eli',10),(2,'Fay',NULL),(3,'Gus',NULL),(4,'Hal',-1);",
    '',
]
JOIN_SCHEMA = ('CREATE TABLE clubs(id INTEGER PRIMARY KEY, name TEXT); '
               'CREATE TABLE members(id INTEGER PRIMARY KEY, club_id INTEGER, active INTEGER);')
JOIN_FIXTURES = [
    'INSERT INTO clubs VALUES(1,\'Art\'),(2,\'Music\'),(3,\'Code\'); '
    'INSERT INTO members VALUES(10,1,1),(11,1,0),(12,2,1),(13,2,1);',
    'INSERT INTO clubs VALUES(9,\'Books\'),(10,\'Games\'); '
    'INSERT INTO members VALUES(8,10,1),(9,10,0),(10,10,1);',
    'INSERT INTO clubs VALUES(1,\'Empty\');',
]
CASES = [
    dict(id='null_filter', schema=PEOPLE_SCHEMA, fixtures=PEOPLE_FIXTURES,
         intent='Return the names of people whose score is unknown, ordered by id.',
         broken='SELECT name FROM people WHERE score = NULL ORDER BY id;',
         expected='SELECT name FROM people WHERE score IS NULL ORDER BY id;', ordered=True),
    dict(id='wrong_column', schema=PEOPLE_SCHEMA, fixtures=PEOPLE_FIXTURES,
         intent='Return every person name ordered by id.',
         broken='SELECT full_name FROM people ORDER BY id;',
         expected='SELECT name FROM people ORDER BY id;', ordered=True),
    dict(id='distinct_scores', schema=PEOPLE_SCHEMA, fixtures=PEOPLE_FIXTURES,
         intent='Return distinct non-null scores in ascending order.',
         broken='SELECT score FROM people WHERE score IS NOT NULL ORDER BY score;',
         expected='SELECT DISTINCT score FROM people WHERE score IS NOT NULL ORDER BY score;', ordered=True),
    dict(id='already_correct', schema=PEOPLE_SCHEMA, fixtures=PEOPLE_FIXTURES,
         intent='Return names with positive scores, ordered by id.',
         broken='SELECT name FROM people WHERE score > 0 ORDER BY id;',
         expected='SELECT name FROM people WHERE score > 0 ORDER BY id;', ordered=True),
    dict(id='left_join_count', schema=JOIN_SCHEMA, fixtures=JOIN_FIXTURES,
         intent='Return each club id and its total member count, including empty clubs, ordered by club id.',
         broken='SELECT c.id, COUNT(*) FROM clubs c LEFT JOIN members m ON m.club_id=c.id GROUP BY c.id ORDER BY c.id;',
         expected='SELECT c.id, COUNT(m.id) FROM clubs c LEFT JOIN members m ON m.club_id=c.id GROUP BY c.id ORDER BY c.id;', ordered=True),
    dict(id='left_join_filter', schema=JOIN_SCHEMA, fixtures=JOIN_FIXTURES,
         intent='Return every club id with its active-member count, including clubs with zero active members, ordered by club id.',
         broken='SELECT c.id, COUNT(m.id) FROM clubs c LEFT JOIN members m ON m.club_id=c.id WHERE m.active=1 GROUP BY c.id ORDER BY c.id;',
         expected='SELECT c.id, COUNT(m.id) FROM clubs c LEFT JOIN members m ON m.club_id=c.id AND m.active=1 GROUP BY c.id ORDER BY c.id;', ordered=True),
    dict(id='join_key', schema=JOIN_SCHEMA, fixtures=JOIN_FIXTURES,
         intent='Return member id and associated club name for members whose club exists, ordered by member id.',
         broken='SELECT m.id, c.name FROM members m JOIN clubs c ON c.id=m.id ORDER BY m.id;',
         expected='SELECT m.id, c.name FROM members m JOIN clubs c ON c.id=m.club_id ORDER BY m.id;', ordered=True),
    dict(id='clarification', schema=PEOPLE_SCHEMA, fixtures=PEOPLE_FIXTURES,
         intent='Return people with a high score. No threshold has been defined.',
         broken='SELECT name FROM people WHERE score > 50;', expected=None, ordered=False),
]


def prompt(case):
    message = (f'Dialect: SQLite 3\nSchema: {case["schema"]}\n'
               f'Task: {case["intent"]}\nCandidate SQL: {case["broken"]}')
    if case.get('error'):
        message += f'\nSQLite error: {case["error"]}'
    return message


def authorize_readonly(action, arg1, arg2, database, trigger):
    allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ,
               sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}
    if action == sqlite3.SQLITE_FUNCTION and str(arg2).lower() in {
        'load_extension', 'readfile', 'writefile',
    }:
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY


def execute_readonly(schema, fixture, sql):
    if not isinstance(sql, str) or len(sql) > 20000:
        raise ValueError('SQL must be a string of at most 20000 characters')
    with sqlite3.connect(':memory:') as db:
        # Schema and fixtures are authored constants in this file, not model outputs.
        db.executescript(schema + fixture)
        db.execute('PRAGMA query_only=ON')
        db.set_authorizer(authorize_readonly)
        budget = [0]

        def progress():
            budget[0] += 1
            return budget[0] > 1000

        db.set_progress_handler(progress, 1000)
        cursor = db.execute(sql)  # One statement; executescript is never used for predictions.
        if cursor.description is None:
            raise ValueError('Prediction must return a result set')
        rows = cursor.fetchmany(10001)
        if len(rows) > 10000:
            raise ValueError('Result limit exceeded')
        return len(cursor.description), rows


def validate_output(output):
    if isinstance(output, str):
        output = json.loads(output)
    required = {'status', 'corrected_sql', 'explanation', 'error_type'}
    if not isinstance(output, dict) or set(output) != required:
        raise ValueError('Expected exactly the four output fields')
    if output['status'] not in {'fixed', 'needs_clarification'}:
        raise ValueError('Invalid status')
    for name in ('explanation', 'error_type'):
        if not isinstance(output[name], str) or not output[name].strip():
            raise ValueError(f'Missing {name}')
    sql = output['corrected_sql']
    if output['status'] == 'fixed' and (not isinstance(sql, str) or not sql.strip()):
        raise ValueError('A fixed response needs SQL')
    if output['status'] == 'needs_clarification' and sql is not None:
        raise ValueError('Clarification must use null corrected_sql')
    return output


def judge(case, output):
    result = dict(id=case['id'], json_valid=False, executes=False, correct=False)
    try:
        output = validate_output(output)
        result['json_valid'] = True
        if case['expected'] is None:
            result['correct'] = output['status'] == 'needs_clarification'
            return result
        if output['status'] != 'fixed':
            return result
        matches = []
        for fixture in case['fixtures']:
            expected_columns, expected = execute_readonly(case['schema'], fixture, case['expected'])
            actual_columns, actual = execute_readonly(case['schema'], fixture, output['corrected_sql'])
            same_rows = actual == expected if case['ordered'] else Counter(actual) == Counter(expected)
            matches.append(actual_columns == expected_columns and same_rows)
        result.update(executes=True, correct=all(matches))
    except (ValueError, sqlite3.Error) as error:
        result['error'] = str(error)
    return result


def self_check():
    for case in CASES:
        output = dict(status='fixed' if case['expected'] else 'needs_clarification',
                      corrected_sql=case['expected'], explanation='Smoke test reference.', error_type='reference')
        assert judge(case, output)['correct'], case['id']
        if case['expected'] and case['broken'] != case['expected']:
            output['corrected_sql'] = case['broken']
            assert not judge(case, output)['correct'], 'Bad query was accepted: ' + case['id']
    for sql in ['DELETE FROM people', 'PRAGMA table_info(people)',
                "ATTACH DATABASE ':memory:' AS extra", "SELECT load_extension('unknown')",
                'SELECT 1; SELECT 2;',
                'WITH RECURSIVE t(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM t) SELECT sum(x) FROM t;']:
        try:
            execute_readonly(PEOPLE_SCHEMA, PEOPLE_FIXTURES[0], sql)
        except (sqlite3.Error, ValueError):
            pass
        else:
            raise AssertionError('Unsafe or unbounded query was accepted')
    assert not judge(CASES[0], 'not json')['json_valid']
    assert not judge(CASES[0], {'status': 'fixed'})['json_valid']
    print('PASS: 8 reference cases, 6 broken-query controls, 6 prohibited/unbounded-query controls, and 2 output-format controls. No model evaluated.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['self-check', 'export', 'score'])
    parser.add_argument('predictions', nargs='?')
    args = parser.parse_args()
    if args.command == 'self-check':
        self_check()
    elif args.command == 'export':
        target = Path('smoke_prompts.jsonl')
        target.write_text(''.join(json.dumps(dict(id=c['id'], messages=[
            dict(role='system', content=SYSTEM), dict(role='user', content=prompt(c))])) + '\n'
            for c in CASES), encoding='utf-8')
        print(target.resolve())
    else:
        if not args.predictions:
            parser.error('score requires predictions.jsonl')
        predictions = {}
        for line in Path(args.predictions).read_text(encoding='utf-8-sig').splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            if item['id'] in predictions:
                raise ValueError('Duplicate prediction id: ' + item['id'])
            predictions[item['id']] = item['output']
        unknown = set(predictions) - {c['id'] for c in CASES}
        if unknown:
            raise ValueError('Unknown prediction ids: ' + ', '.join(sorted(unknown)))
        results = [judge(c, predictions.get(c['id'])) for c in CASES]
        repair = [r for r, c in zip(results, CASES) if c['expected'] is not None]
        print(json.dumps(dict(suite='development_smoke_only', total=len(results),
              missing_predictions=len(CASES)-len(predictions),
              json_valid=sum(r['json_valid'] for r in results),
              executable_repairs=sum(r['executes'] for r in repair),
              correct_repairs=sum(r['correct'] for r in repair), repair_cases=len(repair),
              overall_correct=sum(r['correct'] for r in results), results=results), indent=2))


if __name__ == '__main__':
    main()
