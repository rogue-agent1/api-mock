# api_mock

Instant mock HTTP API server from JSON config. Route matching, path params, delays, custom status codes.

## Usage

```bash
# Generate route config
python3 api_mock.py generate --endpoints "GET /users, POST /users, GET /users/:id, DELETE /users/:id" -o routes.json

# Start mock server
python3 api_mock.py serve routes.json --port 3000
```

## Route Config Format

```json
{
  "GET /users": {
    "status": 200,
    "body": [{"id": 1, "name": "Alice"}]
  },
  "GET /users/:id": {
    "status": 200,
    "body": {"id": ":id", "name": "Alice"},
    "delay": 100
  },
  "POST /users": {
    "status": 201,
    "body": {"created": true}
  }
}
```

## Features
- Path parameter matching (`:id`, `:slug`)
- Custom status codes, headers, delays
- Request logging
- Auto-generate routes from endpoint list

## Zero dependencies. Single file. Python 3.8+.
