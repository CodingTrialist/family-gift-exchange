"""Lightweight, zero-dependency Python web server for the Family Gift Exchange.

Run locally:
    python3 app.py

Deploy to the web (e.g., Render, Railway, PythonAnywhere, Cloud Run):
    gunicorn app:application
"""

from __future__ import annotations

from dataclasses import asdict
import json
import mimetypes
import os
from pathlib import Path
from socketserver import ThreadingMixIn
from typing import Callable, Iterable, List, Tuple
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

from matcher import (
    MAX_PARTICIPANTS,
    ExchangeError,
    Person,
    build_exclusions,
    generate_exchange,
    sample_family,
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


class ThreadingWSGIServer(ThreadingMixIn, WSGIServer):
    """Handle concurrent browser requests cleanly during local development."""

    daemon_threads = True


class QuietWSGIRequestHandler(WSGIRequestHandler):
    """Compact request logs."""

    def log_message(self, format: str, *args) -> None:  # noqa: A003
        print(f"[server] {self.address_string()} - {format % args}")


def _json_response(
    start_response: Callable,
    status: str,
    payload: dict,
) -> List[bytes]:
    body = json.dumps(payload).encode("utf-8")
    headers = [
        ("Content-Type", "application/json; charset=utf-8"),
        ("Content-Length", str(len(body))),
        ("Cache-Control", "no-store"),
    ]
    start_response(status, headers)
    return [body]


def _serve_file(start_response: Callable, file_path: Path) -> List[bytes]:
    try:
        resolved = file_path.resolve()
        if not resolved.is_relative_to(STATIC_DIR.resolve()) or not resolved.is_file():
            return _json_response(start_response, "404 Not Found", {"error": "Not found"})
    except OSError:
        return _json_response(start_response, "404 Not Found", {"error": "Not found"})

    mime_type, _ = mimetypes.guess_type(str(resolved))
    content_type = mime_type or "application/octet-stream"
    if content_type.startswith("text/") or content_type in (
        "application/javascript",
        "image/svg+xml",
    ):
        content_type = f"{content_type}; charset=utf-8"

    data = resolved.read_bytes()
    headers = [
        ("Content-Type", content_type),
        ("Content-Length", str(len(data))),
    ]
    start_response("200 OK", headers)
    return [data]


def _read_json_body(environ: dict) -> dict:
    try:
        content_length = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError as exc:
        raise ExchangeError("Invalid Content-Length header.") from exc

    if content_length > 256_000:
        raise ExchangeError("Request payload is too large.")

    raw = environ["wsgi.input"].read(content_length) if content_length > 0 else b"{}"
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ExchangeError("Invalid JSON request body.") from exc

    if not isinstance(data, dict):
        raise ExchangeError("Request body must be a JSON object.")
    return data


def _parse_people(raw_people: object) -> List[Person]:
    if not isinstance(raw_people, list):
        raise ExchangeError("'people' must be a list of family members.")

    people: List[Person] = []
    for idx, entry in enumerate(raw_people):
        if not isinstance(entry, dict):
            raise ExchangeError(f"Family member at position {idx + 1} must be an object.")
        name = entry.get("name", "")
        spouse = entry.get("spouse") or None
        children_raw = entry.get("children") or []
        if not isinstance(children_raw, list):
            raise ExchangeError(f"'children' for '{name}' must be a list.")
        last_year = entry.get("last_year_recipient") or None

        people.append(
            Person(
                name=str(name),
                spouse=str(spouse) if spouse is not None else None,
                children=[str(c) for c in children_raw if c],
                last_year_recipient=str(last_year) if last_year is not None else None,
            )
        )
    return people


def application(environ: dict, start_response: Callable) -> Iterable[bytes]:
    """Standard WSGI entry point."""
    method = environ.get("REQUEST_METHOD", "GET").upper()
    path = environ.get("PATH_INFO", "/")

    if method == "GET" and path == "/":
        return _serve_file(start_response, STATIC_DIR / "index.html")

    if method == "GET" and path.startswith("/static/"):
        rel = path[len("/static/") :]
        return _serve_file(start_response, STATIC_DIR / rel)

    if method == "GET" and path == "/api/health":
        return _json_response(
            start_response,
            "200 OK",
            {"status": "ok", "max_participants": MAX_PARTICIPANTS},
        )

    if method == "GET" and path == "/api/sample":
        people = [asdict(person) for person in sample_family()]
        return _json_response(start_response, "200 OK", {"people": people})

    if method == "POST" and path == "/api/draw":
        try:
            payload = _read_json_body(environ)
            people = _parse_people(payload.get("people"))
            prev_raw = payload.get("previous_draw")
            previous_draw = prev_raw if isinstance(prev_raw, dict) else None

            draw = generate_exchange(people, previous_draw=previous_draw)
            _, exclusions = build_exclusions(people)

            assignments = [
                {"giver": giver, "recipient": recipient}
                for giver, recipient in draw.items()
            ]
            return _json_response(
                start_response,
                "200 OK",
                {
                    "assignments": assignments,
                    "draw": draw,
                    "exclusions": {k: sorted(v - {k}) for k, v in exclusions.items()},
                },
            )
        except ExchangeError as exc:
            return _json_response(start_response, "400 Bad Request", {"error": str(exc)})

    return _json_response(start_response, "404 Not Found", {"error": "Endpoint not found."})


def main() -> None:
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    server = make_server(
        host,
        port,
        application,
        server_class=ThreadingWSGIServer,
        handler_class=QuietWSGIRequestHandler,
    )
    print(f"Family Gift Exchange running at http://{host}:{port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
