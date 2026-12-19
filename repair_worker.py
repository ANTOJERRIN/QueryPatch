"""Process locally captured SQLite failures and write workbench-ready reports."""

import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import tempfile
from uuid import uuid4

from repair_sqlite import parse_bindings
from repair_source import repair_source
from run_querypatch import load_completion, validate_adapter


def write_json(path, payload):
    with tempfile.NamedTemporaryFile(
        mode='w', encoding='utf-8', dir=path.parent, delete=False
    ) as output:
        temporary = Path(output.name)
        try:
            json.dump(payload, output, indent=2)
            output.write('\n')
            output.flush()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def failure_sink(queue, *, intent):
    """Build the callback passed to execute_with_capture at a query site."""
    if not isinstance(intent, str) or not intent.strip():
        raise ValueError('Describe the intended result for this query.')
    pending = Path(queue).resolve() / 'pending'

    def enqueue(failure):
        pending.mkdir(mode=0o700, parents=True, exist_ok=True)
        write_json(pending / f'{uuid4().hex}.json', {'failure': failure, 'intent': intent})

    return enqueue


@contextmanager
def worker_lock(queue):
    with (queue / '.worker.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def drain_queue(queue, repo, database, complete, test_command, *, bindings=()):
    """Process one snapshot of pending events and return the report paths."""
    queue = Path(queue).resolve()
    queue.mkdir(mode=0o700, parents=True, exist_ok=True)
    pending = queue / 'pending'
    reports = queue / 'reports'
    reports.mkdir(mode=0o700, exist_ok=True)
    processed = queue / 'processed'
    processed.mkdir(mode=0o700, exist_ok=True)
    finished = []
    with worker_lock(queue):
        for event_path in sorted(pending.glob('*.json')):
            report_path = reports / event_path.name
            if not report_path.exists():
                try:
                    event = json.loads(event_path.read_text(encoding='utf-8'))
                    failure, intent = event['failure'], event['intent']
                    if not isinstance(failure, dict) or not isinstance(intent, str) or not intent.strip():
                        raise ValueError('Expected a failure object and a nonempty intent.')
                except (KeyError, TypeError, ValueError) as error:
                    report = {'status': 'open', 'file': None, 'changed': False,
                              'checks': {}, 'remaining': [f'Invalid event: {error}']}
                else:
                    report = repair_source(repo, failure, database, intent, complete,
                                           test_command, bindings=bindings)
                write_json(report_path, report)
            event_path.replace(processed / event_path.name)
            finished.append(report_path)
    return finished


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('queue', type=Path)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--database', type=Path, required=True)
    parser.add_argument('--adapter', type=Path, required=True)
    parser.add_argument('--device', choices=('cpu', 'cuda'), default='cpu')
    parser.add_argument('--bindings', type=parse_bindings, default=())
    parser.add_argument('--test', required=True, nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if not args.test:
        parser.error('--test requires a command')

    completion = None

    def complete(messages):
        nonlocal completion
        if completion is None:
            completion = load_completion(args.adapter, args.device)
        return completion(messages)

    try:
        validate_adapter(args.adapter)
        for report in drain_queue(args.queue, args.repo, args.database, complete,
                                  args.test, bindings=args.bindings):
            print(report)
    except BlockingIOError:
        parser.exit(1, 'QueryPatch: another worker is processing this queue.\n')
    except (OSError, ValueError) as error:
        parser.exit(1, f'QueryPatch: {error}\n')


if __name__ == '__main__':
    main()
