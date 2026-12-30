#!/usr/bin/env python3
"""
Build the Simplified Chinese Accord Bible Encyclopedia (ABE-SC / 同心圣经百科全书)
by converting the Traditional Chinese (ABE-TC) deliverables via OpenCC (`t2s`),
while adapting all language-specific links/labels and preserving all non-language-specific
HTML tags, attributes, and metadata verbatim.

Inputs (read-only):
  - Encyclopedia/ABE-TC.tsv
  - Encyclopedia/encyclopedia_index_tc.tsv

Outputs:
  - Encyclopedia/ABE-SC.tsv
  - Encyclopedia/ABE-SC.data (SQLite: ABE + ABE_INDEX)
  - Encyclopedia/encyclopedia_index_sc.tsv

Notes:
  - Converting ABT-TC verse content via OpenCC t2s yields exact ABT-SC verse content
    (同心圣经译本（中文简体版）).
  - All `searchEntry("ABE-TC", "<target>")` links are adapted to
    `searchEntry("ABE-SC", "<t2s(target)>")`.
  - All `ABT-TC` labels are adapted to `ABT-SC`.
  - All non-language-specific HTML tags (`<h1 class="window">`, `<div class="abe-infobox">`,
    `<div class="abe-body">`, `<p class="abe-seealso">`, `<heb>`, `<grk>`, `onclick="bcv(...)"`,
    Strong's numbers, BP/BL IDs, GPS coordinates) are preserved verbatim.
"""

import csv
import html
import os
import re
import sqlite3
import sys
from pathlib import Path

import opencc

csv.field_size_limit(sys.maxsize)

WORKSPACE = Path("/home/eliran/dev/biblematedata-data-custom")
ENC_DIR = WORKSPACE / "Encyclopedia"

IN_ABE_TC_TSV = ENC_DIR / "ABE-TC.tsv"
IN_IDX_TC_TSV = ENC_DIR / "encyclopedia_index_tc.tsv"

OUT_ABE_SC_TSV = ENC_DIR / "ABE-SC.tsv"
OUT_ABE_SC_DB = ENC_DIR / "ABE-SC.data"
OUT_IDX_SC_TSV = ENC_DIR / "encyclopedia_index_sc.tsv"

T2S = opencc.OpenCC("t2s")
TAG_SPLIT_RE = re.compile(r"(<[^>]+>)")
SEARCH_ENTRY_RE = re.compile(r'searchEntry\("ABE-TC",\s*"([^"]+)"\)')


