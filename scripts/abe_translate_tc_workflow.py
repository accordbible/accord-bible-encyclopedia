#!/usr/bin/env python3
"""
Resumable `run_workflow` script to translate all 16,911 Accord Bible Encyclopedia (ABE)
articles from English (AUTHORED) into scholarly Traditional Chinese (AUTHORED_TC)
inside scripts/abe_pipeline.sqlite.

Guarantees:
  - Strict standardization of all 2,753 ABT_EN -> ABT_TC biblical names from
    /home/eliran/dev/bible-names/v7_additional_features/name_categories.tsv
    (injected as a per-batch glossary + enforced on canonical headword_tc).
  - Preserves all 6 scholarly sections (including dual Book+Person parts).
  - Never translates Bible quotes from memory (key_verses are preserved and
    assembled verbatim from ABT-TC tc_translation.tsv in assemble_abe_tc.py).
  - Commits every batch immediately to AUTHORED_TC for 100% resumability.
"""

import csv
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

PIPELINE_DB = Path("/home/eliran/dev/biblematedata-data-custom/scripts/abe_pipeline.sqlite")
V7_CATEGORIES = Path("/home/eliran/dev/bible-names/v7_additional_features/name_categories.tsv")

BIBLE_BOOKS_TC = {
    "Genesis": "創世記", "Exodus": "出埃及記", "Leviticus": "利未記", "Numbers": "民數記",
    "Deuteronomy": "申命記", "Joshua": "約書亞記", "Judges": "士師記", "Ruth": "路得記",
    "1 Samuel": "撒母耳記上", "2 Samuel": "撒母耳記下", "1 Kings": "列王紀上", "2 Kings": "列王紀下",
    "1 Chronicles": "歷代志上", "2 Chronicles": "歷代志下", "Ezra": "以斯拉記", "Nehemiah": "尼希米記",
    "Esther": "以斯帖記", "Job": "約伯記", "Psalms": "詩篇", "Proverbs": "箴言",
    "Ecclesiastes": "傳道書", "Song of Solomon": "雅歌", "Isaiah": "以賽亞書", "Jeremiah": "耶利米書",
    "Lamentations": "耶利米哀歌", "Ezekiel": "以西結書", "Daniel": "但以理書", "Hosea": "何西阿書",
    "Joel": "約珥書", "Amos": "阿摩司書", "Obadiah": "俄巴底亞書", "Jonah": "約拿書",
    "Micah": "彌迦書", "Nahum": "那鴻書", "Habakkuk": "哈巴谷書", "Zephaniah": "西番雅書",
    "Haggai": "哈該書", "Zechariah": "撒迦利亞書", "Malachi": "瑪拉基書",
    "Matthew": "馬太福音", "Mark": "馬可福音", "Luke": "路加福音", "John": "約翰福音",
    "Acts": "使徒行傳", "Romans": "羅馬書", "1 Corinthians": "哥林多前書", "2 Corinthians": "哥林多後書",
    "Galatians": "加拉太書", "Ephesians": "以弗所書", "Philippians": "腓立比書", "Colossians": "歌羅西書",
    "1 Thessalonians": "帖撒羅尼迦前書", "2 Thessalonians": "帖撒羅尼迦後書",
    "1 Timothy": "提摩太前書", "2 Timothy": "提摩太後書", "Titus": "提多書", "Philemon": "腓利門書",
    "Hebrews": "希伯來書", "James": "雅各書", "1 Peter": "彼得前書", "2 Peter": "彼得後書",
    "1 John": "約翰一書", "2 John": "約翰二書", "3 John": "約翰三書", "Jude": "猶大書",
    "Revelation": "啟示錄",
}

TC_BATCH_SCHEMA = {
    "type": "object",
    "properties": {
        "articles": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "headword_tc": {"type": "string"},
                    "parts": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "tag": {"type": "string"},
                                "summary": {"type": "string"},
                                "etymology_linguistics": {"type": "string"},
                                "historical_context": {"type": "string"},
                                "canonical_theology": {"type": "string"},
                                "nuance_and_debates": {"type": "string"},
                                "christological_significance": {"type": "string"},
                            },
                            "required": [
                                "tag",
                                "summary",
                                "etymology_linguistics",
                                "historical_context",
                                "canonical_theology",
                                "nuance_and_debates",
                                "christological_significance",
                            ],
                        },
                    },
                },
                "required": ["id", "headword_tc", "parts"],
            },
        }
    },
    "required": ["articles"],
}


