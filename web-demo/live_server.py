"""Serve the local interface and run the checked-in FT launcher."""

import argparse
import fcntl
import json
import os
import subprocess
import sys
import tempfile
import threading
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import monotonic
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "results" / "output" / "output_web.json"
WORK = ROOT / "work"
GROUPS = {name: ROOT / "data" / name for name in ("input", "train")}
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/web-demo/dialog-motion.css": ("web-demo/dialog-motion.css", "text/css; charset=utf-8"),
    "/web-demo/styles.css": ("web-demo/styles.css", "text/css; charset=utf-8"),
    "/web-demo/README.md": ("web-demo/README.md", "text/plain; charset=utf-8"),
    "/results/rust-scheduler/benchmark.md": (
        "results/rust-scheduler/benchmark.md", "text/plain; charset=utf-8"
    ),
    "/results/rust-scheduler/comparison.csv": (
        "results/rust-scheduler/comparison.csv", "text/csv; charset=utf-8"
    ),
}
STATIC.update({
    f"/web-demo/{name}.js": (f"web-demo/{name}.js", "text/javascript; charset=utf-8")
    for name in ("i18n", "catalog", "model", "viewer", "dialog-motion", "app", "pipeline", "benchmark")
})


class RunError(Exception):
    def __init__(self, code, detail=None):
        super().__init__(code)
        self.code = code
        self.detail = detail


def sample(group, name):
    if (
        not isinstance(group, str) or group not in GROUPS or not isinstance(name, str)
        or not name.endswith(".json") or Path(name).name != name or "\0" in name
    ):
        raise RunError("invalid-sample")
    base = GROUPS[group]
    path = base / name
    if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(ROOT):
        raise RunError("invalid-sample")
    return path


def load_blocks(folder, data, metrics):
    from tiling import emit, read_tile

    blocks = []
    candidates = {candidate["k"]: candidate for candidate in metrics["candidates"]}
    for k in (1, 2, 3):
        candidate = candidates[k]
        if "error" in candidate:
            blocks.append({"k": k, "error": candidate["error"]})
            continue
        feasible = json.loads((folder / f"job-{k}" / "feasible.json").read_bytes())
        tile = read_tile(data, k, feasible["solution"])
        if abs(tile.width - candidate["width"]) > 1e-6:
            raise RunError("invalid-output")
        blocks.append({
            "k": k, "length": tile.width, "height": float(tile.Y.max()),
            "lengthPerSet": candidate["width_per_set"], "layout": emit([(tile, 0)]),
        })
    return blocks


def run_ft(path):
    WORK.mkdir(exist_ok=True)
    with (WORK / "web-run.lock").open("a") as lease:
        try:
            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RunError("busy") from error

        # Snapshot the selected input and keep solver diagnostics out of the output directory.
        with tempfile.TemporaryDirectory(prefix="web-ft-", dir=WORK) as temporary:
            staging = Path(temporary)
            raw_input = path.read_bytes()
            source = staging / path.name
            source.write_bytes(raw_input)
            folder = staging / "run"
            execution = subprocess.run(
                ["bash", "run-f-threads.sh", source, folder, "--workers", "3",
                 "--seed", "2026", "--soft", "115", "--hard", "120"],
                cwd=ROOT, capture_output=True, text=True, errors="replace",
                start_new_session=True,
            )
            if execution.returncode:
                diagnostic = execution.stderr.strip() or execution.stdout.strip()
                raise RunError("solver-failed", diagnostic[-1800:] or None)
            if (folder / "fallback.json").exists():
                raise RunError("timeout")

            result = folder / "result.json"
            raw_result = result.read_bytes()
            layout = json.loads(raw_result)
            metrics = json.loads((folder / "metrics.json").read_bytes())
            if len({piece["set_id"] for piece in layout["placements"]}) != metrics["n"]:
                raise RunError("invalid-output")
            blocks = load_blocks(folder, json.loads(raw_input), metrics)

            payload = {
                "input": raw_input.decode("utf-8"),
                "output": raw_result.decode("utf-8"),
                "path": OUTPUT.relative_to(ROOT).as_posix(),
                "blocks": blocks,
                "metrics": {
                    key: metrics[key] for key in ("n", "seconds", "gap", "selected_k", "length")
                },
            }
            OUTPUT.parent.mkdir(parents=True, exist_ok=True)
            os.replace(result, OUTPUT)
            return payload