def norm_key(s: str) -> str:
    s = html.unescape(s or "").strip()
    s = re.sub(r"\s*\([^)]*\)\s*$", "", s)
    s = re.sub(r"['’`]", "", s)
    s = re.sub(r"[-–—_/]+", " ", s)
    s = re.sub(r"[^a-zA-Z0-9\s]", "", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def convert_search_entry_tag(tag: str) -> str:
    """Adapt searchEntry("ABE-TC", "...") inside an HTML tag to ABE-SC + t2s target."""
    if 'searchEntry("ABE-TC"' not in tag:
        return tag

    def _repl(m: re.Match) -> str:
        target_sc = T2S.convert(m.group(1))
        return f'searchEntry("ABE-SC", "{target_sc}")'

    return SEARCH_ENTRY_RE.sub(_repl, tag)


def convert_html_tc_to_sc(content_html: str) -> str:
    """
    Convert HTML from ABE-TC to ABE-SC:
      - HTML tags are preserved verbatim except adapting searchEntry("ABE-TC", ...) -> ABE-SC + t2s target.
      - Text nodes are converted via OpenCC t2s and ABT-TC labels are replaced with ABT-SC.
    """
    if not content_html:
        return ""
    parts = TAG_SPLIT_RE.split(content_html)
    out = []
    for i, part in enumerate(parts):
        if not part:
            continue
        if i % 2 == 1:
            # HTML tag
            out.append(convert_search_entry_tag(part))
        else:
            # Text node
            if "ABT-TC" in part:
                part = part.replace("ABT-TC", "ABT-SC")
            out.append(T2S.convert(part))
    return "".join(out)


def main():
    print("Building ABE-SC.tsv and ABE-SC.data from ABE-TC.tsv via OpenCC t2s...")
    if OUT_ABE_SC_DB.exists():
        OUT_ABE_SC_DB.unlink()

    conn_out = sqlite3.connect(str(OUT_ABE_SC_DB))
    cur_out = conn_out.cursor()
    cur_out.execute("CREATE TABLE ABE (path TEXT PRIMARY KEY, content TEXT)")
    cur_out.execute(
        "CREATE TABLE ABE_INDEX ("
        "path TEXT, headword TEXT, headword_en TEXT, norm_key TEXT, is_alias INTEGER, "
        "category TEXT, tier INTEGER, lat TEXT, lng TEXT)"
    )

    out_fields = [
        "ID", "Headword_SC", "Headword_EN", "Aliases", "Category_SC", "Category_EN",
        "Tier", "AuthoredMode", "CharCount",
        "Lexeme", "Transliteration", "Strongs", "Meaning_SC", "Meaning_EN",
        "Lat", "Lng", "KeyVerses_SC", "ContentHTML",
    ]

    abe_batch = []
    idx_batch = []
    row_count = 0

    with open(IN_ABE_TC_TSV, "r", encoding="utf-8") as f_in, open(
        OUT_ABE_SC_TSV, "w", encoding="utf-8", newline=""
    ) as f_out:
        reader = csv.DictReader(f_in, delimiter="\t")
        writer = csv.DictWriter(f_out, fieldnames=out_fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()

        for r in reader:
            aid = r["ID"]
            hw_sc = T2S.convert(r["Headword_TC"])
            hw_en = r["Headword_EN"]
            aliases = r["Aliases"]
            cat_sc = T2S.convert(r["Category_TC"])
            cat_en = r["Category_EN"]
            tier = int(r["Tier"])
            meaning_sc = T2S.convert(r["Meaning_TC"])
            key_verses_sc = T2S.convert(r["KeyVerses_TC"])
            content_sc = convert_html_tc_to_sc(r["ContentHTML"])
            plain_cc = len(re.sub(r"<[^>]+>", "", content_sc).strip())

            writer.writerow({
                "ID": aid,
                "Headword_SC": hw_sc,
                "Headword_EN": hw_en,
                "Aliases": aliases,
                "Category_SC": cat_sc,
                "Category_EN": cat_en,
                "Tier": tier,
                "AuthoredMode": r["AuthoredMode"],
                "CharCount": plain_cc,
                "Lexeme": r["Lexeme"],
                "Transliteration": r["Transliteration"],
                "Strongs": r["Strongs"],
                "Meaning_SC": meaning_sc,
                "Meaning_EN": r["Meaning_EN"],
                "Lat": r["Lat"],
                "Lng": r["Lng"],
                "KeyVerses_SC": key_verses_sc,
                "ContentHTML": content_sc,
            })

            abe_batch.append((aid, content_sc))
            k_en = norm_key(hw_en)
            idx_batch.append((aid, hw_sc, hw_en, hw_sc.lower(), 0, cat_sc, tier, r["Lat"], r["Lng"]))
            idx_batch.append((aid, hw_en, hw_en, k_en, 1, cat_sc, tier, r["Lat"], r["Lng"]))
            if aliases:
                for al in aliases.split("|"):
                    al = al.strip()
                    if not al:
                        continue
                    ak = norm_key(al)
                    if ak and ak != k_en:
                        idx_batch.append((aid, al, hw_en, ak, 1, cat_sc, tier, r["Lat"], r["Lng"]))

            if len(abe_batch) >= 2000:
                cur_out.executemany("INSERT INTO ABE (path, content) VALUES (?, ?)", abe_batch)
                cur_out.executemany(
                    "INSERT INTO ABE_INDEX (path, headword, headword_en, norm_key, is_alias, category, tier, lat, lng) "
                    "VALUES (?,?,?,?,?,?,?,?,?)",
                    idx_batch,
                )
                abe_batch.clear()
                idx_batch.clear()

            row_count += 1
            if row_count % 5000 == 0:
                print(f"  Processed {row_count} entries...")

        if abe_batch:
            cur_out.executemany("INSERT INTO ABE (path, content) VALUES (?, ?)", abe_batch)
            cur_out.executemany(
                "INSERT INTO ABE_INDEX (path, headword, headword_en, norm_key, is_alias, category, tier, lat, lng) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                idx_batch,
            )

    cur_out.execute("CREATE INDEX idx_abesc_norm ON ABE_INDEX(norm_key)")
    cur_out.execute("CREATE INDEX idx_abesc_hw ON ABE_INDEX(headword)")
    cur_out.execute("CREATE INDEX idx_abesc_cat ON ABE_INDEX(category)")
    conn_out.commit()
    conn_out.close()

    print("Building encyclopedia_index_sc.tsv from encyclopedia_index_tc.tsv via OpenCC t2s...")
    idx_sc_fields = [
        "ID", "Headword_SC", "Headword_EN", "Aliases", "Category_SC", "Category_EN",
        "Tier", "Lexeme", "Transliteration", "Strongs", "Meaning_SC", "Meaning_EN",
        "FirstOccurrence", "Occurrences", "ExlblIDs", "Lat", "Lng",
        "PersonIDs", "RelationshipCount", "References", "Passages_SC",
    ]
    idx_count = 0
    with open(IN_IDX_TC_TSV, "r", encoding="utf-8") as f_in, open(
        OUT_IDX_SC_TSV, "w", encoding="utf-8", newline=""
    ) as f_out:
        reader = csv.DictReader(f_in, delimiter="\t")
        writer = csv.DictWriter(f_out, fieldnames=idx_sc_fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for r in reader:
            writer.writerow({
                "ID": r["ID"],
                "Headword_SC": T2S.convert(r["Headword_TC"]),
                "Headword_EN": r["Headword_EN"],
                "Aliases": r["Aliases"],
                "Category_SC": T2S.convert(r["Category_TC"]),
                "Category_EN": r["Category_EN"],
                "Tier": r["Tier"],
                "Lexeme": r["Lexeme"],
                "Transliteration": r["Transliteration"],
                "Strongs": r["Strongs"],
                "Meaning_SC": T2S.convert(r["Meaning_TC"]),
                "Meaning_EN": r["Meaning_EN"],
                "FirstOccurrence": r["FirstOccurrence"],
                "Occurrences": r["Occurrences"],
                "ExlblIDs": r["ExlblIDs"],
                "Lat": r["Lat"],
                "Lng": r["Lng"],
                "PersonIDs": r["PersonIDs"],
                "RelationshipCount": r["RelationshipCount"],
                "References": r["References"],
                "Passages_SC": T2S.convert(r["Passages_TC"]),
            })
            idx_count += 1

    print("\n=== ABE-SC BUILD COMPLETE ===")
    print(f"  encyclopedia_index_sc.tsv: {idx_count} rows ({os.path.getsize(OUT_IDX_SC_TSV)/1e6:.2f} MB)")
    print(f"  ABE-SC.tsv:                {row_count} rows ({os.path.getsize(OUT_ABE_SC_TSV)/1e6:.2f} MB)")
    print(f"  ABE-SC.data:               {os.path.getsize(OUT_ABE_SC_DB)/1e6:.2f} MB")


if __name__ == "__main__":
    main()
