#!/usr/bin/env python3
"""
Step 2: Resumable `run_workflow` script for authoring the Accord Bible Encyclopedia (ABE)
with 100% fresh, uncapped, scholarly-grade modern prose (0% 19th-century copy).

Reads unauthored entries from scripts/abe_pipeline.sqlite (DOSSIERS minus AUTHORED),
fans out across parallel `flash` agents in configurable waves, and commits every
completed batch immediately to AUTHORED so progress is 100% durable and resumable.

Args (passed via run_workflow Args dict):
  - tier: int (1, 2, or 3) or None for all tiers
  - only_v7: bool (default False) — if True, filter to is_v7=1 entries first
  - batch_size: int (default 8)
  - concurrency: int (default 12)
  - max_batches: int (default 100)
  - model: str (default "flash")
  - wave_name: str (default "wave")
"""

import asyncio
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

PIPELINE_DB = Path("/home/eliran/dev/biblematedata-data-custom/scripts/abe_pipeline.sqlite")

ARTICLE_SCHEMA = {
    "type": "object",
    "properties": {
        "articles": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "summary": {"type": "string"},
                    "etymology_linguistics": {"type": "string"},
                    "historical_context": {"type": "string"},
                    "canonical_theology": {"type": "string"},
                    "nuance_and_debates": {"type": "string"},
                    "christological_significance": {"type": "string"},
                    "key_verses": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "see_also": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                },
                "required": [
                    "id",
                    "summary",
                    "etymology_linguistics",
                    "historical_context",
                    "canonical_theology",
                    "nuance_and_debates",
                    "christological_significance",
                    "key_verses",
                    "see_also",
                ],
            },
        }
    },
    "required": ["articles"],
}


def fetch_pending(tier=None, only_v7=False, limit=1000):
    conn = sqlite3.connect(str(PIPELINE_DB))
    where = ["d.id NOT IN (SELECT id FROM AUTHORED)"]
    params = []
    if tier is not None:
        where.append("d.tier = ?")
        params.append(int(tier))
    if only_v7:
        where.append("d.is_v7 = 1")
    sql = (
        f"SELECT d.id, d.headword, d.tier, d.dossier_json FROM DOSSIERS d "
        f"WHERE {' AND '.join(where)} "
        f"ORDER BY d.tier ASC, d.is_v7 DESC, d.id ASC LIMIT ?"
    )
    params.append(int(limit))
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return rows


def save_batch_results(batch_rows, result_obj, wave_name):
    id_to_meta = {r[0]: (r[1], r[2]) for r in batch_rows}
    articles = result_obj.get("articles", []) if isinstance(result_obj, dict) else []
    now_iso = datetime.now(timezone.utc).isoformat()
    saved = 0
    conn = sqlite3.connect(str(PIPELINE_DB), timeout=30)
    cur = conn.cursor()
    for art in articles:
        aid = (art.get("id") or "").strip()
        if aid not in id_to_meta:
            continue
        hw, tier = id_to_meta[aid]
        # Reject empty summaries
        if not (art.get("summary") or "").strip():
            continue
        payload = {"parts": [{"tag": wave_name, "content": art}]}
        wc = sum(
            len(str(art.get(f, "")).split())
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
            "INSERT OR REPLACE INTO AUTHORED (id, headword, tier, article_json, word_count, source_wave, updated_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (aid, hw, tier, json.dumps(payload, ensure_ascii=False), wc, wave_name, now_iso),
        )
        saved += 1
    conn.commit()
    conn.close()
    return saved


