#!/usr/bin/env python3
"""Tarot decision journal — save readings, review, export with card visuals."""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import markdown

JOURNAL_DIR = Path(os.environ.get("HOME", "")) / ".claude" / "tarot-journal"
JOURNAL_MD = JOURNAL_DIR / "journal.md"
EXPORTS_DIR = JOURNAL_DIR / "exports"


def _run_draw(spread: str, reversed_flag: str = "yes") -> dict:
    script = Path(__file__).parent / "draw.py"
    result = subprocess.run(
        [sys.executable, str(script), spread, reversed_flag],
        capture_output=True, text=True, encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )
    return json.loads(result.stdout)


def save(question: str, spread: str = "three", reversed_flag: str = "yes", cards_json: str = None, interpretation: str = None) -> dict:
    """Draw cards and save a journal entry. If cards_json is provided, use those cards instead of drawing."""
    if cards_json:
        data = json.loads(cards_json)
    else:
        data = _run_draw(spread, reversed_flag)
    return _save_entry(question, spread, data, interpretation or "")


def save_entry(question: str, spread: str, cards: list, interpretation: str = "") -> dict:
    """Save a journal entry with pre-drawn cards (for API use).

    Args:
        question: The user's question
        spread: Spread type name (single, three, celtic-cross)
        cards: List of card dicts from draw.draw()
        interpretation: Markdown interpretation text
    """
    data = {"spread": spread, "cards": cards}
    return _save_entry(question, spread, data, interpretation)


def _save_entry(question: str, spread: str, data: dict, interpretation: str) -> dict:
    """Internal: save a journal entry from drawn cards data."""
    now = datetime.now()
    entry_id = now.strftime("%Y%m%d-%H%M%S")
    slug = question[:40].replace(" ", "-").replace("？", "").replace("?", "")
    filename = f"{entry_id}-{slug}.md"

    # Retrospective date: 2 weeks
    retro_date = now + timedelta(days=14)

    entry = {
        "id": entry_id,
        "date": now.strftime("%Y-%m-%d %H:%M"),
        "question": question,
        "spread": spread,
        "cards": data["cards"],
        "interpretation": interpretation or "",
        "retrospect_date": retro_date.strftime("%Y-%m-%d"),
        "retrospected": False,
    }

    # Save individual entry
    JOURNAL_DIR.mkdir(parents=True, exist_ok=True)
    entry_path = JOURNAL_DIR / filename
    _write_entry_md(entry_path, entry)

    # Append to journal.md
    _append_journal(entry)

    # Save metadata JSON
    meta_path = JOURNAL_DIR / "index.json"
    index = _load_index()
    index.append(entry)
    meta_path.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({"saved": str(entry_path), "id": entry_id,
                      "retrospect_date": entry["retrospect_date"],
                      "cards": data["cards"]}, ensure_ascii=False, indent=2))
    return entry


def list_entries(limit: int = 10) -> list:
    """List recent journal entries."""
    index = _load_index()
    for i, e in enumerate(reversed(index[-limit:])):
        retro = "🔙" if e.get("retrospected") else f"📅 {e.get('retrospect_date', '?')}"
        print(f"[{len(index) - len(index[-limit:]) + i}] {e['date']} | {e['spread']} | {retro}")
        print(f"    Q: {e['question'][:80]}")
    return index


def retrospect(entry_index: int) -> dict:
    """Mark an entry for retrospective review (interactive mode)."""
    index = _load_index()
    if entry_index < 0 or entry_index >= len(index):
        print(f"Invalid index: {entry_index}. Valid range: 0-{len(index)-1}")
        return {}
    entry = index[entry_index]
    retro_note = input("What actually happened? (one line): ").strip()
    return _apply_retrospect(index, entry_index, entry, retro_note)


def retrospect_entry(entry_index: int, note: str) -> dict:
    """Mark an entry for retrospective review (non-interactive, for API use)."""
    index = _load_index()
    if entry_index < 0 or entry_index >= len(index):
        raise ValueError(f"Invalid index: {entry_index}")
    entry = index[entry_index]
    return _apply_retrospect(index, entry_index, entry, note.strip())


