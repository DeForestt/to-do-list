# aftodo

A full-stack task application using the async server structure from
[`aflat-registry`](https://github.com/DeForestt/aflat-registry): typed JSON
endpoints, separate HTTP handlers, Task models, and database repositories.
The browser remains dependency-free.

## Run

With AFlat 0.11.2 or a compatible newer release on your PATH, run these commands
from the project root:

```sh
aflat build
./aftodo
```

Open http://localhost:8080. `aflat run` also builds and starts the application.
Dependencies are resolved from `aflat.cfg`, including `json_endpoints`, `aflat_db`,
`flat_log`, and `dotenv`.

Normal app runs always store the database at `~/.todo_list_tasks/tasks.db`,
resolving `~` from your home directory and creating `.todo_list_tasks` automatically.
The location stays the same when the working directory changes.

The repository stores records in the `tasks` table; it does not import records
from the former `items` table. IDs are unique; task names may repeat. Updates and
deletes resolve records through `tasks_by_id`; listing uses the table scan iterator.

## Embedded frontend assets

HTML, JavaScript, and CSS are compiled into the executable. Installed `aftodo`
runs without a checkout or a `public/` directory beside it.

Edit the files in `public/`, then regenerate the embedded source before building:

```sh
python3 tools/embed_assets.py
aflat build
```

Commit both the edited assets and `src/UI/Assets/Embedded.af`. The generated
AFlat source is checked in so package installation needs no Python build step.
`python3 tools/embed_assets.py --check` detects stale embedded assets.

## Structure

```text
src/
  main.af                      # Construct the server and run listenAsync
  Models/Task/mod.af           # Task data, independent of JSON and HTTP
  Data/mod.af                 # Database connection and cleanup
  Data/Schemas/Task.af         # Task table and indexes
  Data/Repositories/Task.af    # Row conversion and CRUD
  Server/mod.af               # Async endpoints, logging and database lock
  Server/Task.af              # Typed requests/responses and HTTP handlers
  Server/ErrorResponse.af     # JSON errors
  UI/                         # Embedded frontend assets and content wrappers
  test/                       # Request, repository, handler and asset tests
public/                       # HTML, JavaScript and CSS
```

All database endpoints share an async lock. It protects database initialization
and keeps duplicate checks and writes together across suspension points.

## API

The existing browser contract uses `/api/todos`:

| Method | Route | Body | Success |
| --- | --- | --- | --- |
| GET | `/api/todos` | — | 200 with a task array |
| POST | `/api/todos` | `id`, `name`, optional `description` and `complete` | 204 |
| PUT | `/api/todos/:id` | `{ "complete": true }` | 204 |
| DELETE | `/api/todos/:id` | — | 204 |

Creation requires nonempty string IDs and names. Missing descriptions default to
an empty string and missing completion defaults to false. Invalid JSON and field
types return 400; duplicate IDs return 409; updates and deletes of missing IDs
return 404. Handler errors use `{ "error": "message" }`; typed endpoint parsing
errors use the HTTP library's standard error response.

`created_at` is assigned by the server as Unix time in milliseconds and preserved
on updates. It is stored as `i64` and serialized as a decimal string because the
current JSON library's numeric variant is a 32-bit integer. Clients do not need to
supply this field.

```sh
curl -X POST http://localhost:8080/api/todos \
  -H 'Content-Type: application/json' \
  -d '{"id":"task-1","name":"Try AFlat"}'
curl http://localhost:8080/api/todos
curl -X PUT http://localhost:8080/api/todos/task-1 \
  -H 'Content-Type: application/json' -d '{"complete":true}'
curl -X DELETE http://localhost:8080/api/todos/task-1
```

## Tests

```sh
aflat test
python3 test/http_e2e.py
```

The suites explicitly enable `AFLAT_TASK_TESTING=1` with a temporary
`AFLAT_TASK_DB_PATH`; normal app runs ignore that path override.
The AFlat suite selects and removes its own temporary database. The HTTP suite
requires a built `./aftodo` and an available port 8080. It copies just the binary
to a temporary install directory and starts it from a separate working directory
without `public/`. It compares served assets with their sources, and checks
validation, CRUD, concurrent duplicate creation, and restart persistence using
a temporary database.
