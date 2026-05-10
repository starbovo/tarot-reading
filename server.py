#!/usr/bin/env python3
"""Tarot skill local server — HTTP API + dashboard host.

Start once, then visit http://localhost:8899 for the persistent dashboard.
Claude calls the API; dashboard auto-updates via Web Worker polling.
"""
import json
import os
import queue
import sys
import threading
import urllib.parse
from datetime import datetime
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path

# ── Path setup ──────────────────────────────────────────────
SKILL_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
ASSETS_DIR = SKILL_DIR / "assets" / "cards"
DASHBOARD_FILE = SKILL_DIR / "dashboard" / "index.html"

sys.path.insert(0, str(SCRIPTS_DIR))
from draw import draw
from journal import save_entry, retrospect_entry, update_interpretation, delete_entry, _load_index

PORT = int(os.environ.get("TAROT_PORT", "8899"))
HOST = "127.0.0.1"
IDLE_TIMEOUT = 1800  # 30 min — auto-shutdown if no requests

# ── SSE client registry ────────────────────────────────────
_sse_lock = threading.Lock()
_sse_clients: list[queue.Queue] = []


def _sse_register(q: queue.Queue):
    with _sse_lock:
        _sse_clients.append(q)


def _sse_unregister(q: queue.Queue):
    with _sse_lock:
        if q in _sse_clients:
            _sse_clients.remove(q)


def _sse_notify(event_type: str, data: dict):
    """Push event to all connected SSE clients."""
    payload = f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
    dead = []
    with _sse_lock:
        for q in _sse_clients:
            try:
                q.put_nowait(payload)
            except queue.Full:
                dead.append(q)
        for q in dead:
            _sse_clients.remove(q)


