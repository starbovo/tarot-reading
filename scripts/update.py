#!/usr/bin/env python3
"""Update interpretation for a reading entry.
Usage: python update.py <entry_id>

Reads interpretation from stdin, sends PUT to server.
"""
import json, sys, urllib.request

SERVER = "http://localhost:8899"

def update(entry_id: str, text: str):
    payload = json.dumps({"interpretation": text}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        f"{SERVER}/api/journal/{entry_id}",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="PUT",
    )
    resp = json.loads(urllib.request.urlopen(req).read())
    return resp


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python update.py <entry_id> < interpretation.md")
        sys.exit(1)
    entry_id = sys.argv[1]
    text = sys.stdin.read()
    result = update(entry_id, text)
    print(json.dumps(result, ensure_ascii=False))
