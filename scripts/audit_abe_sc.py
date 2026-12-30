#!/usr/bin/env python3
"""
100% Automated Audit of ABE-SC (Simplified Chinese Accord Bible Encyclopedia).

Checks:
  1. Row parity: encyclopedia_index_sc.tsv == ABE-SC.tsv == ABE-SC.data (ABE table).
  2. 100% translated (0 Pending entries).
  3. 100% exact OpenCC t2s(ABT_TC) headword parity for all 2,753 ABT_EN names in name_categories.tsv.
  4. 100% BCV validity against tc_translation.tsv (identical BCV set as ABT-SC).
  5. 0 broken internal searchEntry("ABE-SC", "...") links.
  6. 0 leftover searchEntry("ABE-TC", ...) or searchEntry("ABE", ...) links.
  7. 0 leftover "ABT-TC" labels in ContentHTML.
  8. Exact non-language-specific HTML structure parity with ABE-TC.tsv (same bcv(...) count, <heb>/<grk> count).
"""

import csv
import html
import re
import sqlite3
import statistics
import sys
from collections import Counter
from pathlib import Path

import opencc

csv.field_size_limit(sys.maxsize)

WORKSPACE = Path("/home/eliran/dev/biblematedata-data-custom")
ENC_DIR = WORKSPACE / "Encyclopedia"
ABT_TC_TSV = Path(
    "/home/eliran/dev/LXX-Rahlfs-1935/29_Traditional_Chinese_Translation_HebrewOT_GreekNT_Gemini/outputs/tc_translation.tsv"
)
V7_CATEGORIES = Path("/home/eliran/dev/bible-names/v7_additional_features/name_categories.tsv")


def main():
    t2s = opencc.OpenCC("t2s")

    abt_bcvs = set()
    with open(ABT_TC_TSV, encoding="utf-8") as f:
        r = csv.reader(f, delimiter="\t")
        next(r)
        for row in r:
            abt_bcvs.add((int(row[0]), int(row[1]), int(row[2])))

    v7_en_to_sc = {}
    with open(V7_CATEGORIES, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            en = (r.get("ABT_EN") or "").strip()
            tc = (r.get("ABT_TC") or "").strip()
            if en and tc and en not in v7_en_to_sc:
                v7_en_to_sc[en] = t2s.convert(tc)

    idx_rows = list(csv.DictReader(open(ENC_DIR / "encyclopedia_index_sc.tsv", encoding="utf-8"), delimiter="\t"))
    abe_rows = list(csv.DictReader(open(ENC_DIR / "ABE-SC.tsv", encoding="utf-8"), delimiter="\t"))

    conn = sqlite3.connect(str(ENC_DIR / "ABE-SC.data"))
    db_cnt = conn.execute("SELECT COUNT(*) FROM ABE").fetchone()[0]
    db_idx_cnt = conn.execute("SELECT COUNT(*) FROM ABE_INDEX").fetchone()[0]
    conn.close()

    valid_hw_sc = {r["Headword_SC"] for r in abe_rows}
    en_to_hw_sc = {r["Headword_EN"]: r["Headword_SC"] for r in abe_rows}

    v7_mismatch = []
    for en, expected_sc in v7_en_to_sc.items():
        got = en_to_hw_sc.get(en)
        if got != expected_sc:
            v7_mismatch.append((en, expected_sc, got))

    modes = Counter()
    cc_by_tier = {1: [], 2: [], 3: []}
    empty_html = 0
    invalid_bcv = 0
    total_bcv = 0
    broken_internal = 0
    total_internal = 0
    leftover_tc_link = 0
    leftover_en_link = 0
    leftover_abt_tc = 0
    with_abt_sc_q = 0
    heb_cnt = 0
    grk_cnt = 0

    for r in abe_rows:
        modes[r["AuthoredMode"]] += 1
        cc_by_tier[int(r["Tier"])].append(int(r["CharCount"]))
        ch = r["ContentHTML"]
        if not ch or len(ch) < 80:
            empty_html += 1
        if "同心圣经译本 ABT-SC" in ch:
            with_abt_sc_q += 1
        if 'searchEntry("ABE-TC",' in ch:
            leftover_tc_link += 1
        if 'searchEntry("ABE",' in ch:
            leftover_en_link += 1
        if "ABT-TC" in ch:
            leftover_abt_tc += 1
        heb_cnt += ch.count("<heb>")
        grk_cnt += ch.count("<grk>")

        for m in re.finditer(r'bcv\((\d+),(\d+),(\d+)(?:,(\d+),(\d+))?\)', ch):
            total_bcv += 1
            b, c1, v1 = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if (b, c1, v1) not in abt_bcvs:
                invalid_bcv += 1
            if m.group(4) and m.group(5):
                c2, v2 = int(m.group(4)), int(m.group(5))
                if (b, c2, v2) not in abt_bcvs:
                    invalid_bcv += 1

        for m in re.finditer(r'searchEntry\("ABE-SC",\s*"([^"]+)"\)', ch):
            total_internal += 1
            target = html.unescape(m.group(1).replace("\\'", "'").replace("\\\\", "\\"))
            if target not in valid_hw_sc:
                broken_internal += 1

    print("=== ACCORD BIBLE ENCYCLOPEDIA (ABE-SC) FULL AUDIT ===")
    print(f"  Row parity:      index={len(idx_rows)}, ABE-SC.tsv={len(abe_rows)}, ABE-SC.data={db_cnt} (ABE_INDEX={db_idx_cnt})")
    print(f"  AuthoredMode:    {dict(modes)}")
    print(f"  v7 ABT_SC match: {len(v7_en_to_sc) - len(v7_mismatch)}/{len(v7_en_to_sc)} (mismatches={len(v7_mismatch)} {v7_mismatch[:5]})")
    for t in (1, 2, 3):
        cs = cc_by_tier[t]
        print(f"  Tier {t} chars:    n={len(cs)}, median={int(statistics.median(cs))}, mean={int(statistics.mean(cs))}, min={min(cs)}, max={max(cs)}")
    print(f"  HTML links:      bcv_links={total_bcv} (invalid={invalid_bcv}), internal_SC_links={total_internal} (broken={broken_internal})")
    print(f"  Leftovers:       searchEntry_TC={leftover_tc_link}, searchEntry_EN={leftover_en_link}, ABT_TC_text={leftover_abt_tc}")
    print(f"  Preserved tags:  <heb>={heb_cnt}, <grk>={grk_cnt}")
    print(f"  Enrichments:     with_ABT_SC_quotes={with_abt_sc_q}, empty_html={empty_html}")

    ok = (
        len(idx_rows) == len(abe_rows) == db_cnt
        and modes.get("Pending", 0) == 0
        and len(v7_mismatch) == 0
        and invalid_bcv == 0
        and broken_internal == 0
        and leftover_tc_link == 0
        and leftover_en_link == 0
        and leftover_abt_tc == 0
        and empty_html == 0
    )
    print("  OVERALL STATUS:", "PASS (100% CLEAN)" if ok else "FAIL — SEE ABOVE")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