def load_v7_glossary():
    """Load exact ABT_EN -> ABT_TC map from name_categories.tsv."""
    g = {}
    with open(V7_CATEGORIES, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            en = (r.get("ABT_EN") or "").strip()
            tc = (r.get("ABT_TC") or "").strip()
            if en and tc and en not in g:
                g[en] = tc
    return g


def ensure_tc_table():
    conn = sqlite3.connect(str(PIPELINE_DB), timeout=30)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS AUTHORED_TC ("
        "id TEXT PRIMARY KEY, headword_en TEXT, headword_tc TEXT, "
        "article_tc_json TEXT, char_count INTEGER, source_wave TEXT, updated_at TEXT)"
    )
    conn.commit()
    conn.close()


def fetch_pending_tc(limit=4000):
    conn = sqlite3.connect(str(PIPELINE_DB), timeout=30)
    rows = conn.execute(
        "SELECT a.id, a.headword, a.tier, a.article_json "
        "FROM AUTHORED a "
        "WHERE a.id NOT IN (SELECT id FROM AUTHORED_TC) "
        "ORDER BY a.tier ASC, a.id ASC LIMIT ?",
        (int(limit),),
    ).fetchall()
    conn.close()
    return rows


def extract_batch_glossary(batch_rows, v7_map):
    """Find all v7 ABT_EN names appearing in the batch text so the translator uses exact ABT_TC."""
    blob = " ".join(r[1] + " " + r[3] for r in batch_rows)
    words = set(re.findall(r"[A-Za-z][A-Za-z'\-]+", blob))
    found = {}
    for w in words:
        if w in v7_map and len(w) >= 3:
            found[w] = v7_map[w]
    # Always include exact headwords of the batch
    for _, hw, _, _ in batch_rows:
        if hw in v7_map:
            found[hw] = v7_map[hw]
        elif hw in BIBLE_BOOKS_TC:
            found[hw] = BIBLE_BOOKS_TC[hw]
    # Keep glossary compact (up to 120 most relevant terms)
    if len(found) > 120:
        # prioritize exact headwords first
        prioritized = {}
        for _, hw, _, _ in batch_rows:
            if hw in found:
                prioritized[hw] = found[hw]
        for k, v in found.items():
            if len(prioritized) >= 120:
                break
            prioritized[k] = v
        found = prioritized
    return found


def build_translate_prompt(batch_rows, v7_map):
    items = []
    for aid, hw, tier, ajson in batch_rows:
        obj = json.loads(ajson)
        pinned_tc = v7_map.get(hw) or BIBLE_BOOKS_TC.get(hw) or ""
        clean_parts = []
        for p in obj.get("parts", []):
            c = p.get("content", {})
            clean_parts.append({
                "tag": p.get("tag", ""),
                "summary": c.get("summary", ""),
                "etymology_linguistics": c.get("etymology_linguistics", ""),
                "historical_context": c.get("historical_context", ""),
                "canonical_theology": c.get("canonical_theology", ""),
                "nuance_and_debates": c.get("nuance_and_debates", ""),
                "christological_significance": c.get("christological_significance", ""),
            })
        items.append({
            "id": aid,
            "headword_en": hw,
            "pinned_headword_tc": pinned_tc,
            "parts": clean_parts,
        })

    glossary = extract_batch_glossary(batch_rows, v7_map)
    return (
        "You are a senior Chinese biblical scholar translating the Accord Bible Encyclopedia (ABE) "
        "into idiomatic, publication-grade, scholarly Traditional Chinese (繁體中文 — 同心聖經百科全書).\n\n"
        "STRICT TRANSLATION RULES:\n"
        "1. FULL FAITHFULNESS & DEPTH: Translate every single sentence and scholarly nuance completely without "
        "abridging, summarizing, or omitting details. Preserve Hebrew/Greek words, transliterations, and technical "
        "terms cleanly (you may retain original Hebrew/Greek script or transliteration in parentheses where helpful).\n"
        "2. STANDARDIZED v7 NAMES (ABT_TC): Whenever a biblical person, place, divine name, or group appears in the "
        "V7_NAME_GLOSSARY below, you MUST use the EXACT Traditional Chinese spelling given in the glossary "
        "(e.g., LORD -> 上主). If `pinned_headword_tc` is non-empty, you MUST use it verbatim as `headword_tc`.\n"
        "3. SCRIPTURE REFERENCES: Adapt inline Bible book names to standard Traditional Chinese abbreviations/names "
        "(e.g., 創 12:1-3, 太 5:3, 羅 3:24), and never fabricate Bible quotes.\n"
        "4. Preserve exact `id` and each part's `tag` for ALL entries in the batch.\n\n"
        f"V7_NAME_GLOSSARY (ABT_EN -> ABT_TC):\n{json.dumps(glossary, ensure_ascii=False)}\n\n"
        f"ARTICLES TO TRANSLATE ({len(items)}):\n{json.dumps(items, ensure_ascii=False)}"
    )


def save_tc_batch(batch_rows, res_obj, v7_map, wave_name):
    id_to_hw = {r[0]: r[1] for r in batch_rows}
    articles = res_obj.get("articles", []) if isinstance(res_obj, dict) else []
    now_iso = datetime.now(timezone.utc).isoformat()
    saved = 0
    conn = sqlite3.connect(str(PIPELINE_DB), timeout=30)
    cur = conn.cursor()
    for art in articles:
        aid = (art.get("id") or "").strip()
        if aid not in id_to_hw:
            continue
        hw_en = id_to_hw[aid]
        # Enforce pinned v7 ABT_TC or Bible book name if present
        pinned = v7_map.get(hw_en) or BIBLE_BOOKS_TC.get(hw_en)
        hw_tc = pinned if pinned else (art.get("headword_tc") or "").strip()
        parts = art.get("parts", [])
        if not hw_tc or not parts or not (parts[0].get("summary") or "").strip():
            continue
        cc = sum(
            len(str(p.get(f, "")))
            for p in parts
            for f in (
                "summary",
                "etymology_linguistics",
                "historical_context",
                "canonical_theology",
                "nuance_and_debates",
                "christological_significance",
            )
        )
        cur.execute(
            "INSERT OR REPLACE INTO AUTHORED_TC "
            "(id, headword_en, headword_tc, article_tc_json, char_count, source_wave, updated_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (aid, hw_en, hw_tc, json.dumps({"parts": parts}, ensure_ascii=False), cc, wave_name, now_iso),
        )
        saved += 1
    conn.commit()
    conn.close()
    return saved


async def run():
    batch_size = int(args.get("batch_size", 10))
    concurrency = int(args.get("concurrency", 25))
    max_batches = int(args.get("max_batches", 450))
    model = args.get("model", "flash")
    wave_name = args.get("wave_name", "wave_tc")

    ensure_tc_table()
    v7_map = load_v7_glossary()

    phase(f"ABE-TC Translation: {wave_name}")
    pending = fetch_pending_tc(limit=batch_size * max_batches)
    if not pending:
        log(f"No pending entries for {wave_name}!")
        return {"wave": wave_name, "batches": 0, "saved": 0, "failed_batches": 0}

    batches = [pending[i : i + batch_size] for i in range(0, len(pending), batch_size)]
    log(f"Loaded {len(pending)} pending entries -> {len(batches)} batches (size={batch_size}, concurrency={concurrency}, model={model})")

    total_saved = 0
    failed_batches = 0

    for chunk_start in range(0, len(batches), concurrency):
        chunk = batches[chunk_start : chunk_start + concurrency]

        async def process_one(bi_and_rows):
            bi, brows = bi_and_rows
            role_label = f"{wave_name} B{bi+1}: {brows[0][1]}..{brows[-1][1]}"
            try:
                res = await agent(
                    prompt=build_translate_prompt(brows, v7_map),
                    schema=TC_BATCH_SCHEMA,
                    role=role_label,
                    model=model,
                )
                n_saved = save_tc_batch(brows, res, v7_map, wave_name)
                return (bi, n_saved, None)
            except Exception as exc:
                return (bi, 0, str(exc)[:200])

        indexed_chunk = [(chunk_start + i, b) for i, b in enumerate(chunk)]
        results = await parallel(indexed_chunk, process_one)
        chunk_429 = 0
        for bi, n_saved, err in results:
            total_saved += n_saved
            if err:
                failed_batches += 1
                if "429" in err or "ResourceExhausted" in err:
                    chunk_429 += 1
                log(f"  Batch {bi+1} ERROR: {err}")
        log(f"Progress {wave_name}: {min(chunk_start + concurrency, len(batches))}/{len(batches)} batches done | saved={total_saved} | failed={failed_batches}")
        if chunk_429 >= max(3, len(chunk) // 2):
            log(f"Stopping {wave_name} early due to quota 429; all completed batches are safely checkpointed.")
            break

    conn = sqlite3.connect(str(PIPELINE_DB))
    done_total = conn.execute("SELECT COUNT(*) FROM AUTHORED_TC").fetchone()[0]
    all_total = conn.execute("SELECT COUNT(*) FROM AUTHORED").fetchone()[0]
    conn.close()
    log(f"Wave {wave_name} finished: saved={total_saved}, failed_batches={failed_batches} | DB TC total: {done_total}/{all_total}")
    return {"wave": wave_name, "batches": len(batches), "saved": total_saved, "failed_batches": failed_batches, "db_done": done_total, "db_total": all_total}


await run()
