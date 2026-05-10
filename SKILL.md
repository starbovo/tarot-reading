---
name: tarot-reading
description: Perform tarot card readings with true randomness (SystemRandom), decision journaling with retrospective tracking, and a live-updating dashboard with card flip animations and typing effects. Use this skill whenever the user mentions tarot, 塔罗, 占卜, 抽牌, 牌阵, fortune telling, or wants guidance for a decision. Supports single-card, three-card, and Celtic Cross spreads.
---

# Tarot Reading

True-random tarot with animated dashboard. Cards use OS entropy (`random.SystemRandom`).

**One-shot script:** `scripts/reading.py` (ensure server + draw + save pending)
**Update:** `PUT /api/journal/<id>` → dashboard types out interpretation
**Meanings:** `references/cards.md`
**Dashboard:** http://localhost:8899

## User onboarding (first contact)

---

欢迎使用塔罗技能。

**牌阵：** 单张（快速反思）| 三张（过去/现在/未来，最推荐）| 凯尔特十字（10张，深度剖析）

---

## Spread types

| Spread | Cards | Best for |
|--------|-------|----------|
| single | 1 | Quick guidance |
| three | 3 | Decision context |
| celtic-cross | 10 | Major crossroads |

## Workflow (3 steps)

### Step 1: Draw + save pending (ONE bash call)

```bash
PYTHONIOENCODING=utf-8 python ~/.claude/skills/tarot-reading/scripts/reading.py "用户的问题" three
```

This single command: checks server health → starts server if needed → draws cards → saves pending entry with empty interpretation → returns JSON with `entry_id` + `cards`.

Dashboard immediately shows card flip animation + loading pulse.

Tell user: "牌已抽好 → http://localhost:8899"

### Step 2: Look up card meanings

Grep `references/cards.md` for each drawn card.

### Step 3: Interpret + update (ONE bash call via stdin)

```bash
PYTHONIOENCODING=utf-8 python ~/.claude/skills/tarot-reading/scripts/update.py <entry_id> << 'ENDOFTAROT'
markdown interpretation here...
ENDOFTAROT
```

Dashboard detects update → typing effect replaces loading pulse.

Tell user: "解读已生成 → http://localhost:8899"

## Journal commands (CLI fallback)

| Command | What it does |
|---------|-------------|
| `python scripts/journal.py list` | List entries |
| `python scripts/journal.py retrospect <index>` | Add retrospective note |
| `python scripts/journal.py export` | Static HTML (legacy) |

## Retrospective

Dashboard highlights overdue entries in yellow. To mark retrospected:

```bash
curl -X PUT localhost:8899/api/journal/<id>/retrospect -H "Content-Type: application/json" -d '{"note":"what actually happened"}'
```

## Learner Mode

Same 3-step flow but after Step 1, show card names in terminal first: "你抽到了 X, Y, Z——先试着感受一下？" Wait for user's reading, then write combined interpretation.

## Important notes

- **True randomness:** `random.SystemRandom` (OS entropy)
- **Tarot is reflective, not predictive**
- **Never scare the user:** Death = transformation, Tower = necessary collapse
- **Terminal = minimal:** dashboard IS the reading. Confirm briefly, never repeat interpretation in chat.
