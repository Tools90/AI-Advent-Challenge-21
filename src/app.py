from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
DATA_DIR = ROOT / "data"
REPORTS_DIR = ROOT / "reports"
BUILD_REPORTS = {"comparison.md", "query_demo.md"}
RESET_FILES = [
    DATA_DIR / "index_fixed.sqlite",
    DATA_DIR / "index_structural.sqlite",
    DATA_DIR / "manifest.json",
    REPORTS_DIR / "comparison.json",
    REPORTS_DIR / "comparison.md",
    REPORTS_DIR / "query_demo.md",
]
MARKDOWN = MarkdownIt("commonmark", {"html": False}).enable("table")

_build_lock = threading.Lock()
_build_state: dict[str, object] = {
    "running": False,
    "logs": "",
    "exitCode": None,
    "startedAt": None,
    "finishedAt": None,
    "error": "",
}


def read_json(path: Path) -> dict[str, object] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def index_info(name: str) -> dict[str, object]:
    path = DATA_DIR / f"index_{name}.sqlite"
    if not path.exists():
        return {"exists": False, "chunks": 0, "bytes": 0}
    info: dict[str, object] = {"exists": True, "bytes": path.stat().st_size, "chunks": 0}
    try:
        connection = sqlite3.connect(path)
        try:
            info["chunks"] = connection.execute("SELECT count(*) FROM chunks").fetchone()[0]
            meta = dict(connection.execute("SELECT key, value FROM meta").fetchall())
            info["model"] = json.loads(meta.get("model", '""'))
            info["dimension"] = json.loads(meta.get("dimension", "0"))
        finally:
            connection.close()
    except (OSError, sqlite3.Error):
        pass
    return info


def current_state() -> dict[str, object]:
    manifest = read_json(DATA_DIR / "manifest.json") or {}
    comparison = read_json(REPORTS_DIR / "comparison.json") or {}
    corpus_files = []
    corpus_dir = ROOT / "corpus"
    if corpus_dir.exists():
        corpus_files = [path for path in corpus_dir.rglob("*") if path.is_file()]
    indexes = {"fixed": index_info("fixed"), "structural": index_info("structural")}
    build = dict(_build_state)
    if build["running"] and build["startedAt"]:
        build["elapsedSeconds"] = round(
            time.time() - datetime.fromisoformat(str(build["startedAt"])).timestamp(), 1
        )
    return {
        "manifest": manifest,
        "comparison": comparison.get("strategies", {}),
        "indexes": indexes,
        "build": build,
        "corpusFiles": len(corpus_files),
        "reports": {
            name: (REPORTS_DIR / name).exists()
            for name in ("comparison.md", "query_demo.md")
        },
    }


def chunk_index_path(strategy: str) -> Path:
    if strategy not in {"fixed", "structural"}:
        raise ValueError("unknown strategy")
    return DATA_DIR / f"index_{strategy}.sqlite"