class Runs:
    def __init__(self, pool):
        self.pool = pool
        self.lock = threading.Lock()
        self.job = None
        self.selection = None
        self.started = None
        self.finished = None

    def start(self, group, name):
        with self.lock:
            if self.job and not self.job.done():
                raise RunError("busy")
            path = sample(group, name)
            self.selection = {"group": group, "name": name}
            self.started = monotonic()
            self.finished = None
            self.job = self.pool.submit(self.execute, path)

    def execute(self, path):
        try:
            return run_ft(path)
        finally:
            self.finished = monotonic()

    def status(self):
        with self.lock:
            if self.job is None:
                return {"state": "idle"}
            done = self.job.done()
            response = {
                "selection": self.selection,
                "elapsed": (self.finished if done else monotonic()) - self.started,
                "state": "running",
            }
            if done:
                try:
                    response.update(state="done", result=self.job.result())
                except RunError as error:
                    response.update(state="error", code=error.code, detail=error.detail)
                except (OSError, ValueError, KeyError, TypeError, ImportError) as error:
                    response.update(state="error", code="invalid-output", detail=str(error))
            return response


class Server(ThreadingHTTPServer):
    def __init__(self, port, runs):
        super().__init__(("127.0.0.1", port), Handler)
        self.runs = runs


class Handler(BaseHTTPRequestHandler):
    def valid_host(self):
        return self.headers.get("Host") in {
            f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"
        }

    def send_bytes(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def send_json(self, status, data):
        body = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
        self.send_bytes(status, body, "application/json; charset=utf-8")

    def do_GET(self):
        if not self.valid_host():
            self.send_json(403, {"code": "invalid-request"})
            return
        url = urlsplit(self.path)
        query = parse_qs(url.query)
        group = query.get("group", [""])[0]
        try:
            if url.path == "/api/status":
                self.send_json(200, self.server.runs.status())
            elif url.path == "/api/samples" and group in GROUPS:
                base = GROUPS[group]
                names = [
                    path.name for path in base.glob("*.json")
                    if path.is_file() and not path.is_symlink()
                ]
                self.send_json(200, sorted(names))
            elif url.path == "/api/input":
                path = sample(group, query.get("name", [""])[0])
                self.send_json(200, {"input": path.read_text(encoding="utf-8")})
            elif url.path in STATIC:
                name, content_type = STATIC[url.path]
                self.send_bytes(200, (ROOT / name).read_bytes(), content_type)
            else:
                self.send_json(404, {"code": "not-found"})
        except RunError as error:
            self.send_json(404, {"code": error.code})
        except (OSError, UnicodeError):
            self.send_json(404, {"code": "not-found"})

    def do_POST(self):
        origin = self.headers.get("Origin")
        if (
            not self.valid_host() or self.path != "/api/run"
            or self.headers.get_content_type() != "application/json"
            or (origin and origin != f"http://{self.headers.get('Host')}")
        ):
            self.send_json(403, {"code": "invalid-request"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 2048:
                raise ValueError("request size")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("request shape")
            self.server.runs.start(payload.get("group"), payload.get("name"))
        except (ValueError, UnicodeError):
            self.send_json(400, {"code": "invalid-request"})
        except RunError as error:
            self.send_json(409 if error.code == "busy" else 400, {"code": error.code})
        else:
            self.send_json(202, {"state": "running"})

    def log_message(self, format, *args):
        if not args or not str(args[0]).startswith("GET /api/status "):
            super().log_message(format, *args)


def open_browser(url):
    try:
        webbrowser.open(url, new=2)
    except (OSError, webbrowser.Error):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    with ThreadPoolExecutor(max_workers=1) as pool:
        try:
            server = Server(args.port, Runs(pool))
        except OSError as error:
            print(f"Không khởi động được web: {error}", file=sys.stderr)
            return 1
        with server:
            url = f"http://127.0.0.1:{server.server_port}/"
            print(f"Sparrow Web: {url}", flush=True)
            if not args.no_browser:
                threading.Thread(target=open_browser, args=(url,), daemon=True).start()
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                if server.runs.job and not server.runs.job.done():
                    print("Đang đợi lượt FT hiện tại hoàn tất…", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
