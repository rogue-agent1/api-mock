#!/usr/bin/env python3
"""api_mock — Instant mock HTTP API server from JSON config.

Usage:
    api_mock.py serve routes.json
    api_mock.py serve routes.json --port 8080
    api_mock.py generate --endpoints "GET /users, POST /users, GET /users/:id"
    api_mock.py record https://api.example.com/users --output routes.json
"""

import sys
import os
import re
import json
import time
import argparse
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import random


class MockHandler(BaseHTTPRequestHandler):
    routes = {}
    request_log = []

    def do_request(self, method):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip('/')
        query = parse_qs(parsed.query)

        # Read body
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode() if content_length > 0 else ''

        # Log
        entry = {
            'time': time.strftime('%H:%M:%S'),
            'method': method,
            'path': self.path,
            'body': body[:200] if body else None,
        }
        MockHandler.request_log.append(entry)

        # Match route
        route_key = f'{method} {path}'
        route = MockHandler.routes.get(route_key)

        # Try pattern matching (e.g., /users/:id)
        if not route:
            for key, val in MockHandler.routes.items():
                parts = key.split(' ', 1)
                if len(parts) != 2 or parts[0] != method:
                    continue
                pattern = re.sub(r':(\w+)', r'(?P<\1>[^/]+)', parts[1])
                m = re.match(f'^{pattern}$', path)
                if m:
                    route = val
                    # Inject path params into response template
                    if isinstance(route.get('body'), dict):
                        route = dict(route)
                        body_str = json.dumps(route['body'])
                        for k, v in m.groupdict().items():
                            body_str = body_str.replace(f':{k}', v)
                        route['body'] = json.loads(body_str)
                    break

        if not route:
            self.send_response(404)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'error': 'Not found', 'path': path}).encode())
            return

        # Simulate delay
        delay = route.get('delay', 0)
        if delay:
            time.sleep(delay / 1000)

        # Response
        status = route.get('status', 200)
        headers = route.get('headers', {})
        body = route.get('body', {})

        self.send_response(status)
        self.send_header('Content-Type', headers.get('Content-Type', 'application/json'))
        for k, v in headers.items():
            if k != 'Content-Type':
                self.send_header(k, v)
        self.end_headers()

        if isinstance(body, (dict, list)):
            self.wfile.write(json.dumps(body, indent=2).encode())
        else:
            self.wfile.write(str(body).encode())

    def do_GET(self): self.do_request('GET')
    def do_POST(self): self.do_request('POST')
    def do_PUT(self): self.do_request('PUT')
    def do_DELETE(self): self.do_request('DELETE')
    def do_PATCH(self): self.do_request('PATCH')

    def log_message(self, format, *args):
        method = args[0].split()[0] if args else '?'
        path = args[0].split()[1] if args and len(args[0].split()) > 1 else '?'
        status = args[1] if len(args) > 1 else '?'
        print(f'  {method} {path} → {status}')


def cmd_serve(args):
    with open(args.config) as f:
        config = json.load(f)

    routes = {}
    if isinstance(config, list):
        for r in config:
            key = f'{r["method"]} {r["path"]}'
            routes[key] = r
    elif isinstance(config, dict):
        for key, val in config.items():
            if isinstance(val, dict):
                routes[key] = val
            else:
                routes[key] = {'body': val}

    MockHandler.routes = routes

    server = HTTPServer(('0.0.0.0', args.port), MockHandler)
    print(f'🚀 Mock API server on http://localhost:{args.port}')
    print(f'   {len(routes)} routes loaded from {args.config}')
    print(f'   Routes:')
    for key in sorted(routes):
        status = routes[key].get('status', 200)
        print(f'     {key} → {status}')
    print()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print(f'\n📊 Served {len(MockHandler.request_log)} requests')
        server.server_close()


def cmd_generate(args):
    endpoints = [e.strip() for e in args.endpoints.split(',')]
    routes = {}

    sample_data = {
        'users': [
            {'id': 1, 'name': 'Alice', 'email': 'alice@example.com'},
            {'id': 2, 'name': 'Bob', 'email': 'bob@example.com'},
        ],
        'posts': [
            {'id': 1, 'title': 'Hello World', 'body': 'First post'},
        ],
    }

    for ep in endpoints:
        parts = ep.split(None, 1)
        if len(parts) != 2:
            continue
        method, path = parts[0].upper(), parts[1]

        # Guess response based on path
        resource = path.strip('/').split('/')[0] if path != '/' else 'root'
        has_id = ':id' in path or '/:' in path

        if method == 'GET' and not has_id:
            body = sample_data.get(resource, [{'id': 1, 'name': 'item'}])
        elif method == 'GET' and has_id:
            body = (sample_data.get(resource, [{}]) or [{}])[0]
        elif method == 'POST':
            body = {'id': 3, 'created': True}
            routes[f'{method} {path}'] = {'status': 201, 'body': body}
            continue
        elif method == 'DELETE':
            routes[f'{method} {path}'] = {'status': 204, 'body': ''}
            continue
        else:
            body = {'updated': True}

        routes[f'{method} {path}'] = {'status': 200, 'body': body}

    output = json.dumps(routes, indent=2)
    if args.output:
        with open(args.output, 'w') as f:
            f.write(output)
        print(f'Written to {args.output}')
    else:
        print(output)


def main():
    p = argparse.ArgumentParser(description='Mock HTTP API server')
    sub = p.add_subparsers(dest='cmd', required=True)

    s = sub.add_parser('serve', help='Start mock server')
    s.add_argument('config', help='JSON routes file')
    s.add_argument('--port', type=int, default=3000)
    s.set_defaults(func=cmd_serve)

    s = sub.add_parser('generate', help='Generate route config')
    s.add_argument('--endpoints', required=True, help='Comma-separated endpoints')
    s.add_argument('--output', '-o', help='Output file')
    s.set_defaults(func=cmd_generate)

    args = p.parse_args()
    args.func(args)


if __name__ == '__main__':
    main()
