"""Generate and check a read-only SQLite repair with an Adaption LoRA export."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from querypatch import SYSTEM, authorize_readonly, prompt, validate_output
from run_querypatch import load_completion, validate_adapter


def read_schema(connection):
    definitions = connection.execute("""
        SELECT sql FROM main.sqlite_schema
        WHERE type IN ('table', 'view') AND sql IS NOT NULL
          AND name NOT GLOB 'sqlite_*'
        ORDER BY type, name
    """)
    return '\n'.join(sql.rstrip().rstrip(';') + ';' for (sql,) in definitions)


def check_readonly(connection, sql, bindings):
    if len(sql) > 20_000 or '\x00' in sql:
        raise ValueError('SQL must be at most 20,000 characters and contain no NUL.')

    # EXPLAIN compiles the statement without running its query instructions.
    # The authorizer runs during compilation, including for referenced views.
    selected = False

    def authorize(action, arg1, arg2, database, source):
        nonlocal selected
        if action == sqlite3.SQLITE_SELECT:
            selected = True
        return authorize_readonly(action, arg1, arg2, database, source)

    connection.set_authorizer(authorize)
    try:
        with closing(connection.execute('EXPLAIN ' + sql, bindings)):
            if not selected:
                raise ValueError('Expected one read-only query that returns rows.')
    finally:
        connection.set_authorizer(None)


def repair_database(database, intent, sql, complete, *, error=None, bindings=()):
    """Return the model answer and the local SQLite compilation result."""
    uri = Path(database).resolve(strict=True).as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        connection.execute('PRAGMA trusted_schema=OFF')
        schema = read_schema(connection)
    messages = [
        {'role': 'system', 'content': SYSTEM},
        {'role': 'user', 'content': prompt({
            'schema': schema, 'intent': intent, 'broken': sql, 'error': error,
        })},
    ]
    answer = validate_output(complete(messages))
    if answer['status'] == 'needs_clarification':
        return {**answer, 'validation': {'status': 'not_applicable'}}
    try:
        with closing(sqlite3.connect(uri, uri=True, cached_statements=0)) as connection:
            connection.execute('PRAGMA trusted_schema=OFF')
            connection.execute('PRAGMA query_only=ON')
            connection.execute('BEGIN')
            if read_schema(connection) != schema:
                raise ValueError('The SQLite schema changed during inference. Retry against the current schema.')
            check_readonly(connection, answer['corrected_sql'], bindings)
    except (sqlite3.Error, ValueError, OverflowError) as exc:
        return {**answer, 'validation': {'status': 'rejected', 'reason': str(exc)}}
    return {**answer, 'validation': {'status': 'compiled_readonly'}}


def parse_bindings(value):
    try:
        bindings = json.loads(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError('Expected a JSON array or object.') from error
    if not isinstance(bindings, (list, dict)):
        raise argparse.ArgumentTypeError('Expected a JSON array or object.')
    values = bindings.values() if isinstance(bindings, dict) else bindings
    if any(isinstance(item, (list, dict)) for item in values):
        raise argparse.ArgumentTypeError('Bindings must be scalar values.')
    return bindings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database', type=Path, help='Existing local SQLite database file')
    parser.add_argument('--intent', required=True, help='The rows the query should return')
    parser.add_argument('--sql', required=True, help='The candidate query')
    parser.add_argument('--error', help='Optional SQLite error message')
    parser.add_argument('--bindings', type=parse_bindings, default=(),
                        help='JSON array or object for SQL placeholders, used only by SQLite')
    parser.add_argument('--adapter', required=True, type=Path,
                        help='Directory containing the released or locally exported Adaption adapter')
    parser.add_argument('--device', choices=('cpu', 'cuda'), default='cpu')
    args = parser.parse_args()

    def complete(messages):
        return load_completion(args.adapter, args.device)(messages)

    try:
        validate_adapter(args.adapter)
        result = repair_database(args.database, args.intent, args.sql, complete,
                                 error=args.error, bindings=args.bindings)
    except (ImportError, OSError, RuntimeError, sqlite3.Error, TypeError, ValueError) as error:
        parser.exit(2, f'QueryPatch: {error}\n')
    print(json.dumps(result, indent=2))
    return int(result['validation']['status'] == 'rejected')


if __name__ == '__main__':
    raise SystemExit(main())
