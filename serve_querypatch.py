"""Serve the QueryPatch workbench and optional local Adaption inference."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
from urllib.parse import urlsplit

from querypatch import SYSTEM, prompt, validate_output
from run_querypatch import load_completion, validate_adapter
from score_grounded import judge, load_predictions
from score_heldout import CASES

ROOT = Path(__file__).resolve().parent
FIELDS = {'schema': 12_000, 'intent': 2_000, 'sql': 8_000, 'error': 2_000}
MAX_BODY = 160_000
STATIC = {
    '/': ('index.html', 'text/html; charset=utf-8'),
    '/styles.css': ('styles.css', 'text/css; charset=utf-8'),
    '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
}


class Workbench:
    def __init__(self, adapter=None, device='cpu'):
        self.adapter = adapter
        self.device = device
        self.complete = None
        self.inference_lock = threading.Lock()
        example = next(case for case in CASES if case['id'] == 'boolean_precedence')
        self.example = {
            'schema': example['schema'], 'intent': example['intent'],
            'sql': example['candidate_sql'], 'error': '',
        }
        predictions = load_predictions(ROOT / 'reports/tuned_heldout_predictions.jsonl', CASES)
        self.saved_answer = validate_output(predictions[example['id']])
        self.saved_verified = judge(example, self.saved_answer)['correct']

    def configuration(self):
        return {
            'mode': 'model' if self.adapter else 'example',
            'example': self.example,
        }

    def repair(self, data):
        if not isinstance(data, dict) or data.keys() - FIELDS.keys():
            return 400, {'error': 'Send schema, intent, SQL, and an optional SQLite error.'}
        request = {}
        for name, limit in FIELDS.items():
            value = data.get(name, '')
            if not isinstance(value, str) or len(value) > limit or (name != 'error' and not value.strip()):
                return 400, {'error': f'Check the {name} field. Its limit is {limit:,} characters.'}
            request[name] = value.strip()

        if not self.adapter:
            if request != self.example:
                return 409, {'error': 'This preview runs the saved example. A local adapter is required for custom queries.'}
            return 200, {
                'answer': self.saved_answer,
                'source': 'recorded',
                'verification': 'fixtures_passed' if self.saved_verified else 'unverified',
            }

        if not self.inference_lock.acquire(blocking=False):
            return 429, {'error': 'Another repair is running. Try again when it finishes.'}
        try:
            if self.complete is None:
                try:
                    self.complete = load_completion(self.adapter, self.device)
                except (ImportError, OSError, RuntimeError, ValueError) as error:
                    print(f'Unable to load QueryPatch: {type(error).__name__}', flush=True)
                    return 503, {'error': 'The adapter could not load. Check the model files and dependencies.'}
            model_input = {
                'schema': request['schema'],
                'intent': request['intent'],
                'broken': request['sql'],
                'error': request['error'],
            }
            messages = [
                {'role': 'system', 'content': SYSTEM},
                {'role': 'user', 'content': prompt(model_input)},
            ]
            try:
                answer = validate_output(self.complete(messages))
            except (RuntimeError, TypeError, ValueError):
                return 502, {'error': 'The model did not return a usable repair. Try clarifying the intended result.'}
        finally:
            self.inference_lock.release()
        return 200, {'answer': answer, 'source': 'model', 'verification': 'unverified'}


class Handler(BaseHTTPRequestHandler):
    def send_data(self, status, content_type, content):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy',
                         "default-src 'self'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, status, payload):
        self.send_data(status, 'application/json; charset=utf-8', json.dumps(payload).encode())

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/api/workbench':
            self.send_json(200, self.server.workbench.configuration())
        elif path in STATIC:
            name, content_type = STATIC[path]
            self.send_data(200, content_type, (ROOT / 'web' / name).read_bytes())
        else:
            self.send_json(404, {'error': 'Page not found.'})

    def do_POST(self):
        if urlsplit(self.path).path != '/api/repair':
            self.send_json(404, {'error': 'Page not found.'})
            return
        if self.headers.get_content_type() != 'application/json':
            self.send_json(415, {'error': 'Send the repair request as JSON.'})
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
        except ValueError:
            length = 0
        if not 0 < length <= MAX_BODY:
            self.send_json(413, {'error': 'The repair request is empty or too large.'})
            return
        try:
            request = json.loads(self.rfile.read(length))
        except (ValueError, RecursionError):
            self.send_json(400, {'error': 'The repair request is not valid JSON.'})
            return
        self.send_json(*self.server.workbench.repair(request))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=3000)
    parser.add_argument('--adapter', type=Path, help='Directory of an exported Adaption adapter')
    parser.add_argument('--device', choices=('cpu', 'cuda'), default='cpu')
    args = parser.parse_args()
    if args.adapter:
        try:
            validate_adapter(args.adapter)
        except ValueError as error:
            parser.error(str(error))

    with ThreadingHTTPServer((args.host, args.port), Handler) as server:
        server.workbench = Workbench(args.adapter, args.device)
        print(f'QueryPatch listening on {args.host}:{server.server_port}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
