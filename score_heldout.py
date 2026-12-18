"""Score QueryPatch on hand-authored SQLite cases outside the training templates."""

import argparse
import json
from pathlib import Path

from querypatch import SYSTEM, prompt
from score_grounded import evaluate, judge, load_predictions, rubric_summary


def sql_case(name, schema, intent, candidate, reference, fixtures, columns):
    return {
        'id': name,
        'template': name,
        'schema': schema,
        'intent': intent,
        'prompt': prompt({'schema': schema, 'intent': intent, 'broken': candidate}),
        'candidate_sql': candidate,
        'reference': {
            'status': 'fixed',
            'corrected_sql': reference,
            'explanation': 'Reference control.',
            'error_type': name,
        },
        'fixtures': [
            {'sql': sql, 'expected_rows': rows, 'expected_columns': columns}
            for sql, rows in fixtures
        ],
    }


CASES = [
    sql_case(
        'window_partition',
        'CREATE TABLE readings(id INTEGER PRIMARY KEY, sensor TEXT, taken INTEGER, value INTEGER);',
        'Return id and previous reading value within the same sensor, by taken then id. '
        'Include first readings with NULL as the previous value. Order the result by id.',
        'SELECT id, LAG(value) OVER (ORDER BY taken, id) FROM readings ORDER BY id;',
        'SELECT id, LAG(value) OVER (PARTITION BY sensor ORDER BY taken, id) FROM readings ORDER BY id;',
        [
            ("INSERT INTO readings VALUES (2,'a',3,7),(1,'a',3,5),(3,'b',2,9),(4,'b',4,2);",
             [[1, None], [2, 5], [3, None], [4, 9]]),
            ("INSERT INTO readings VALUES (1,'b',7,1),(2,'a',1,3),(3,'a',2,NULL),(4,'a',3,8);",
             [[1, None], [2, None], [3, 3], [4, None]]),
        ],
        2,
    ),
    sql_case(
        'set_multiplicity',
        'CREATE TABLE box_scans(code TEXT); CREATE TABLE shelf_scans(code TEXT);',
        'Return the code for every scan from either table, retaining every duplicate, ordered by code.',
        'SELECT code FROM box_scans UNION SELECT code FROM shelf_scans ORDER BY code;',
        'SELECT code FROM box_scans UNION ALL SELECT code FROM shelf_scans ORDER BY code;',
        [
            ("INSERT INTO box_scans VALUES ('b'),('a'),('a'); INSERT INTO shelf_scans VALUES ('a'),('c');",
             [['a'], ['a'], ['a'], ['b'], ['c']]),
            ("INSERT INTO shelf_scans VALUES (NULL),(NULL),('b');", [[None], [None], ['b']]),
        ],
        1,
    ),
    sql_case(
        'recursive_termination',
        'CREATE TABLE routes(src INTEGER, dst INTEGER);',
        'Return distinct stops reachable from stop 1 by any number of directed hops, including stop 1. '
        'Routes may contain cycles. Order by stop number.',
        'WITH RECURSIVE reach(stop) AS (SELECT 1 UNION ALL SELECT r.dst FROM routes r '
        'JOIN reach ON reach.stop=r.src) SELECT DISTINCT stop FROM reach ORDER BY stop;',
        'WITH RECURSIVE reach(stop) AS (SELECT 1 UNION SELECT r.dst FROM routes r '
        'JOIN reach ON reach.stop=r.src) SELECT stop FROM reach ORDER BY stop;',
        [
            ('INSERT INTO routes VALUES (1,2),(2,1),(2,3),(1,3),(4,5);', [[1], [2], [3]]),
            ('INSERT INTO routes VALUES (3,1),(2,3);', [[1]]),
        ],
        1,
    ),
    sql_case(
        'null_safe_join',
        'CREATE TABLE old_inventory(id INTEGER, sku TEXT); CREATE TABLE new_inventory(id INTEGER, sku TEXT);',
        'Return old and new row IDs for every matching SKU pair. Two NULL SKUs count as a match. '
        'Keep every matching pair. Order by old ID then new ID.',
        'SELECT o.id,n.id FROM old_inventory o JOIN new_inventory n ON o.sku=n.sku ORDER BY o.id,n.id;',
        'SELECT o.id,n.id FROM old_inventory o JOIN new_inventory n ON o.sku IS n.sku ORDER BY o.id,n.id;',
        [
            ("INSERT INTO old_inventory VALUES (1,NULL),(2,'b'),(3,NULL); "
             "INSERT INTO new_inventory VALUES (8,'b'),(6,NULL),(7,NULL);",
             [[1, 6], [1, 7], [2, 8], [3, 6], [3, 7]]),
            ("INSERT INTO old_inventory VALUES (1,''),(2,NULL); "
             "INSERT INTO new_inventory VALUES (5,''),(7,'x');", [[1, 5]]),
        ],
        2,
    ),
    sql_case(
        'boolean_precedence',
        'CREATE TABLE dispatches(id INTEGER, region TEXT, priority TEXT, reviewed INTEGER);',
        'Return IDs of dispatches in the east or west region that have high priority and are reviewed (reviewed = 1). '
        'Order by ID.',
        "SELECT id FROM dispatches WHERE region='east' OR region='west' AND priority='high' AND reviewed=1 ORDER BY id;",
        "SELECT id FROM dispatches WHERE region IN ('east','west') AND priority='high' AND reviewed=1 ORDER BY id;",
        [
            ("INSERT INTO dispatches VALUES (1,'east','low',1),(2,'west','high',1),"
             "(3,'east','high',1),(4,'west','high',0),(5,'south','high',1);", [[2], [3]]),
            ("INSERT INTO dispatches VALUES (1,'east','high',NULL),(2,'west','low',1);", []),
        ],
        1,
    ),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('self-check')
    export = commands.add_parser('export')
    export.add_argument('output', type=Path)
    score = commands.add_parser('score')
    score.add_argument('predictions', type=Path)
    score.add_argument('--model', required=True)
    score.add_argument('--rubric', action='store_true', help='Include versioned evaluation details')
    score.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()

    if args.command == 'self-check':
        for case in CASES:
            reference = case['reference']
            result = judge(case, reference)
            if not result['correct']:
                raise RuntimeError(f"Reference failed: {result}")
            candidate = {**reference, 'corrected_sql': case['candidate_sql']}
            if judge(case, candidate)['correct']:
                raise RuntimeError(f"Faulty candidate passed: {case['id']}")
        fixture_count = sum(len(case['fixtures']) for case in CASES)
        print(f'PASS: {len(CASES)} reference and faulty candidate controls across {fixture_count} fixtures.')
        return

    if args.command == 'export':
        with args.output.open('w', encoding='utf-8') as file:
            for case in CASES:
                messages = [{'role': 'system', 'content': SYSTEM},
                            {'role': 'user', 'content': case['prompt']}]
                file.write(json.dumps({'id': case['id'], 'messages': messages}) + '\n')
        return

    predictions = load_predictions(args.predictions, CASES)
    results = evaluate(CASES, predictions, rubric=args.rubric)
    for result in results:
        # This suite scores SQL behavior and the output contract, not category naming.
        result.pop('error_type_matches')
    report = {
        'suite': 'heldout_sqlite_repairs',
        'model': args.model,
        'total': len(CASES),
        'missing': len(CASES) - len(predictions),
        'correct': sum(result['correct'] for result in results),
        'json_valid': sum(result['json_valid'] for result in results),
        'results': results,
    }
    if args.rubric:
        report['rubric'] = rubric_summary(results)
    args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(f"{args.model}: {report['correct']}/{report['total']} correct ({report['missing']} missing)")


if __name__ == '__main__':
    main()
