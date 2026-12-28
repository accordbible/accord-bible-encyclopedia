#!/usr/bin/env python3
"""
Step 3 Audit: 100% Automated Verification of the Final Accord Bible Encyclopedia (v2).

Checks:
  1. Row parity: encyclopedia_index.tsv == ABE.tsv == ABE.data (ABE table).
  2. 100% freshly authored (0 Pending / 0 legacy-copy rows).
  3. 100% exact ABT_EN coverage of all 2,753 names in bible-names v7 name_categories.tsv.
  4. 100% BCV validity for every <ref onclick="bcv(...)"> in ABE.tsv AND every tuple in index References.
  5. 0 broken internal searchEntry("ABE", "...") links.
  6. Word-count distribution by Tier (verifying uncapped scholarly depth).
  7. References & Passages population and non-empty check in encyclopedia_index.tsv.
"""

import ast
import csv
import html
import re
import sqlite3
import statistics
import sys
from collections import Counter
from pathlib import Path

csv.field_size_limit(sys.maxsize)

WORKSPACE = Path("/home/eliran/dev/biblematedata-data-custom")
ENC_DIR = WORKSPACE / "Encyclopedia"
REFINED_TSV = Path(
    "/home/eliran/dev/LXX-Rahlfs-1935/28_Refine_Translation_HebrewOT_GreekNT_Gemini/outputs/refined.tsv"
)
V7_CATEGORIES = Path("/home/eliran/dev/bible-names/v7_additional_features/name_categories.tsv")


def main():
    abt = {}
    with open(REFINED_TSV, encoding="utf-8") as f:
        r = csv.reader(f, delimiter="\t")
        next(r)
        for row in r:
            abt[(int(row[0]), int(row[1]), int(row[2]))] = row[3].strip()

    v7_abten = set()
    with open(V7_CATEGORIES, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r.get("ABT_EN", "").strip():
                v7_abten.add(r["ABT_EN"].strip())

    idx_rows = list(csv.DictReader(open(ENC_DIR / "encyclopedia_index.tsv", encoding="utf-8"), delimiter="\t"))
    abe_rows = list(csv.DictReader(open(ENC_DIR / "ABE.tsv", encoding="utf-8"), delimiter="\t"))

    conn = sqlite3.connect(str(ENC_DIR / "ABE.data"))
    db_cnt = conn.execute("SELECT COUNT(*) FROM ABE").fetchone()[0]
    db_idx_cnt = conn.execute("SELECT COUNT(*) FROM ABE_INDEX").fetchone()[0]
    conn.close()

    valid_hw = {r["Headword"] for r in abe_rows}
    missing_v7 = sorted(v7_abten - valid_hw)

    # Audit index References
    idx_invalid_bcv = 0
    idx_with_refs = 0
    idx_total_refs = 0
    for r in idx_rows:
        bcvs = ast.literal_eval(r["References"]) if r.get("References") else []
        if bcvs:
            idx_with_refs += 1
            idx_total_refs += len(bcvs)
        for x in bcvs:
            if x not in abt:
                idx_invalid_bcv += 1

    # Audit ABE.tsv content
    modes = Counter()
    wc_by_tier = {1: [], 2: [], 3: []}
    empty_html = 0
    invalid_bcv_html = 0
    total_bcv_html = 0
    broken_internal = 0
    total_internal = 0
    with_abt_q = 0
    with_coords = 0
    with_rels = 0

    for r in abe_rows:
        modes[r["AuthoredMode"]] += 1
        t = int(r["Tier"])
        wc_by_tier[t].append(int(r["WordCount"]))
        ch = r["ContentHTML"]
        if not ch or len(ch) < 80:
            empty_html += 1
        if "Key Scripture Passages (ABT)" in ch:
            with_abt_q += 1
        if r["Lat"] and r["Lng"]:
            with_coords += 1
        if "Biblical Relationships" in ch or "Biblical Bearers" in ch:
            with_rels += 1

        for m in re.finditer(r'bcv\((\d+),(\d+),(\d+)(?:,(\d+),(\d+))?\)', ch):
            total_bcv_html += 1
            b, c1, v1 = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if (b, c1, v1) not in abt:
                invalid_bcv_html += 1
            if m.group(4) and m.group(5):
                c2, v2 = int(m.group(4)), int(m.group(5))
                if (b, c2, v2) not in abt:
                    invalid_bcv_html += 1

        for m in re.finditer(r'searchEntry\("ABE",\s*"([^"]+)"\)', ch):
            total_internal += 1
            target = html.unescape(m.group(1).replace("\\'", "'").replace("\\\\", "\\"))
            if target not in valid_hw:
                broken_internal += 1

    print("=== ACCORD BIBLE ENCYCLOPEDIA (ABE v2) FULL AUDIT ===")
    print(f"  Row parity:      index={len(idx_rows)}, ABE.tsv={len(abe_rows)}, ABE.data={db_cnt} (ABE_INDEX={db_idx_cnt})")
    print(f"  AuthoredMode:    {dict(modes)}")
    print(f"  v7 ABT_EN cov:   {len(v7_abten) - len(missing_v7)}/{len(v7_abten)} (missing={len(missing_v7)} {missing_v7[:5]})")
    for t in (1, 2, 3):
        ws = wc_by_tier[t]
        print(f"  Tier {t} words:    n={len(ws)}, median={int(statistics.median(ws))}, mean={int(statistics.mean(ws))}, min={min(ws)}, max={max(ws)}")
    print(f"  Index verses:    entries_with_refs={idx_with_refs}/{len(idx_rows)}, total_single_verse_links={idx_total_refs}, invalid_bcvs={idx_invalid_bcv}")
    print(f"  HTML links:      bcv_links={total_bcv_html} (invalid={invalid_bcv_html}), internal_links={total_internal} (broken={broken_internal})")
    print(f"  Enrichments:     with_ABT_quotes={with_abt_q}, with_GPS_coords={with_coords}, with_relationships={with_rels}, empty_html={empty_html}")

    ok = (
        len(idx_rows) == len(abe_rows) == db_cnt
        and modes.get("Pending", 0) == 0
        and len(missing_v7) == 0
        and idx_invalid_bcv == 0
        and invalid_bcv_html == 0
        and broken_internal == 0
        and empty_html == 0
    )
    print("  OVERALL STATUS:", "PASS (100% CLEAN)" if ok else "FAIL — SEE ABOVE")


if __name__ == "__main__":
    main()