def delete_entry(entry_id: str) -> dict:
    """Delete a journal entry by ID."""
    index = _load_index()
    for i, e in enumerate(index):
        if e["id"] == entry_id:
            # Remove individual entry file
            for f in JOURNAL_DIR.glob("*.md"):
                if f.name != "journal.md" and entry_id in f.name:
                    f.unlink(missing_ok=True)
                    break
            index.pop(i)
            (JOURNAL_DIR / "index.json").write_text(
                json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Deleted: {entry_id}")
            return {"deleted": True, "id": entry_id}
    raise ValueError(f"Entry {entry_id} not found")


def update_interpretation(entry_id: str, interpretation: str) -> dict:
    """Update the interpretation text of an existing entry (for API use)."""
    index = _load_index()
    for i, e in enumerate(index):
        if e["id"] == entry_id:
            e["interpretation"] = interpretation
            (JOURNAL_DIR / "index.json").write_text(
                json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
            # Update individual entry file
            for f in JOURNAL_DIR.glob("*.md"):
                if f.name != "journal.md" and entry_id in f.name:
                    _write_entry_md(f, e)
                    break
            print(f"Interpretation updated: {entry_id}")
            return e
    raise ValueError(f"Entry {entry_id} not found")


def _apply_retrospect(index: list, entry_index: int, entry: dict, note: str) -> dict:
    entry["retrospected"] = True
    entry["retro_note"] = note
    entry["retrospected_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")

    index[entry_index] = entry
    (JOURNAL_DIR / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")

    for f in JOURNAL_DIR.glob("*.md"):
        if f.name != "journal.md" and entry["id"] in f.name:
            _write_entry_md(f, entry)
            break

    print(f"Retrospect saved: {note}")
    return entry


def export_html(output_path: str = None) -> str:
    """Generate a visual HTML journal with styled card representations."""
    index = _load_index()
    if not index:
        print("No journal entries to export.")
        return ""

    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if not output_path:
        output_path = str(EXPORTS_DIR / f"journal-{datetime.now().strftime('%Y%m%d')}.html")

    # Copy card images to export directory
    images_dir = Path(output_path).parent / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    assets_dir = Path(os.environ.get("HOME", "")) / ".claude" / "skills" / "tarot-reading" / "assets" / "cards"

    entries_html = ""
    for e in reversed(index):
        cards_html = ""
        for c in e["cards"]:
            orientation = "reversed" if c["is_reversed"] else "upright"
            # Copy card image to export
            img_filename = c.get("image", "").split("/")[-1] if c.get("image") else ""
            img_src = ""
            if img_filename:
                src_path = assets_dir / img_filename
                dst_path = images_dir / img_filename
                if src_path.exists():
                    import shutil
                    shutil.copy2(src_path, dst_path)
                    img_src = f"images/{img_filename}"

            cards_html += f"""
            <div class="card {orientation}">
              <div class="card-img-wrapper">
                <img src="{img_src}" alt="{c['card_name_cn']}" class="card-img {'rev' if c['is_reversed'] else ''}">
              </div>
              <div class="card-label">
                <div class="card-position-tag">{c['position_name']}</div>
                <div class="card-name-tag">{c['card_name_cn']}</div>
                <div class="card-orientation-tag">{c['orientation']}</div>
              </div>
            </div>"""

        retro_section = ""
        if e.get("retrospected"):
            retro_section = f"""
            <div class="retro-note">
              <strong>📝 回溯 ({e.get('retrospected_at', '')}):</strong> {e.get('retro_note', '')}
            </div>"""

        entries_html += f"""
        <div class="entry">
          <div class="entry-header">
            <span class="entry-date">{e['date']}</span>
            <span class="entry-spread">{e['spread']} card spread</span>
          </div>
          <div class="entry-question">Q: {e['question']}</div>
          <div class="cards-row">{cards_html}</div>
          <div class="interpretation">{markdown.markdown(e.get('interpretation', ''), extensions=['extra', 'sane_lists'])}</div>
          {retro_section}
        </div>
        <hr>"""

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Tarot Journal</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#0f0f1a;color:#e0d8c8;font-family:'Segoe UI',system-ui,sans-serif;padding:40px;max-width:1000px;margin:auto}}
h1{{text-align:center;font-size:2em;margin-bottom:30px;color:#c9a96e;letter-spacing:4px}}
.entry{{margin-bottom:24px}}
.entry-header{{display:flex;justify-content:space-between;color:#8a8;font-size:.85em;margin-bottom:6px}}
.entry-question{{font-size:1.1em;color:#f0e6d2;margin-bottom:16px;font-style:italic}}
.cards-row{{display:flex;gap:20px;flex-wrap:wrap;justify-content:center;margin:20px 0}}
.card{{width:180px;text-align:center}}
.card-img-wrapper{{background:#1a1040;border-radius:8px;padding:6px;box-shadow:0 4px 20px rgba(0,0,0,0.5)}}
.card-img{{width:100%;border-radius:4px;display:block}}
.card-img.rev{{transform:rotate(180deg)}}
.card-label{{margin-top:8px}}
.card-position-tag{{font-size:.75em;color:#c9a96e;text-transform:uppercase;letter-spacing:2px}}
.card-name-tag{{font-size:.85em;color:#f0e6d2;margin:2px 0}}
.card-orientation-tag{{font-size:.7em;color:#c09060}}
.card.reversed .card-img-wrapper{{background:#2a1030}}
.interpretation{{background:#1a1a2e;border-left:3px solid #c9a96e;padding:16px 20px;margin-top:16px;border-radius:4px;font-size:.95em;line-height:1.7;color:#d0c8b8}}
.interpretation h2{{color:#c9a96e;font-size:1.15em;margin:16px 0 8px;border-bottom:1px solid #2a2a3a;padding-bottom:4px}}
.interpretation h3{{color:#b0a0d0;font-size:1.05em;margin:12px 0 6px}}
.interpretation strong{{color:#f0e0b0;font-weight:600}}
.interpretation p{{margin:8px 0}}
.interpretation ul,.interpretation ol{{margin:8px 0;padding-left:20px}}
.interpretation li{{margin:4px 0}}
.interpretation hr{{border:none;border-top:1px solid #2a2a3a;margin:16px 0}}
.retro-note{{background:#1a2a10;border-left:3px solid #6a8;padding:10px 14px;margin-top:12px;border-radius:4px;font-size:.9em;color:#b8d8b0}}
hr{{border:none;border-top:1px solid #2a2a3a;margin:24px 0}}
</style></head>
<body>
<h1>TAROT JOURNAL</h1>
<div class="entries">{entries_html}</div>
<p style="text-align:center;color:#666;margin-top:40px;font-size:.8em">
  Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} · {len(index)} readings
</p>
</body></html>"""

    Path(output_path).write_text(html, encoding="utf-8")
    print(f"Exported: {output_path}")
    return output_path


# ── helpers ─────────────────────────────────────────────

def _load_index() -> list:
    meta_path = JOURNAL_DIR / "index.json"
    if meta_path.exists():
        return json.loads(meta_path.read_text(encoding="utf-8"))
    return []


def _write_entry_md(path: Path, entry: dict):
    lines = [
        f"# Tarot Reading — {entry['date']}",
        f"",
        f"**Question:** {entry['question']}",
        f"**Spread:** {entry['spread']}",
        f"**Retrospect date:** {entry['retrospect_date']}",
        f"",
        "## Cards Drawn",
        "",
    ]
    for c in entry["cards"]:
        rev = " (逆位) ⬇" if c["is_reversed"] else " (正位) ⬆"
        lines.append(f"### {c['position_name']} — {c['card_name_cn']}{rev}")
        lines.append(f"*{c.get('position_desc', '')}*")
        lines.append("")
        lines.append("**Interpretation:** _[to be filled]_")
        lines.append("")

    if entry.get("retrospected"):
        lines.append("## Retrospective")
        lines.append(f"*{entry.get('retrospected_at', '')}*")
        lines.append(f"> {entry.get('retro_note', '')}")

    path.write_text("\n".join(lines), encoding="utf-8")


def _append_journal(entry: dict):
    JOURNAL_MD.parent.mkdir(parents=True, exist_ok=True)
    with open(JOURNAL_MD, "a", encoding="utf-8") as f:
        f.write(f"\n## {entry['date']} — {entry['question'][:60]}\n\n")
        for c in entry["cards"]:
            rev = "⬇ 逆位" if c["is_reversed"] else "⬆ 正位"
            f.write(f"- **{c['position_name']}:** {c['card_name_cn']} {rev}\n")
        f.write(f"\n📅 回溯日期: {entry['retrospect_date']}\n")
        f.write("\n---\n")


# ── CLI ─────────────────────────────────────────────────

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"

    if cmd == "save":
        question = sys.argv[2] if len(sys.argv) > 2 else input("Question: ")
        spread = sys.argv[3] if len(sys.argv) > 3 else "three"
        rev = sys.argv[4] if len(sys.argv) > 4 else "yes"
        cards_json = sys.argv[5] if len(sys.argv) > 5 else None
        interpretation = sys.argv[6] if len(sys.argv) > 6 else None
        save(question, spread, rev, cards_json, interpretation)

    elif cmd == "list":
        limit = int(sys.argv[2]) if len(sys.argv) > 2 else 10
        list_entries(limit)

    elif cmd == "retrospect":
        idx = int(sys.argv[2]) if len(sys.argv) > 2 else None
        if idx is None:
            list_entries(20)
            idx = int(input("Entry index to retrospect: "))
        retrospect(idx)

    elif cmd == "export":
        out = sys.argv[2] if len(sys.argv) > 2 else None
        export_html(out)

    else:
        print("Usage: journal.py [save|list|retrospect|export] [args]")