def build_batch_prompt(batch_rows):
    dossiers = []
    for aid, hw, tier, djson in batch_rows:
        d = json.loads(djson)
        # Keep dossier compact but complete (ALL bearers, ALL sites, v7 data, source hints)
        compact = {
            "id": d["id"],
            "headword": d["headword"],
            "category": d["category"],
            "tier": d["tier"],
            "aliases": d.get("aliases", ""),
            "lexeme": d.get("lexeme", ""),
            "transliteration": d.get("transliteration", ""),
            "strongs": d.get("strongs", ""),
            "meaning_en": d.get("meaning_en", ""),
            "first_occurrence": d.get("first_occurrence", ""),
            "occurrences": d.get("occurrences", 0),
            "bearers": d.get("bearers", []),
            "sites": d.get("sites", []),
            "passages_preview": d.get("passages_preview", "")[:350],
            "reference_notes": d.get("source_snippets", [])[:2],
        }
        dossiers.append(compact)

    return (
        "You are a senior biblical scholar authoring brand-new, uncapped, scholarly-grade, "
        "nuanced encyclopedia articles for the Accord Bible Encyclopedia (ABE).\n\n"
        "STRICT SCHOLARLY REQUIREMENTS:\n"
        "1. 100% ORIGINAL PROSE: Never copy or lightly paraphrase 19th-century reference_notes. "
        "Write fresh, authoritative modern biblical scholarship that surpasses ISBE/Easton/Hastings.\n"
        "2. UNCAPPED DEPTH: Write each article to the full scholarly depth warranted by the biblical "
        "and historical evidence (no artificial word-count cap; concise where Scripture attests only 1-2 verses, "
        "rich and thorough where the topic is major or multi-faceted).\n"
        "3. STANDARDIZED v7 NAMES: Always use the standardized ABT_EN spelling in `headword` throughout your prose.\n"
        "4. COMPLETE DISAMBIGUATION: If `bearers` lists multiple distinct biblical people (BP IDs) or `sites` lists "
        "multiple distinct locations (BL IDs + GPS coordinates), explicitly distinguish and describe EVERY bearer "
        "or site clearly in `historical_context` / `nuance_and_debates`.\n"
        "5. SCRIPTURE INTEGRITY: NEVER quote Bible verse text from memory in your prose. Instead, provide 2 to 6 "
        "exact canonical verse references in `key_verses` (e.g., 'Gen 12:1-3', '1Chr 7:12', 'Acts 13:1'); our "
        "assembler automatically injects 100% verbatim Accord Bible Translation (ABT) text from refined.tsv.\n"
        "6. Return ALL requested entries in the `articles` array matching each exact `id`.\n\n"
        f"ENTRIES TO AUTHOR ({len(dossiers)}):\n"
        + json.dumps(dossiers, ensure_ascii=False)
    )


async def run():
    tier = args.get("tier", None)
    only_v7 = bool(args.get("only_v7", False))
    batch_size = int(args.get("batch_size", 8))
    concurrency = int(args.get("concurrency", 12))
    max_batches = int(args.get("max_batches", 100))
    model = args.get("model", "flash")
    wave_name = args.get("wave_name", f"tier{tier}_v7_{only_v7}")

    phase(f"ABE Authoring: {wave_name}")
    limit = batch_size * max_batches
    pending = fetch_pending(tier=tier, only_v7=only_v7, limit=limit)
    if not pending:
        log(f"No pending entries for {wave_name}!")
        return {"wave": wave_name, "batches": 0, "saved": 0, "failed_batches": 0}

    batches = [pending[i : i + batch_size] for i in range(0, len(pending), batch_size)]
    log(f"Loaded {len(pending)} pending entries -> {len(batches)} batches (size={batch_size}, concurrency={concurrency}, model={model})")

    total_saved = 0
    failed_batches = 0

    # Process in concurrent chunks of size `concurrency`
    for chunk_start in range(0, len(batches), concurrency):
        chunk = batches[chunk_start : chunk_start + concurrency]

        async def process_one(bi_and_rows):
            bi, brows = bi_and_rows
            first_hw = brows[0][1]
            last_hw = brows[-1][1]
            role_label = f"{wave_name} B{bi+1}: {first_hw}..{last_hw}"
            try:
                res = await agent(
                    prompt=build_batch_prompt(brows),
                    schema=ARTICLE_SCHEMA,
                    role=role_label,
                    model=model,
                )
                n_saved = save_batch_results(brows, res, wave_name)
                return (bi, n_saved, None)
            except Exception as exc:
                return (bi, 0, str(exc)[:200])

        indexed_chunk = [(chunk_start + i, b) for i, b in enumerate(chunk)]
        results = await parallel(indexed_chunk, process_one)
        for bi, n_saved, err in results:
            total_saved += n_saved
            if err:
                failed_batches += 1
                log(f"  Batch {bi+1} ERROR: {err}")
        log(f"Progress {wave_name}: {min(chunk_start + concurrency, len(batches))}/{len(batches)} batches done | saved={total_saved} | failed={failed_batches}")

    # Check overall DB status
    conn = sqlite3.connect(str(PIPELINE_DB))
    done_total = conn.execute("SELECT COUNT(*) FROM AUTHORED").fetchone()[0]
    all_total = conn.execute("SELECT COUNT(*) FROM DOSSIERS").fetchone()[0]
    conn.close()
    log(f"Wave {wave_name} finished: saved={total_saved}, failed_batches={failed_batches} | DB total: {done_total}/{all_total}")
    return {"wave": wave_name, "batches": len(batches), "saved": total_saved, "failed_batches": failed_batches, "db_done": done_total, "db_total": all_total}


await run()
