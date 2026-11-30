"""Reproducible synthetic training pairs with independent Python result oracles.

These 12 hand-authored templates are development data, not an unseen benchmark.
"""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import random

from querypatch import execute_readonly, SYSTEM

SEED = 20261130
TEMPLATES = ['null_filter', 'null_anti_join', 'left_count', 'left_filter',
             'fanout', 'entity_grouping', 'duplicates', 'real_division',
             'date_boundary', 'all_ties', 'already_correct', 'clarification']


def equivalent(actual, expected):
    if len(actual) != len(expected): return False
    for a, b in zip(actual, expected):
        if len(a) != len(b): return False
        for x, y in zip(a, b):
            if isinstance(x, (float, int)) and isinstance(y, (float, int)):
                if not math.isclose(x, y, rel_tol=1e-10, abs_tol=1e-10): return False
            elif x != y: return False
    return True


def fixtures(offset):
    # id, display name, optional score, capacity. Two entities intentionally share a name.
    entities = [(1, 'Asha', None, 3), (2, 'Ben', 4+offset, 0),
                (3, 'Asha', 4+offset, 8), (4, 'Dee', -1, 2), (5, 'Eli', 0, 4)]
    # id, entity id (nullable), amount, active, ISO datetime.
    records = [(10,1,5,1,'2023-01-01 00:00:00'), (11,1,7,0,'2023-01-31 23:59:59'),
               (12,2,3,1,'2023-02-01 00:00:00'), (13,3,8,1,'2022-12-31 23:59:59'),
               (14,3,2,1,'2023-01-31 00:00:01'), (15,None,9,1,'2023-01-15 12:00:00')]
    labels = [(20,1,'a'),(21,1,'b'),(22,3,'a'),(23,4,'c')]
    alternate = ([(1,'Fay',0,5),(2,'Gus',None,0),(3,'Hal',-2,3)],
                 [(1,2,4,0,'2023-01-31 22:00:00'),(2,None,1,1,'2023-01-01 00:00:00')],
                 [(1,2,'a'),(2,2,'b')])
    return [(entities, records, labels), alternate, ([],[],[])]


