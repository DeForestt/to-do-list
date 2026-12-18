#!/usr/bin/env python3
"""Test a standalone installed-layout executable and isolated database after aflat build."""
import argparse
import concurrent.futures
import http.client
import json
import os
from pathlib import Path
import socket
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def request(method, path, body=None, raw=False):
    connection = http.client.HTTPConnection("127.0.0.1", 8080, timeout=15)
    try:
        payload = body if raw else (json.dumps(body) if body is not None else None)
        connection.request(method, path, payload, {"Content-Type": "application/json"})
        response = connection.getresponse()
        return response.status, response.read(), response.getheader("Content-Type", "")
    finally:
        connection.close()


def expect(method, path, status, body=None, raw=False):
    actual, content, content_type = request(method, path, body, raw)
    assert actual == status, (method, path, actual, status, content)
    if actual >= 400:
        # Typed endpoint validation follows the HTTP library's error rendering.
        assert content, (actual, "empty error response")
    return content, content_type


def start(env, log, binary, working_directory):
    process = subprocess.Popen([str(binary)], cwd=working_directory, env=env, stdout=log, stderr=log)
    for _ in range(100):
        if process.poll() is not None:
            raise AssertionError(f"Server exited with {process.returncode}; see {log.name}")
        try:
            request("GET", "/api/todos")
            return process
        except (OSError, http.client.HTTPException):
            time.sleep(0.1)
    process.terminate()
    process.wait(timeout=10)
    raise AssertionError("Server did not become ready")


def stop(process):
    process.terminate()
    process.wait(timeout=10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=ROOT / "aftodo", help="Executable to test")
    args = parser.parse_args()
    subprocess.run([sys.executable, str(ROOT / "tools/embed_assets.py"), "--check"], check=True)
    # Never send test traffic to an already-running application.
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind(("127.0.0.1", 8080))
    with tempfile.TemporaryDirectory(prefix="todo-http-") as directory:
        binary = Path(directory) / "bin" / "aftodo"
        binary.parent.mkdir()
        shutil.copy2(args.binary, binary)
        working_directory = Path(directory) / "work"
        working_directory.mkdir()
        env = dict(os.environ, AFLAT_TASK_TESTING="1", AFLAT_TASK_DB_PATH=str(Path(directory) / "todo.db"))
        with open(Path(directory) / "server.log", "w+") as log:
            try:
                process = start(env, log, binary, working_directory)
                try:
                    for path, mime in [("/", "text/html"), ("/index.js", "application/javascript"), ("/styles.css", "text/css")]:
                        body, content_type = expect("GET", path, 200)
                        assert body and content_type.startswith(mime)
                        filename = "index.html" if path == "/" else path.lstrip("/")
                        assert body == (ROOT / "public" / filename).read_bytes(), filename
                    body, _ = expect("GET", "/api/todos", 200)
                    assert json.loads(body) == []
                    expect("POST", "/api/todos", 400, "{", raw=True)
                    for invalid in [{}, {"id": "x", "name": 1}, {"id": "x", "name": "x", "complete": "false"}]:
                        expect("POST", "/api/todos", 400, invalid)
                    task = {"id": "one", "name": 'Task "quoted"', "description": "notes\nwith newline", "complete": False}
                    expect("POST", "/api/todos", 204, task)
                    expect("POST", "/api/todos", 409, task)
                    expect("POST", "/api/todos", 204, {"id": "two", "name": task["name"]})
                    body, _ = expect("GET", "/api/todos", 200)
                    records = {item["id"]: item for item in json.loads(body)}
                    assert len(records) == 2 and records["two"]["description"] == ""
                    for key, value in task.items():
                        assert records["one"][key] == value
                    created_at = records["one"]["created_at"]
                    assert int(created_at) > 0
                    expect("PUT", "/api/todos/one", 400, {})
                    expect("PUT", "/api/todos/one", 400, {"complete": 1})
                    expect("PUT", "/api/todos/missing", 404, {"complete": True})
                    expect("PUT", "/api/todos/one", 204, {"complete": True})
                    expect("DELETE", "/api/todos/missing", 404)
                    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                        results = list(pool.map(lambda i: request("POST", "/api/todos", {"id": "racing", "name": "Concurrent"})[0], range(4)))
                    assert sorted(results) == [204, 409, 409, 409], results
                finally:
                    stop(process)
                process = start(env, log, binary, working_directory)
                try:
                    body, _ = expect("GET", "/api/todos", 200)
                    records = {item["id"]: item for item in json.loads(body)}
                    assert records["one"]["complete"] is True
                    assert records["one"]["created_at"] == created_at
                    for task_id in records:
                        expect("DELETE", f"/api/todos/{task_id}", 204)
                    expect("DELETE", "/api/todos/one", 404)
                    body, _ = expect("GET", "/api/todos", 200)
                    assert json.loads(body) == []
                    expect("POST", "/api/todos", 204, {"id": "one", "name": "Reused ID"})
                    expect("PUT", "/api/todos/one", 204, {"complete": True})
                    expect("DELETE", "/api/todos/one", 204)
                    expect("DELETE", "/api/todos/one", 404)
                finally:
                    stop(process)
            except BaseException:
                log.flush()
                log.seek(0)
                print(log.read()[-8000:])
                raise
    print("HTTP checks passed: assets, validation, CRUD, concurrency, persistence")


if __name__ == "__main__":
    main()