def chunks_payload(
    strategy: str,
    query: str,
    source: str,
    content_type: str,
    problems_only: bool,
    limit: int,
    offset: int,
) -> dict[str, object]:
    path = chunk_index_path(strategy)
    result: dict[str, object] = {
        "strategy": strategy,
        "items": [],
        "total": 0,
        "sources": [],
        "types": [],
        "missing": not path.exists(),
    }
    if not path.exists():
        return result
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    try:
        conditions = ["strategy = ?"]
        params: list[object] = [strategy]
        if source:
            conditions.append("source = ?")
            params.append(source)
        if content_type:
            conditions.append("content_type = ?")
            params.append(content_type)
        if query:
            conditions.append("content LIKE ?")
            params.append(f"%{query}%")
        if problems_only:
            conditions.append("reasons != '[]'")
        where = " AND ".join(conditions)
        total = connection.execute(
            f"SELECT count(*) FROM chunks WHERE {where}", params
        ).fetchone()[0]
        rows = connection.execute(
            f"""
            SELECT chunk_id, strategy, source, title, section, content_type,
                   chunk_index, char_start, char_end, char_count, token_count,
                   reasons, substr(content, 1, 360) AS preview
            FROM chunks
            WHERE {where}
            ORDER BY source, chunk_index
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()
        result["items"] = [
            {
                **dict(row),
                "reasons": json.loads(row["reasons"] or "[]"),
            }
            for row in rows
        ]
        result["total"] = total
        result["sources"] = [
            row[0]
            for row in connection.execute(
                "SELECT DISTINCT source FROM chunks WHERE strategy = ? ORDER BY source",
                (strategy,),
            ).fetchall()
        ]
        result["types"] = [
            row[0]
            for row in connection.execute(
                "SELECT DISTINCT content_type FROM chunks WHERE strategy = ? ORDER BY content_type",
                (strategy,),
            ).fetchall()
        ]
    finally:
        connection.close()
    return result


def chunk_detail(strategy: str, chunk_id: str) -> dict[str, object] | None:
    path = chunk_index_path(strategy)
    if not path.exists():
        return None
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    try:
        row = connection.execute(
            """
            SELECT chunk_id, strategy, source, title, section, content_type,
                   chunk_index, char_start, char_end, char_count, token_count,
                   reasons, content
            FROM chunks WHERE strategy = ? AND chunk_id = ?
            """,
            (strategy, chunk_id),
        ).fetchone()
        if row is None:
            return None
        return {**dict(row), "reasons": json.loads(row["reasons"] or "[]")}
    finally:
        connection.close()


def reset_artifacts() -> bool:
    with _build_lock:
        if _build_state["running"]:
            return False
        for path in RESET_FILES:
            if path.exists():
                path.unlink()
        _build_state.update(
            {
                "running": False,
                "logs": "",
                "exitCode": None,
                "startedAt": None,
                "finishedAt": None,
                "error": "",
            }
        )
        return True


def append_log(line: str) -> None:
    with _build_lock:
        _build_state["logs"] = str(_build_state["logs"]) + line


def run_build() -> None:
    started = datetime.now(timezone.utc)
    with _build_lock:
        _build_state.update(
            {
                "running": True,
                "logs": "Запуск пайплайна...\n",
                "exitCode": None,
                "startedAt": started.isoformat(),
                "finishedAt": None,
                "error": "",
            }
        )

    env = os.environ.copy()
    env.update(
        {
            "PYTHONUNBUFFERED": "1",
            "PYTHONIOENCODING": "utf-8",
            "RAG_PROGRESS": "0",
            "TOKENIZERS_PARALLELISM": "false",
        }
    )
    try:
        process = subprocess.Popen(
            [sys.executable, "-u", "-m", "src.pipeline"],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=env,
        )
        assert process.stdout is not None
        for line in process.stdout:
            append_log(line.replace("\r", "\n"))
        code = process.wait()
        with _build_lock:
            _build_state.update(
                {
                    "running": False,
                    "exitCode": code,
                    "finishedAt": datetime.now(timezone.utc).isoformat(),
                }
            )
            if code == 0:
                _build_state["logs"] = str(_build_state["logs"]) + "\nГотово.\n"
    except Exception as exc:  # pragma: no cover - защита фонового процесса
        with _build_lock:
            _build_state.update(
                {
                    "running": False,
                    "exitCode": -1,
                    "finishedAt": datetime.now(timezone.utc).isoformat(),
                    "error": str(exc),
                }
            )


class Handler(BaseHTTPRequestHandler):
    server_version = "Day21Index/1.0"

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self.send_file(WEB_DIR / "index.html", "text/html; charset=utf-8")
        elif parsed.path == "/api/state":
            self.send_json(current_state())
        elif parsed.path == "/api/build":
            with _build_lock:
                self.send_json(dict(_build_state))
        elif parsed.path == "/api/report":
            name = parse_qs(parsed.query).get("name", [""])[0]
            self.send_report(name)
        elif parsed.path == "/api/chunks":
            self.send_chunks(parsed.query)
        elif parsed.path == "/api/chunk":
            self.send_chunk(parsed.query)
        elif parsed.path == "/healthz":
            self.send_json({"status": "ok"})
        else:
            self.send_error(HTTPStatus.NOT_FOUND, "not found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/build":
            with _build_lock:
                running = bool(_build_state["running"])
            if running:
                self.send_json({"running": True, "message": "Сборка уже идёт"}, HTTPStatus.CONFLICT)
                return
            threading.Thread(target=run_build, daemon=True).start()
            self.send_json({"running": True})
            return
        if parsed.path == "/api/reset":
            if not reset_artifacts():
                self.send_json(
                    {"error": "Нельзя очистить, пока идёт сборка"},
                    HTTPStatus.CONFLICT,
                )
                return
            self.send_json({"status": "ok"})
            return
        self.send_error(HTTPStatus.NOT_FOUND, "not found")

    def send_chunks(self, query_string: str) -> None:
        params = parse_qs(query_string)
        strategy = params.get("strategy", ["structural"])[0]
        if strategy not in {"fixed", "structural"}:
            self.send_json({"error": "unknown strategy"}, HTTPStatus.BAD_REQUEST)
            return
        try:
            limit = max(1, min(int(params.get("limit", ["60"])[0]), 200))
            offset = max(0, int(params.get("offset", ["0"])[0]))
        except ValueError:
            self.send_json({"error": "invalid limit/offset"}, HTTPStatus.BAD_REQUEST)
            return
        problems = params.get("problems", ["0"])[0].lower() in {"1", "true", "on"}
        payload = chunks_payload(
            strategy=strategy,
            query=params.get("q", [""])[0].strip(),
            source=params.get("source", [""])[0],
            content_type=params.get("type", [""])[0],
            problems_only=problems,
            limit=limit,
            offset=offset,
        )
        self.send_json(payload)

    def send_chunk(self, query_string: str) -> None:
        params = parse_qs(query_string)
        strategy = params.get("strategy", ["structural"])[0]
        chunk_id = params.get("id", [""])[0]
        if strategy not in {"fixed", "structural"} or not chunk_id:
            self.send_json({"error": "strategy and id are required"}, HTTPStatus.BAD_REQUEST)
            return
        detail = chunk_detail(strategy, chunk_id)
        if detail is None:
            self.send_json({"error": "chunk not found"}, HTTPStatus.NOT_FOUND)
            return
        self.send_json(detail)

    def send_json(self, payload: object, status: HTTPStatus = HTTPStatus.OK) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_file(self, path: Path, content_type: str) -> None:
        if not path.exists():
            self.send_error(HTTPStatus.NOT_FOUND, "file not found")
            return
        data = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_report(self, name: str) -> None:
        if name not in BUILD_REPORTS:
            self.send_error(HTTPStatus.BAD_REQUEST, "report not allowed")
            return
        path = REPORTS_DIR / name
        if not path.exists():
            self.send_json({"error": "Отчёт ещё не создан"}, HTTPStatus.NOT_FOUND)
            return
        content = path.read_text(encoding="utf-8")
        self.send_json({"name": name, "content": content, "html": MARKDOWN.render(content)})

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"{self.address_string()} - {fmt % args}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Веб-интерфейс индексации Day 21")
    parser.add_argument("--port", type=int, default=int(os.getenv("PORT", "8091")))
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Day 21 UI: http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