class TarotHandler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {args[0]}")

    # ── routing ──────────────────────────────────────────────

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path

        if path == "/" or path == "/index.html":
            return self._serve_dashboard()
        if path == "/worker.js":
            return self._serve_worker()
        if path == "/api/health":
            return self._json({"status": "ok", "port": PORT})
        if path == "/api/events":
            return self._sse_stream()
        if path == "/api/journal":
            return self._list_journal()
        if path.startswith("/api/journal/"):
            entry_id = path.split("/api/journal/")[1]
            return self._get_journal_entry(entry_id)
        if path.startswith("/assets/cards/"):
            return self._serve_card_image(path)
        return self._error(404, "Not found")

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        body = self._read_body()

        if path == "/api/draw":
            return self._draw_cards(body)
        if path == "/api/reading":
            return self._draw_and_save(body)
        if path == "/api/journal":
            return self._save_journal(body)
        return self._error(404, "Not found")

    def do_DELETE(self):
        path = urllib.parse.urlparse(self.path).path
        if path.startswith("/api/journal/"):
            entry_id = path.split("/api/journal/")[1]
            try:
                result = delete_entry(entry_id)
                self._json(result)
            except ValueError as e:
                self._error(404, str(e))
            return
        return self._error(404, "Not found")

    def do_PUT(self):
        path = urllib.parse.urlparse(self.path).path
        body = self._read_body()

        if path.startswith("/api/journal/") and path.endswith("/retrospect"):
            entry_id = path.split("/api/journal/")[1].split("/retrospect")[0]
            return self._retrospect_entry(entry_id, body)
        if path.startswith("/api/journal/"):
            entry_id = path.split("/api/journal/")[1]
            return self._update_interpretation(entry_id, body)
        return self._error(404, "Not found")

    # ── SSE ──────────────────────────────────────────────────

    def _sse_stream(self):
        """Keep connection open, push events via queue when journal changes."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "keep-alive")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()

        q = queue.Queue(maxsize=32)
        _sse_register(q)
        try:
            # Send initial heartbeat
            self.wfile.write(": connected\n\n".encode())
            self.wfile.flush()
            while True:
                try:
                    msg = q.get(timeout=15)
                    self.wfile.write(msg.encode())
                    self.wfile.flush()
                except queue.Empty:
                    # Keepalive comment
                    self.wfile.write(": ping\n\n".encode())
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            _sse_unregister(q)

    # ── GET handlers ─────────────────────────────────────────

    def _serve_dashboard(self):
        if not DASHBOARD_FILE.exists():
            return self._error(500, "Dashboard not found")
        html = DASHBOARD_FILE.read_text(encoding="utf-8")
        self._respond(200, html, "text/html; charset=utf-8")

    def _list_journal(self):
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        limit = int(qs.get("limit", [0])[0]) or 0
        offset = int(qs.get("offset", [0])[0]) or 0
        entries = _load_index()
        if limit > 0:
            entries = entries[offset:offset + limit]
        self._json([self._normalize_entry(e) for e in entries])

    def _get_journal_entry(self, entry_id: str):
        entries = _load_index()
        for e in entries:
            if e["id"] == entry_id:
                return self._json(self._normalize_entry(e))
        self._error(404, f"Entry {entry_id} not found")

    def _serve_worker(self):
        worker_file = SKILL_DIR / "dashboard" / "worker.js"
        if not worker_file.exists():
            return self._error(404, "Worker not found")
        js = worker_file.read_text(encoding="utf-8")
        self._respond(200, js, "application/javascript; charset=utf-8")

    def _serve_card_image(self, path: str):
        filename = Path(path).name
        filepath = ASSETS_DIR / filename
        if not filepath.exists():
            return self._error(404, f"Card image {filename} not found")
        data = filepath.read_bytes()
        self._respond(200, data, "image/jpeg")

    # ── POST handlers ────────────────────────────────────────

    def _draw_and_save(self, body: dict):
        question = body.get("question", "")
        spread = body.get("spread", "three")
        reversed_flag = body.get("reversed", True)
        if isinstance(reversed_flag, str):
            reversed_flag = reversed_flag.lower() != "noreverse"
        try:
            result = draw(spread, reversed_flag)
        except Exception as e:
            return self._error(400, str(e))
        try:
            entry = save_entry(question, spread, result["cards"], "")
            entry_full = self._normalize_entry(entry)
            # Notify SSE clients
            _sse_notify("new_reading", {"entry": entry_full})
            self._json({
                "entry_id": entry["id"],
                "retrospect_date": entry["retrospect_date"],
                "spread": result["spread"],
                "cards": result["cards"],
            })
        except Exception as e:
            self._error(500, str(e))

    def _draw_cards(self, body: dict):
        spread = body.get("spread", "three")
        reversed_flag = body.get("reversed", True)
        if isinstance(reversed_flag, str):
            reversed_flag = reversed_flag.lower() != "noreverse"
        try:
            result = draw(spread, reversed_flag)
            self._json(result)
        except Exception as e:
            self._error(400, str(e))

    def _save_journal(self, body: dict):
        question = body.get("question", "")
        spread = body.get("spread", "three")
        cards = body.get("cards", [])
        interpretation = body.get("interpretation", "")
        if not question:
            return self._error(400, "Missing 'question' field")
        if not cards:
            return self._error(400, "Missing 'cards' field")
        try:
            entry = save_entry(question, spread, cards, interpretation)
            entry_full = self._normalize_entry(entry)
            _sse_notify("new_reading", {"entry": entry_full})
            self._json({"saved": True, "id": entry["id"],
                        "retrospect_date": entry["retrospect_date"]})
        except Exception as e:
            self._error(500, str(e))

    # ── PUT handlers ─────────────────────────────────────────

    def _update_interpretation(self, entry_id: str, body: dict):
        interpretation = body.get("interpretation", "")
        if not interpretation:
            return self._error(400, "Missing 'interpretation' field")
        try:
            entry = update_interpretation(entry_id, interpretation)
            _sse_notify("interpretation_ready", {
                "entry_id": entry_id,
                "interpretation": interpretation,
            })
            self._json({"updated": True, "id": entry_id})
        except ValueError as e:
            self._error(404, str(e))
        except Exception as e:
            self._error(500, str(e))

    def _retrospect_entry(self, entry_id: str, body: dict):
        note = body.get("note", "")
        if not note:
            return self._error(400, "Missing 'note' field")
        entries = _load_index()
        for i, e in enumerate(entries):
            if e["id"] == entry_id:
                try:
                    result = retrospect_entry(i, note)
                    self._json({"retrospected": True, "id": result["id"]})
                    return
                except Exception as ex:
                    self._error(500, str(ex))
                    return
        self._error(404, f"Entry {entry_id} not found")

    # ── helpers ──────────────────────────────────────────────

    def _normalize_entry(self, entry: dict) -> dict:
        for c in entry.get("cards", []):
            img = c.get("image", "")
            if img.startswith("~") or img.startswith("/home/"):
                filename = Path(img).name
                c["image"] = f"/assets/cards/{filename}"
        return entry

    def _read_body(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {}

    def _json(self, data):
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self._respond(200, body, "application/json; charset=utf-8")

    def _respond(self, code: int, body, content_type: str):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", len(body))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.end_headers()
        self.wfile.write(body)

    def _error(self, code: int, message: str):
        self._json({"error": True, "status": code, "message": message})


def main():
    import time

    from journal import JOURNAL_DIR
    JOURNAL_DIR.mkdir(parents=True, exist_ok=True)

    server = ThreadingHTTPServer((HOST, PORT), TarotHandler)
    print(f"Tarot server running at http://{HOST}:{PORT}")
    print(f"Dashboard: http://{HOST}:{PORT}")
    print(f"Idle timeout: {IDLE_TIMEOUT}s ({IDLE_TIMEOUT//60}min)")
    print("Press Ctrl+C to stop.")

    # Idle shutdown timer
    last_request = [time.time()]
    original_handler = server.RequestHandlerClass

    class TimedHandler(original_handler):
        def handle_one_request(self):
            last_request[0] = time.time()
            return super().handle_one_request()

    server.RequestHandlerClass = TimedHandler

    def idle_check():
        while True:
            time.sleep(60)
            if time.time() - last_request[0] > IDLE_TIMEOUT:
                print(f"\nIdle timeout reached. Shutting down.")
                server.shutdown()
                return

    threading.Thread(target=idle_check, daemon=True).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
        server.server_close()


if __name__ == "__main__":
    main()
