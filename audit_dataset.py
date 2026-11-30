"""Audit exported Adaption pairs. Compilation is NOT semantic validation."""
import collections
import hashlib
import json
from pathlib import Path
import re
import sqlite3

FIELDS = {'status', 'corrected_sql', 'explanation', 'error_type'}


def compile_sql(schema, sql):
    if not isinstance(sql, str) or not re.match(r'\s*(SELECT|WITH)\b', sql, re.I):
        return 'not a read-only SELECT/WITH'
    with sqlite3.connect(':memory:') as db:
        # Only CREATE TABLE statements may be used as model-supplied schemas.
        def ddl_auth(action, a, b, database, trigger):
            allowed = {sqlite3.SQLITE_CREATE_TABLE, sqlite3.SQLITE_CREATE_INDEX,
                       sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE,
                       sqlite3.SQLITE_READ, sqlite3.SQLITE_SELECT}
            if action in {sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE} and a != 'sqlite_master':
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY
        db.set_authorizer(ddl_auth)
        try:
            db.executescript(schema)
        except sqlite3.Error as exc:
            return 'schema: ' + str(exc)
        allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}
        db.set_authorizer(lambda action, a, b, d, t: sqlite3.SQLITE_OK
                         if action in allowed and str(b).lower() not in {'load_extension', 'readfile', 'writefile'}
                         else sqlite3.SQLITE_DENY)
        db.set_progress_handler(lambda: 1, 100000)
        try:
            db.execute('EXPLAIN ' + sql).fetchall()
            return None
        except sqlite3.Error as exc:
            return str(exc)


def main():
    output = Path('reports'); output.mkdir(exist_ok=True)
    summary = {}; flagged = []
    for path in sorted(Path('data/raw').glob('*.jsonl')):
        counts = collections.Counter(); statuses = collections.Counter(); categories = collections.Counter()
        seen = set()
        for index, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
            if not line.strip():
                continue
            row = json.loads(line); counts['rows'] += 1; flags = []
            prompt = row['enhanced_prompt']; completion = row['enhanced_completion']
            digest = hashlib.sha256(prompt.encode()).hexdigest()
            if digest in seen: flags.append('duplicate_prompt')
            seen.add(digest)
            try: answer = json.loads(completion)
            except (ValueError, TypeError):
                flags.append('invalid_json')
                answer = None
            if isinstance(answer, dict):
                statuses[str(answer.get('status'))] += 1
                categories[str(answer.get('error_type'))] += 1
                if set(answer) != FIELDS: flags.append('wrong_fields')
                if answer.get('status') not in {'fixed', 'needs_clarification'}: flags.append('invalid_status')
                if not isinstance(answer.get('explanation'), str) or not answer['explanation'].strip(): flags.append('missing_explanation')
                if not isinstance(answer.get('error_type'), str): flags.append('invalid_error_type')
                sql = answer.get('corrected_sql')
                if answer.get('status') == 'fixed':
                    if not isinstance(sql, str) or not sql.strip(): flags.append('missing_sql')
                    else:
                        match = re.search(r'Schema:\s*(.*?)\s*Task:', prompt, re.S | re.I)
                        if not match: flags.append('schema_not_extractable')
                        else:
                            error = compile_sql(match[1], sql)
                            if error:
                                flags.append('compile_or_schema_error')
                                row['compile_error'] = error
                elif sql is not None: flags.append('clarification_with_sql')
                # Review heuristics only, deliberately not automatic rejection labels.
                explanation = answer.get('explanation', '')
                if isinstance(explanation, str) and re.search(r'(SQLite.{0,80}requir.{0,80}alias|alias.{0,80}requir.{0,80}SQLite|strict SQL mode|HAVING.{0,80}not.{0,30}(valid|standard))', explanation, re.I):
                    flags.append('sqlite_claim_review')
                if isinstance(explanation, str) and re.search(r'No change is required', explanation, re.I): counts['no_change_explanation'] += 1
            elif answer is not None: flags.append('non_object_json')
            counts.update(flags)
            if flags:
                counts['flagged_rows'] += 1
                flagged.append({'dataset': path.name, 'source_line': index, 'flags': flags, **row})
        summary[path.name] = {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                              'counts': dict(counts), 'statuses': dict(statuses), 'error_types': dict(categories)}
    (output/'raw_audit.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    (output/'raw_flagged.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False)+'\n' for r in flagged), encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__': main()