def make_case(kind, names, limit):
    e,r,l = names
    base = f'SELECT name FROM {e}'
    if kind == 'null_filter':
        return ('Return names whose score is missing, ordered by entity id.',
                base+' WHERE score = NULL ORDER BY id;', base+' WHERE score IS NULL ORDER BY id;',
                'null_handling', 'Use IS NULL to test missing scores.')
    if kind == 'null_anti_join':
        return ('Return names of entities with no record, ordered by entity id. Record entity_id may be NULL.',
                base+f' WHERE id NOT IN (SELECT entity_id FROM {r}) ORDER BY id;',
                f'SELECT e.name FROM {e} e WHERE NOT EXISTS (SELECT 1 FROM {r} r WHERE r.entity_id=e.id) ORDER BY e.id;',
                'null_handling', 'Use NOT EXISTS so nullable record keys cannot suppress unrelated entities.')
    if kind == 'left_count':
        return ('Return each entity id and record count, including zero counts, ordered by entity id.',
                f'SELECT e.id, COUNT(*) FROM {e} e LEFT JOIN {r} r ON r.entity_id=e.id GROUP BY e.id ORDER BY e.id;',
                f'SELECT e.id, COUNT(r.id) FROM {e} e LEFT JOIN {r} r ON r.entity_id=e.id GROUP BY e.id ORDER BY e.id;',
                'aggregation', 'Count the non-null record primary key so unmatched entities have count zero.')
    if kind == 'left_filter':
        return ('Return each entity id and count of active records, including entities with zero active records, ordered by id.',
                f'SELECT e.id, COUNT(r.id) FROM {e} e LEFT JOIN {r} r ON r.entity_id=e.id WHERE r.active=1 GROUP BY e.id ORDER BY e.id;',
                f'SELECT e.id, COUNT(r.id) FROM {e} e LEFT JOIN {r} r ON r.entity_id=e.id AND r.active=1 GROUP BY e.id ORDER BY e.id;',
                'join', 'Put the active-record condition in ON to preserve entities with no active record.')
    if kind == 'fanout':
        return ('Return each entity id and total record amount, including zero for no records. Labels must not multiply amounts. Order by entity id.',
                f'SELECT e.id, COALESCE(SUM(r.amount),0) FROM {e} e LEFT JOIN {r} r ON r.entity_id=e.id LEFT JOIN {l} l ON l.entity_id=e.id GROUP BY e.id ORDER BY e.id;',
                f'SELECT e.id, COALESCE(SUM(r.amount),0) FROM {e} e LEFT JOIN {r} r ON r.entity_id=e.id GROUP BY e.id ORDER BY e.id;',
                'join', 'Remove the unused labels join, which duplicates record rows before summation.')
    if kind == 'entity_grouping':
        return ('Return each entity id and total record amount, including zero for no records, ordered by id. Different entities can share a name.',
                f'SELECT e.id, COALESCE(SUM(r.amount),0) FROM {e} e LEFT JOIN {r} r ON r.entity_id=e.id GROUP BY e.name ORDER BY e.id;',
                f'SELECT e.id, COALESCE(SUM(r.amount),0) FROM {e} e LEFT JOIN {r} r ON r.entity_id=e.id GROUP BY e.id ORDER BY e.id;',
                'aggregation', 'Group by the unique entity id to keep same-named entities separate.')
    if kind == 'duplicates':
        return ('Return each entity id having at least one active record exactly once, ordered by entity id.',
                f'SELECT e.id FROM {e} e JOIN {r} r ON r.entity_id=e.id WHERE r.active=1 ORDER BY e.id;',
                f'SELECT e.id FROM {e} e WHERE EXISTS (SELECT 1 FROM {r} r WHERE r.entity_id=e.id AND r.active=1) ORDER BY e.id;',
                'duplicates', 'Use EXISTS to return one row per entity regardless of the number of active records.')
    if kind == 'real_division':
        return ('Return entity id and score as a percentage of capacity, ordered by id. For zero capacity return NULL; preserve missing scores as NULL.',
                f'SELECT id, score / capacity * 100 FROM {e} ORDER BY id;',
                f'SELECT id, score * 100.0 / NULLIF(capacity,0) FROM {e} ORDER BY id;',
                'numeric_logic', 'Multiply by 100.0 before division to avoid integer truncation; use NULLIF for zero capacity.')
    if kind == 'date_boundary':
        return ('Return record ids occurring in January 2023, ordered by record id. Dates use YYYY-MM-DD HH:MM:SS.',
                f"SELECT id FROM {r} WHERE occurred BETWEEN '2023-01-01' AND '2023-01-31' ORDER BY id;",
                f"SELECT id FROM {r} WHERE occurred >= '2023-01-01' AND occurred < '2023-02-01' ORDER BY id;",
                'date_range', 'Use a half-open range ending February 1 to include all timestamps on January 31.')
    if kind == 'all_ties':
        return ('Return ids of ALL entities with the highest non-null score, ordered by id. Return no rows if no non-null score exists.',
                f'SELECT id FROM {e} WHERE score IS NOT NULL ORDER BY score DESC, id LIMIT 1;',
                f'SELECT id FROM {e} WHERE score=(SELECT MAX(score) FROM {e}) ORDER BY id;',
                'ordering', 'Compare with MAX(score) to retain every tied maximum; NULL-only inputs produce no match.')
    if kind == 'already_correct':
        query = base+f' WHERE score > {limit} ORDER BY id;'
        return (f'Return names of entities with score strictly greater than {limit}, ordered by entity id.',
                query, query, 'none', 'No change is required.')
    return ('Return names of entities with a high score, ordered by id. The threshold for high has not been defined.',
            base+f' WHERE score > {limit} ORDER BY id;', None, 'ambiguity',
            'What numeric threshold should define a high score?')


def oracle(kind, fixture, limit):
    entities, records, labels = fixture
    if kind == 'null_filter': return [(e[1],) for e in entities if e[2] is None]
    if kind == 'null_anti_join': return [(e[1],) for e in entities if not any(r[1]==e[0] for r in records)]
    if kind in {'left_count', 'left_filter'}:
        return [(e[0], sum(r[1]==e[0] and (kind=='left_count' or r[3]==1) for r in records)) for e in entities]
    if kind in {'fanout', 'entity_grouping'}:
        return [(e[0], sum(r[2] for r in records if r[1]==e[0])) for e in entities]
    if kind == 'duplicates': return [(e[0],) for e in entities if any(r[1]==e[0] and r[3]==1 for r in records)]
    if kind == 'real_division': return [(e[0], None if e[2] is None or not e[3] else e[2]*100.0/e[3]) for e in entities]
    if kind == 'date_boundary': return [(r[0],) for r in records if '2023-01-01' <= r[4] < '2023-02-01']
    if kind == 'all_ties':
        scores = [e[2] for e in entities if e[2] is not None]
        return [(e[0],) for e in entities if scores and e[2]==max(scores)]
    if kind == 'already_correct': return [(e[1],) for e in entities if e[2] is not None and e[2]>limit]
    raise ValueError(kind)


