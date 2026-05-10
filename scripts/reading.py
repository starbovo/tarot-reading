#!/usr/bin/env python3
"""One-shot: ensure server running + draw cards + save pending entry.

Usage: python reading.py "question" [spread]

Returns JSON: {entry_id, retrospect_date, spread, cards}
Dashboard immediately shows cards with flip animation + loading pulse.
"""
import json, os, subprocess, sys, time, urllib.request

SERVER = "http://localhost:8899"
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SERVER_PY = os.path.join(os.path.dirname(SCRIPT_DIR), "server.py")


def ensure_server():
    try:
        urllib.request.urlopen(f"{SERVER}/api/health", timeout=2)
    except Exception:
        subprocess.Popen(
            [sys.executable, SERVER_PY],
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        for _ in range(20):  # wait up to 4s
            time.sleep(0.2)
            try:
                urllib.request.urlopen(f"{SERVER}/api/health", timeout=1)
                break
            except Exception:
                pass


def reading(question: str, spread: str = "three"):
    ensure_server()
    payload = json.dumps({
        "question": question,
        "spread": spread,
    }, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        f"{SERVER}/api/reading",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    resp = json.loads(urllib.request.urlopen(req).read())
    return resp


if __name__ == "__main__":
    q = sys.argv[1] if len(sys.argv) > 1 else input("Question: ")
    s = sys.argv[2] if len(sys.argv) > 2 else "three"
    result = reading(q, s)
    print(json.dumps(result, ensure_ascii=False, indent=2))
