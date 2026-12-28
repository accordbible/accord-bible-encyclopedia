#!/usr/bin/env python3
"""
Step 3: Assemble the Final Accord Bible Encyclopedia (100% freshly authored, 0% legacy copy)
from scripts/abe_pipeline.sqlite (DOSSIERS + AUTHORED) + refined.tsv (ABT).

Outputs:
  - /home/eliran/dev/biblematedata-data-custom/Encyclopedia/encyclopedia_index.tsv
      (with complete References [single-verse tuple list] & Passages [compact ranges])
  - /home/eliran/dev/biblematedata-data-custom/Encyclopedia/ABE.tsv
  - /home/eliran/dev/biblematedata-data-custom/Encyclopedia/ABE.data (SQLite)
"""

import ast
import csv
import html
import json
import os
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

csv.field_size_limit(sys.maxsize)

WORKSPACE = Path("/home/eliran/dev/biblematedata-data-custom")
ENC_DIR = WORKSPACE / "Encyclopedia"
SCRIPTS_DIR = WORKSPACE / "scripts"
PIPELINE_DB = SCRIPTS_DIR / "abe_pipeline.sqlite"
REFINED_TSV = Path(
    "/home/eliran/dev/LXX-Rahlfs-1935/28_Refine_Translation_HebrewOT_GreekNT_Gemini/outputs/refined.tsv"
)

BOOK_ABBR = {
    1: "Gen", 2: "Exod", 3: "Lev", 4: "Num", 5: "Deut",
    6: "Josh", 7: "Judg", 8: "Ruth", 9: "1Sam", 10: "2Sam",
    11: "1Kgs", 12: "2Kgs", 13: "1Chr", 14: "2Chr", 15: "Ezra",
    16: "Neh", 17: "Esth", 18: "Job", 19: "Ps", 20: "Prov",
    21: "Eccl", 22: "Song", 23: "Isa", 24: "Jer", 25: "Lam",
    26: "Ezek", 27: "Dan", 28: "Hos", 29: "Joel", 30: "Amos",
    31: "Obad", 32: "Jonah", 33: "Mic", 34: "Nah", 35: "Hab",
    36: "Zeph", 37: "Hag", 38: "Zech", 39: "Mal",
    40: "Matt", 41: "Mark", 42: "Luke", 43: "John", 44: "Acts",
    45: "Rom", 46: "1Cor", 47: "2Cor", 48: "Gal", 49: "Eph",
    50: "Phil", 51: "Col", 52: "1Thess", 53: "2Thess", 54: "1Tim",
    55: "2Tim", 56: "Titus", 57: "Phlm", 58: "Heb", 59: "Jas",
    60: "1Pet", 61: "2Pet", 62: "1John", 63: "2John", 64: "3John",
    65: "Jude", 66: "Rev",
}
NAME_TO_BOOK = {v.lower(): k for k, v in BOOK_ABBR.items()}
NAME_TO_BOOK.update({
    "genesis": 1, "exodus": 2, "leviticus": 3, "numbers": 4, "deuteronomy": 5,
    "joshua": 6, "judges": 7, "ruth": 8, "1 samuel": 9, "2 samuel": 10,
    "1 kings": 11, "2 kings": 12, "1 chronicles": 13, "2 chronicles": 14,
    "ezra": 15, "nehemiah": 16, "esther": 17, "job": 18, "psalm": 19, "psalms": 19,
    "proverbs": 20, "ecclesiastes": 21, "song of solomon": 22, "song of songs": 22,
    "isaiah": 23, "jeremiah": 24, "lamentations": 25, "ezekiel": 26, "daniel": 27,
    "hosea": 28, "joel": 29, "amos": 30, "obadiah": 31, "jonah": 32, "micah": 33,
    "nahum": 34, "habakkuk": 35, "zephaniah": 36, "haggai": 37, "zechariah": 38, "malachi": 39,
    "matthew": 40, "mark": 41, "luke": 42, "john": 43, "acts": 44, "romans": 45,
    "1 corinthians": 46, "2 corinthians": 47, "galatians": 48, "ephesians": 49,
    "philippians": 50, "colossians": 51, "1 thessalonians": 52, "2 thessalonians": 53,
    "1 timothy": 54, "2 timothy": 55, "titus": 56, "philemon": 57, "hebrews": 58,
    "james": 59, "1 peter": 60, "2 peter": 61, "1 john": 62, "2 john": 63, "3 john": 64,
    "jude": 65, "revelation": 66,
    "1sa": 9, "2sa": 10, "1ki": 11, "2ki": 12, "1ch": 13, "2ch": 14,
    "1co": 46, "2co": 47, "1th": 52, "2th": 53, "1ti": 54, "2ti": 55,
    "1pe": 60, "2pe": 61, "1jn": 62, "2jn": 63, "3jn": 64,
    "psa": 19, "mat": 40, "mar": 41, "luk": 42, "joh": 43,
})


