"""Capture SQLite failures and apply tested edits to literal Python queries."""

import argparse
import ast
import io
import json
import logging
import os
from pathlib import Path
import sqlite3
import subprocess
import tarfile
import tempfile
import tokenize
import traceback

from repair_sqlite import parse_bindings, repair_database
from run_querypatch import load_completion


def execute_with_capture(connection, sql, bindings=(), *, on_failure):
    """Use at a Python query call site. A captured failure still reaches the app."""
    try:
        return connection.execute(sql, bindings)
    except sqlite3.Error as error:
        caller = traceback.extract_stack(limit=2)[0]
        try:
            on_failure({
                'file': str(Path(caller.filename).resolve()),
                'line': caller.lineno,
                'sql': sql,
                'error': str(error),
            })
        except Exception:
            logging.getLogger(__name__).exception('Could not record the SQLite failure')
        raise


def replace_literal(source, line, sql, corrected):
    matches = [
        node for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Constant) and node.value == sql
        and node.lineno <= line <= node.end_lineno
    ]
    if len(matches) != 1:
        raise ValueError('Expected one matching SQL string literal at the captured line.')
    node = matches[0]
    lines = source.encode('utf-8').splitlines(keepends=True)
    start = sum(map(len, lines[:node.lineno - 1])) + node.col_offset
    stop = sum(map(len, lines[:node.end_lineno - 1])) + node.end_col_offset
    edited = (source.encode('utf-8')[:start] + repr(corrected).encode('utf-8')
              + source.encode('utf-8')[stop:]).decode('utf-8')
    ast.parse(edited)
    return edited


def repair_source(repo, failure, database, intent, complete, test_command, *,
                  bindings=(), apply=False):
    """Test a narrowly scoped source edit on a committed checkout before applying it."""
    report = {'status': 'open', 'file': failure.get('file'), 'changed': False,
              'checks': {}, 'remaining': []}
    try:
        root = Path(repo).resolve(strict=True)
        path = (root / failure['file']).resolve(strict=True)
        relative = path.relative_to(root)
        if path.suffix != '.py' or not test_command:
            raise ValueError('A Python source file and a project test command are required.')
        original = path.read_bytes()
        encoding, _ = tokenize.detect_encoding(io.BytesIO(original).readline)
        source = original.decode(encoding)
        replace_literal(source, failure['line'], failure['sql'], failure['sql'])

        answer = repair_database(database, intent, failure['sql'], complete,
                                 error=failure['error'], bindings=bindings)
        report['repair'] = answer
        validation = answer['validation']
        report['checks']['sqlite'] = validation['status']
        if validation['status'] != 'compiled_readonly':
            raise ValueError(validation.get('reason') or answer['explanation'])
        if answer['corrected_sql'] == failure['sql']:
            raise ValueError('The model returned the original query.')
        edited = replace_literal(source, failure['line'], failure['sql'],
                                 answer['corrected_sql']).encode(encoding)
        archive = subprocess.check_output(['git', 'archive', 'HEAD'], cwd=root)
        with tempfile.TemporaryDirectory(prefix='querypatch-test-') as directory:
            with tarfile.open(fileobj=io.BytesIO(archive)) as snapshot:
                snapshot.extractall(directory, filter='data')
            isolated = Path(directory) / relative
            if isolated.read_bytes() != original:
                raise ValueError('The captured file differs from HEAD. Commit it before testing.')
            isolated.write_bytes(edited)
            result = subprocess.run(test_command, cwd=directory, timeout=120,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, errors='replace', check=False)
            report['checks']['tests'] = {'exit_code': result.returncode,
                                         'output': result.stdout[-4000:]}
            if result.returncode:
                raise ValueError('The project tests failed.')
        report['status'] = 'tested'
        if apply:
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as pending:
                temporary = Path(pending.name)
                try:
                    pending.write(edited)
                    pending.flush()
                    temporary.chmod(path.stat().st_mode & 0o777)
                    if path.read_bytes() != original:
                        raise ValueError('The source changed during testing. Retry.')
                    os.replace(temporary, path)
                finally:
                    temporary.unlink(missing_ok=True)
            report.update(status='applied', changed=True)

    except (KeyError, OSError, RuntimeError, ValueError, SyntaxError, TypeError,
            sqlite3.Error, subprocess.SubprocessError, tarfile.TarError, ImportError) as error:
        report["status"] = "open"
        report['remaining'].append(str(error))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('failure', type=Path, help='JSON object from execute_with_capture')
    parser.add_argument('--repo', type=Path, default=Path.cwd())
    parser.add_argument('--database', type=Path, required=True)
    parser.add_argument('--intent', required=True)
    parser.add_argument('--adapter', type=Path, required=True)
    parser.add_argument('--device', choices=('cpu', 'cuda'), default='cpu')
    parser.add_argument('--bindings', type=parse_bindings, default=())
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--test', required=True, nargs=argparse.REMAINDER)
    args = parser.parse_args()

    def complete(messages):
        return load_completion(args.adapter, args.device)(messages)

    failure = json.loads(args.failure.read_text(encoding='utf-8'))
    if isinstance(failure, dict) and 'failure' in failure:
        failure = failure['failure']
    result = repair_source(args.repo, failure, args.database, args.intent, complete,
                           args.test, bindings=args.bindings, apply=args.apply)
    print(json.dumps(result, indent=2))
    return int(bool(result['remaining']))


if __name__ == '__main__':
    raise SystemExit(main())