def insert_sql(table, rows):
    def literal(value):
        if value is None: return 'NULL'
        if isinstance(value, str): return "'"+value.replace("'", "''")+"'"
        return str(value)
    if not rows: return ''
    return f'INSERT INTO {table} VALUES '+','.join('('+','.join(map(literal,row))+')' for row in rows)+';'


def main():
    out = Path('data/grounded'); out.mkdir(parents=True, exist_ok=True)
    groups = list(range(144)); random.Random(SEED).shuffle(groups)
    train_groups = set(groups[:120]); rows = {'train': [], 'dev': []}; metadata=[]
    checks=0; rejected_controls=0
    domains = ['orchard','harbor','museum','workshop','garden','studio','library','factory',
               'clinic','campus','courier','theater','market','shelter','bakery','station',
               'solar','forest','reservoir','gallery','volunteer','festival','research','sports']
    for group in range(144):
        prefix = domains[group % len(domains)]+'_'+str(group//len(domains)+1)
        names = (prefix+'_entities', prefix+'_records', prefix+'_labels')
        e,r,l = names
        schema = (f'CREATE TABLE {e}(id INTEGER PRIMARY KEY,name TEXT,score INTEGER,capacity INTEGER);\n'
                  f'CREATE TABLE {r}(id INTEGER PRIMARY KEY,entity_id INTEGER,amount INTEGER,active INTEGER,occurred TEXT);\n'
                  f'CREATE TABLE {l}(id INTEGER PRIMARY KEY,entity_id INTEGER,label TEXT);')
        split = 'train' if group in train_groups else 'dev'
        for kind in TEMPLATES:
            limit = group % 9 - 2
            intent, candidate, correct, category, explanation = make_case(kind, names, limit)
            case_id = prefix+'__'+kind
            counterexamples=0; saved_fixtures=[]
            for fixture in fixtures(group % 13):
                fixture_sql = ''.join(insert_sql(n, rs) for n,rs in zip(names, fixture))
                if correct is not None:
                    expected = oracle(kind, fixture, limit)
                    actual = execute_readonly(schema, fixture_sql, correct)[1]
                    assert equivalent(actual, expected), (case_id, actual, expected)
                    checks += 1
                    try: broken_rows = execute_readonly(schema, fixture_sql, candidate)[1]
                    except Exception: counterexamples += 1
                    else: counterexamples += not equivalent(broken_rows, expected)
                    columns = 2 if kind in {'left_count', 'left_filter', 'fanout', 'entity_grouping', 'real_division'} else 1
                    saved_fixtures.append({'sql': fixture_sql, 'expected_rows': expected, 'expected_columns': columns})
            if correct is not None and kind != 'already_correct':
                assert counterexamples, ('mutation not detected', case_id)
                rejected_controls+=1
            if kind == 'already_correct': assert counterexamples == 0
            answer={'status':'needs_clarification' if correct is None else 'fixed',
                    'corrected_sql':correct, 'explanation':explanation, 'error_type':category}
            prompt=f'Dialect: SQLite 3\nSchema:\n{schema}\nTask: {intent}\nCandidate SQL:\n{candidate}'
            rows[split].append({'prompt':prompt,'completion':json.dumps(answer,ensure_ascii=False)})
            metadata.append({'id':case_id,'split':split,'schema_group':prefix,'template':kind,'prompt':prompt,
                             'schema':schema,'candidate_sql':candidate,'reference':answer,
                             'fixtures':saved_fixtures,'counterexample_count':counterexamples})
    for split, pairs in rows.items():
        random.Random(SEED).shuffle(pairs)
        path=out/f'{split}.jsonl'
        path.write_text(''.join(json.dumps(p,ensure_ascii=False)+'\n' for p in pairs),encoding='utf-8')
    (out/'fixtures.jsonl').write_text(''.join(json.dumps(m)+'\n' for m in metadata),encoding='utf-8')
    manifest={'seed':SEED,'system_prompt':SYSTEM,'train_rows':len(rows['train']),'dev_rows':len(rows['dev']),
              'train_schema_groups':120,'dev_schema_groups':24,'templates':TEMPLATES,
              'reference_fixture_checks':checks,'broken_candidates_detected':rejected_controls,
              'limitations':['Hand-authored template coverage only; not validation of the 6000 exported examples.',
                            'Train/dev schema names are disjoint; table structure and semantic templates are shared.',
                            'Development data only. No independent final-test score or trained-model result exists.',
                            'The contract uses status=fixed with error_type=none for already-correct SQL.'],
              'sha256':{name:hashlib.sha256((out/name).read_bytes()).hexdigest() for name in ['train.jsonl','dev.jsonl','fixtures.jsonl']}}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(json.dumps(manifest,indent=2))


if __name__=='__main__': main()