def norm_key(s: str) -> str:
    s = html.unescape(s or "").strip()
    s = re.sub(r"\s*\([^)]*\)\s*$", "", s)
    s = re.sub(r"['’`]", "", s)
    s = re.sub(r"[-–—_/]+", " ", s)
    s = re.sub(r"[^a-zA-Z0-9\s]", "", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def load_abt():
    abt = {}
    max_v = defaultdict(int)
    with open(REFINED_TSV, "r", encoding="utf-8") as f:
        r = csv.reader(f, delimiter="\t")
        next(r)
        for row in r:
            b, c, v = int(row[0]), int(row[1]), int(row[2])
            abt[(b, c, v)] = row[3].strip()
            if v > max_v[(b, c)]:
                max_v[(b, c)] = v
    return abt, max_v


def parse_ref_to_bcvs(ref_str, abt, max_v):
    s = (ref_str or "").strip()
    if not s:
        return []
    m = re.match(r"^([1-3]?\s*[A-Za-z][A-Za-z\s]*?)\s+(\d+)(?::(\d+)(?:\s*[-–]\s*(?:(\d+):)?(\d+))?)?$", s)
    if not m:
        return []
    bk_name = re.sub(r"\s+", " ", m.group(1)).strip().lower()
    b = NAME_TO_BOOK.get(bk_name)
    if not b:
        return []
    c1 = int(m.group(2))
    if m.group(3) is None:
        v1, c2, v2 = 1, c1, min(3, max_v.get((b, c1), 1))
    else:
        v1 = int(m.group(3))
        if m.group(5) is None:
            c2, v2 = c1, v1
        elif m.group(4) is None:
            c2, v2 = c1, int(m.group(5))
        else:
            c2, v2 = int(m.group(4)), int(m.group(5))
    out = []
    for c in range(c1, min(c2, c1 + 1) + 1):
        mv = max_v.get((b, c), 0)
        if mv == 0:
            continue
        start = v1 if c == c1 else 1
        end = min(v2, mv) if c == c2 else mv
        for v in range(start, end + 1):
            if (b, c, v) in abt:
                out.append((b, c, v))
            if len(out) >= 6:
                break
        if len(out) >= 6:
            break
    return out


def format_passages_compact(bcvs, valid_bcvs, max_v):
    if not bcvs:
        return ""
    ordered = sorted(set(bcvs))
    runs = []
    i = 0
    while i < len(ordered):
        b, c1, v1 = ordered[i]
        c2, v2 = c1, v1
        j = i + 1
        while j < len(ordered) and ordered[j][0] == b:
            nb, nc, nv = ordered[j]
            if nc == c2:
                between = [v for v in range(v2 + 1, nv) if (b, nc, v) in valid_bcvs]
                if not between and nv > v2:
                    c2, v2 = nc, nv
                    j += 1
                    continue
            elif nc == c2 + 1 and nv == 1 and v2 == max_v.get((b, c2)):
                c2, v2 = nc, nv
                j += 1
                continue
            break
        runs.append((b, c1, v1, c2, v2))
        i = j

    parts = []
    prev_b = None
    prev_c = None
    for b, c1, v1, c2, v2 in runs:
        abbr = BOOK_ABBR[b]
        if c1 == c2:
            rng = f"{c1}:{v1}" if v1 == v2 else f"{c1}:{v1}-{v2}"
        else:
            rng = f"{c1}:{v1}-{c2}:{v2}"
        if b == prev_b:
            if c1 == prev_c and c1 == c2:
                vr = f"{v1}" if v1 == v2 else f"{v1}-{v2}"
                parts[-1] += f", {vr}"
            else:
                parts.append(rng)
        else:
            parts.append(f"{abbr} {rng}")
        prev_b = b
        prev_c = c2
    return "; ".join(parts)


def format_bcv_link(bcvs):
    if not bcvs:
        return ""
    b, c1, v1 = bcvs[0]
    _, c2, v2 = bcvs[-1]
    abbr = BOOK_ABBR[b]
    if len(bcvs) == 1:
        return f'<ref onclick="bcv({b},{c1},{v1})">{abbr} {c1}:{v1}</ref>'
    if c1 == c2:
        return f'<ref onclick="bcv({b},{c1},{v1},{c2},{v2})">{abbr} {c1}:{v1}-{v2}</ref>'
    return f'<ref onclick="bcv({b},{c1},{v1},{c2},{v2})">{abbr} {c1}:{v1}-{c2}:{v2}</ref>'


def esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def md_inline_to_html(s: str) -> str:
    """Escape HTML then convert simple Markdown **bold** and *italic* into <b>/<i>."""
    t = esc(s)
    t = re.sub(r"\*\*([^\*]+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<!\*)\*([^\*]+?)\*(?!\*)", r"<i>\1</i>", t)
    return t


def entry_link(headword: str) -> str:
    safe_js = headword.replace("\\", "\\\\").replace('"', '&quot;').replace("'", "\\'")
    return f"<ref onclick='searchEntry(\"ABE\", \"{safe_js}\")'>{esc(headword)}</ref>"


def wrap_lexeme(lex: str) -> str:
    if not lex:
        return ""
    if any("\u0590" <= ch <= "\u05ff" for ch in lex):
        return f"<heb>{esc(lex)}</heb>"
    if any("\u0370" <= ch <= "\u03ff" or "\u1f00" <= ch <= "\u1fff" for ch in lex):
        return f"<grk>{esc(lex)}</grk>"
    return esc(lex)


def main():
    print("Loading ABT (refined.tsv)...")
    abt, max_v = load_abt()
    valid_bcvs = set(abt.keys())

    print("Loading encyclopedia_index.tsv and abe_pipeline.sqlite...")
    idx_rows = list(
        csv.DictReader(open(ENC_DIR / "encyclopedia_index.tsv", encoding="utf-8"), delimiter="\t")
    )
    conn_p = sqlite3.connect(str(PIPELINE_DB))
    dossiers = {
        r[0]: json.loads(r[1])
        for r in conn_p.execute("SELECT id, dossier_json FROM DOSSIERS")
    }
    authored = {
        r[0]: (json.loads(r[1]), r[2], r[3])
        for r in conn_p.execute("SELECT id, article_json, word_count, source_wave FROM AUTHORED")
    }
    conn_p.close()
    print(f"  Index={len(idx_rows)}, Dossiers={len(dossiers)}, Authored={len(authored)}")

    missing_authored = [r["ID"] for r in idx_rows if r["ID"] not in authored]
    if missing_authored:
        print(f"  WARNING: {len(missing_authored)} entries not yet in AUTHORED! First 5: {missing_authored[:5]}")

    valid_hw_by_key = {}
    for r in idx_rows:
        valid_hw_by_key[norm_key(r["Headword"])] = r["Headword"]

    out_tsv_path = ENC_DIR / "ABE.tsv"
    out_db_path = ENC_DIR / "ABE.data"
    if out_db_path.exists():
        out_db_path.unlink()

    conn_out = sqlite3.connect(str(out_db_path))
    cur_out = conn_out.cursor()
    cur_out.execute("CREATE TABLE ABE (path TEXT PRIMARY KEY, content TEXT)")
    cur_out.execute(
        "CREATE TABLE ABE_INDEX ("
        "path TEXT, headword TEXT, norm_key TEXT, is_alias INTEGER, "
        "category TEXT, tier INTEGER, lat TEXT, lng TEXT)"
    )

    tsv_fields = [
        "ID", "Headword", "Aliases", "Category", "Tier", "AuthoredMode", "WordCount",
        "Lexeme", "Transliteration", "Strongs", "Meaning_EN", "Meaning_TC",
        "ChineseName", "Lat", "Lng", "KeyVerses", "ContentHTML",
    ]

    tag_labels = {
        "ot_books": "The Old Testament Book",
        "nt_books": "The New Testament Book",
        "people": "The Biblical Figure",
        "locations": "Geography &amp; History",
        "theology": "Theological Doctrine",
        "worship_canon": "Worship, Law &amp; Canon",
    }

    abt_quotes_total = 0
    authored_count = 0
    updated_idx_rows = []

    with open(out_tsv_path, "w", encoding="utf-8", newline="") as f_tsv:
        writer = csv.DictWriter(f_tsv, fieldnames=tsv_fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()

        abe_batch = []
        idx_batch = []

        for r in idx_rows:
            aid = r["ID"]
            hw = r["Headword"]
            k = norm_key(hw)
            cat = r["Category"]
            tier = int(r["Tier"])
            aliases_list = [a.strip() for a in r["Aliases"].split("|") if a.strip()] if r["Aliases"] else []
            dos = dossiers.get(aid, {})

            parts = [f'<h1 class="window">{entry_link(hw)}</h1>']

            # Infobox
            info_rows = [f'<b>Category:</b> {esc(cat)} &middot; <b>ID:</b> {esc(aid)}']
            if aliases_list:
                info_rows.append(f'<b>Also Known As:</b> {esc(", ".join(aliases_list[:10]))}')
            if r["Lexeme"] or r["Transliteration"] or r["Strongs"]:
                lb = []
                if r["Lexeme"]:
                    lb.append(wrap_lexeme(r["Lexeme"]))
                if r["Transliteration"]:
                    lb.append(f'<i>{esc(r["Transliteration"])}</i>')
                if r["Strongs"]:
                    lb.append(f'({esc(r["Strongs"])})')
                info_rows.append(f'<b>Original Language:</b> {" ".join(lb)}')
            if r["Meaning_EN"] or r["Meaning_TC"] or r["ChineseName"]:
                mb = []
                if r["Meaning_EN"]:
                    mb.append(esc(r["Meaning_EN"]))
                if r["ChineseName"]:
                    cn = esc(r["ChineseName"])
                    if r["Meaning_TC"]:
                        cn += f' — {esc(r["Meaning_TC"])}'
                    mb.append(f'[{cn}]')
                info_rows.append(f'<b>Name Meaning (v7):</b> {" ".join(mb)}')
            if r["FirstOccurrence"] or (r["Occurrences"] and int(r["Occurrences"]) > 0):
                ob = []
                if r["FirstOccurrence"]:
                    fb = parse_ref_to_bcvs(r["FirstOccurrence"], abt, max_v)
                    ob.append(f'First: {format_bcv_link(fb) if fb else esc(r["FirstOccurrence"])}')
                if r["Occurrences"] and int(r["Occurrences"]) > 0:
                    ob.append(f'Occurrences: {r["Occurrences"]}&times;')
                info_rows.append(f'<b>Biblical Attestation:</b> {" &middot; ".join(ob)}')

            # ALL GPS coordinates (uncapped multi-site!)
            sites = dos.get("sites", [])
            if sites:
                site_bits = []
                for si, srec in enumerate(sites, 1):
                    if srec.get("Lat") and srec.get("Lng"):
                        lbl = f'{esc(srec["Name"])} ({esc(srec["BL"])}): {esc(srec["Lat"])}, {esc(srec["Lng"])}'
                        site_bits.append(lbl)
                if site_bits:
                    info_rows.append(f'<b>Geographic Coordinates (exlbli):</b> {" ; ".join(site_bits)}')

            parts.append('<div class="abe-infobox"><p>' + '<br/>'.join(info_rows) + '</p></div>')

            # Body from AUTHORED
            key_verse_refs = []
            see_also_links = []
            art_bcvs = set()

            if aid in authored:
                art_data, wc, src_wave = authored[aid]
                authored_mode = "Flagship" if src_wave == "flagship_v1" or tier == 1 else "Authored"
                authored_count += 1
                fparts = art_data.get("parts", [])
                multi_f = len(fparts) > 1
                seen_kv = set()
                parts.append('<div class="abe-body">')
                for fp in fparts:
                    ftag = fp.get("tag", "")
                    fobj = fp.get("content", {})
                    if multi_f:
                        parts.append(f'<h2 class="abe-part">{tag_labels.get(ftag, ftag.title())}</h2>')
                    h_tag = "h3" if multi_f else "h2"
                    if fobj.get("summary"):
                        parts.append(f'<{h_tag}>Overview</{h_tag}><p>{md_inline_to_html(fobj["summary"])}</p>')
                    if fobj.get("etymology_linguistics"):
                        parts.append(f'<{h_tag}>Etymology &amp; Linguistic Background</{h_tag}><p>{md_inline_to_html(fobj["etymology_linguistics"])}</p>')
                    if fobj.get("historical_context"):
                        parts.append(f'<{h_tag}>Historical, Cultural &amp; Archaeological Context</{h_tag}><p>{md_inline_to_html(fobj["historical_context"])}</p>')
                    if fobj.get("canonical_theology"):
                        parts.append(f'<{h_tag}>Canonical &amp; Theological Development</{h_tag}><p>{md_inline_to_html(fobj["canonical_theology"])}</p>')
                    if fobj.get("nuance_and_debates"):
                        parts.append(f'<{h_tag}>Scholarly Nuance &amp; Interpretive Notes</{h_tag}><p>{md_inline_to_html(fobj["nuance_and_debates"])}</p>')
                    if fobj.get("christological_significance"):
                        parts.append(f'<{h_tag}>Christological &amp; Redemptive Significance</{h_tag}><p>{md_inline_to_html(fobj["christological_significance"])}</p>')
                    for vr in fobj.get("key_verses", []):
                        bcvs = parse_ref_to_bcvs(vr, abt, max_v)
                        if bcvs:
                            art_bcvs.update(bcvs)
                            if tuple(bcvs) not in seen_kv:
                                seen_kv.add(tuple(bcvs))
                                key_verse_refs.append(bcvs)
                    for sa in fobj.get("see_also", []):
                        sk = norm_key(sa)
                        if sk in valid_hw_by_key and sk != k:
                            see_also_links.append(valid_hw_by_key[sk])
                parts.append('</div>')
            else:
                authored_mode = "Pending"
                wc = 0

            # ALL biblical bearers & relationships (uncapped!)
            bearers = dos.get("bearers", [])
            rel_html_items = []
            if bearers:
                multi_b = len(bearers) > 1
                for bi, bobj in enumerate(bearers, 1):
                    rels = bobj.get("Relations", {})
                    if not rels and not multi_b:
                        continue
                    rel_chunks = []
                    for rtype, rnames in rels.items():
                        linked = []
                        for rn in rnames:
                            rk = norm_key(rn)
                            if rk in valid_hw_by_key and rk != k:
                                linked.append(entry_link(valid_hw_by_key[rk]))
                            else:
                                linked.append(esc(rn))
                        rel_chunks.append(f'<b>{esc(rtype)}:</b> {", ".join(linked)}')
                    if multi_b:
                        sv = f' [{esc(bobj["SampleVerses"])}]' if bobj.get("SampleVerses") else ""
                        body = "; ".join(rel_chunks) if rel_chunks else "At-large biblical bearer (no recorded family links)"
                        rel_html_items.append(f'<li><b>Bearer #{bi} ({esc(bobj["BP"])}, {esc(bobj["Sex"])}):</b> {body}{sv}</li>')
                    elif rel_chunks:
                        rel_html_items.append(f'<li>{"; ".join(rel_chunks)}</li>')

            if rel_html_items:
                heading = f'Biblical Bearers &amp; Relationships ({len(bearers)} Distinct Individuals)' if len(bearers) > 1 else 'Biblical Relationships'
                parts.append(f'<h2>{heading}</h2><ul>' + "".join(rel_html_items) + '</ul>')

            # Union existing index BCVs with newly authored key_verses BCVs
            try:
                existing_bcvs = set(ast.literal_eval(r["References"])) if r.get("References") else set()
            except Exception:
                existing_bcvs = set()
            all_bcvs = sorted((existing_bcvs | art_bcvs) & valid_bcvs)

            # Fallback key verses from all_bcvs if key_verse_refs is empty
            if not key_verse_refs and all_bcvs:
                for bcv in all_bcvs[:4]:
                    key_verse_refs.append([bcv])

            # Verbatim ABT Scripture Quotations
            kv_labels = []
            if key_verse_refs:
                q_items = []
                for bcv_list in key_verse_refs:
                    ref_html = format_bcv_link(bcv_list)
                    vtexts = [abt[x] for x in bcv_list if x in abt]
                    if not vtexts:
                        continue
                    abt_quotes_total += len(vtexts)
                    b0, c0, v0 = bcv_list[0]
                    _, c1, v1 = bcv_list[-1]
                    lbl = f"{BOOK_ABBR[b0]} {c0}:{v0}" if len(bcv_list) == 1 else (
                        f"{BOOK_ABBR[b0]} {c0}:{v0}-{v1}" if c0 == c1 else f"{BOOK_ABBR[b0]} {c0}:{v0}-{c1}:{v1}"
                    )
                    kv_labels.append(lbl)
                    q_items.append(f'<li><b>{ref_html} (ABT):</b> &ldquo;{esc(" ".join(vtexts))}&rdquo;</li>')
                if q_items:
                    parts.append('<h2>Key Scripture Passages (ABT)</h2><ul>' + "".join(q_items) + '</ul>')

            # See Also
            if see_also_links:
                dedup_sa = list(dict.fromkeys(see_also_links))
                sa_html = " &middot; ".join(entry_link(x) for x in dedup_sa)
                parts.append(f'<p class="abe-seealso"><b>See Also:</b> {sa_html}</p>')

            full_html = "".join(parts)
            plain_wc = len(re.sub(r"<[^>]+>", " ", full_html).split())

            writer.writerow({
                "ID": aid,
                "Headword": hw,
                "Aliases": r["Aliases"],
                "Category": cat,
                "Tier": tier,
                "AuthoredMode": authored_mode,
                "WordCount": plain_wc,
                "Lexeme": r["Lexeme"],
                "Transliteration": r["Transliteration"],
                "Strongs": r["Strongs"],
                "Meaning_EN": r["Meaning_EN"],
                "Meaning_TC": r["Meaning_TC"],
                "ChineseName": r["ChineseName"],
                "Lat": r["Lat"],
                "Lng": r["Lng"],
                "KeyVerses": "; ".join(kv_labels),
                "ContentHTML": full_html,
            })

            # Update index row References & Passages
            r["References"] = str(all_bcvs)
            r["Passages"] = format_passages_compact(all_bcvs, valid_bcvs, max_v)
            updated_idx_rows.append(r)

            abe_batch.append((aid, full_html))
            idx_batch.append((aid, hw, k, 0, cat, tier, r["Lat"], r["Lng"]))
            for al in aliases_list:
                ak = norm_key(al)
                if ak and ak != k:
                    idx_batch.append((aid, al, ak, 1, cat, tier, r["Lat"], r["Lng"]))

            if len(abe_batch) >= 2000:
                cur_out.executemany("INSERT INTO ABE (path, content) VALUES (?, ?)", abe_batch)
                cur_out.executemany(
                    "INSERT INTO ABE_INDEX (path, headword, norm_key, is_alias, category, tier, lat, lng) VALUES (?,?,?,?,?,?,?,?)",
                    idx_batch,
                )
                abe_batch.clear()
                idx_batch.clear()

        if abe_batch:
            cur_out.executemany("INSERT INTO ABE (path, content) VALUES (?, ?)", abe_batch)
            cur_out.executemany(
                "INSERT INTO ABE_INDEX (path, headword, norm_key, is_alias, category, tier, lat, lng) VALUES (?,?,?,?,?,?,?,?)",
                idx_batch,
            )

    cur_out.execute("CREATE INDEX idx_abe_norm ON ABE_INDEX(norm_key)")
    cur_out.execute("CREATE INDEX idx_abe_hw ON ABE_INDEX(headword)")
    cur_out.execute("CREATE INDEX idx_abe_cat ON ABE_INDEX(category)")
    conn_out.commit()
    conn_out.close()

    # Rewrite encyclopedia_index.tsv with updated References & Passages
    idx_fields = list(idx_rows[0].keys())
    with open(ENC_DIR / "encyclopedia_index.tsv", "w", encoding="utf-8", newline="") as f_idx:
        w = csv.DictWriter(f_idx, fieldnames=idx_fields, delimiter="\t", extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(updated_idx_rows)

    print(f"\n=== FINAL ASSEMBLY COMPLETE ===")
    print(f"  encyclopedia_index.tsv: {len(updated_idx_rows)} rows ({os.path.getsize(ENC_DIR / 'encyclopedia_index.tsv')/1e6:.2f} MB)")
    print(f"  ABE.tsv:                {out_tsv_path} ({os.path.getsize(out_tsv_path)/1e6:.2f} MB)")
    print(f"  ABE.data:               {out_db_path} ({os.path.getsize(out_db_path)/1e6:.2f} MB)")
    print(f"  Freshly authored:       {authored_count}/{len(idx_rows)} (0% legacy copy: {authored_count == len(idx_rows)})")
    print(f"  Verbatim ABT quotes:    {abt_quotes_total}")


if __name__ == "__main__":
    main()
