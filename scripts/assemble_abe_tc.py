#!/usr/bin/env python3
"""
Assemble the Complete Traditional Chinese Accord Bible Encyclopedia (ABE-TC):
  - /home/eliran/dev/biblematedata-data-custom/Encyclopedia/ABE-TC.tsv
  - /home/eliran/dev/biblematedata-data-custom/Encyclopedia/ABE-TC.data (SQLite)
  - /home/eliran/dev/biblematedata-data-custom/Encyclopedia/encyclopedia_index_tc.tsv

Requirements strictly enforced:
  1. Verbatim ABT-TC Scripture quotations from tc_translation.tsv (同心聖經譯本（中文繁體版）).
  2. Standardized ABT_TC people/places/divine names from bible-names v7 name_categories.tsv.
  3. All language-specific HTML labels, book abbreviations, and searchEntry("ABE-TC", ...) links adapted.
  4. All non-language-specific HTML tags (<h1 class="window">, <div class="abe-infobox">, <div class="abe-body">,
     <heb>, <grk>, onclick="bcv(...)", GPS coordinates, Strong's, BP/BL IDs) preserved verbatim.
"""

import ast
import csv
import html
import json
import os
import re
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

csv.field_size_limit(sys.maxsize)

WORKSPACE = Path("/home/eliran/dev/biblematedata-data-custom")
ENC_DIR = WORKSPACE / "Encyclopedia"
SCRIPTS_DIR = WORKSPACE / "scripts"
PIPELINE_DB = SCRIPTS_DIR / "abe_pipeline.sqlite"
ABT_TC_TSV = Path(
    "/home/eliran/dev/LXX-Rahlfs-1935/29_Traditional_Chinese_Translation_HebrewOT_GreekNT_Gemini/outputs/tc_translation.tsv"
)
V7_CATEGORIES = Path("/home/eliran/dev/bible-names/v7_additional_features/name_categories.tsv")
EXLB_DB = Path("/home/eliran/accordbible/data/data/exlb3.data")

BOOK_ABBR_TC = {
    1: "創", 2: "出", 3: "利", 4: "民", 5: "申",
    6: "書", 7: "士", 8: "得", 9: "撒上", 10: "撒下",
    11: "王上", 12: "王下", 13: "代上", 14: "代下", 15: "拉",
    16: "尼", 17: "斯", 18: "伯", 19: "詩", 20: "箴",
    21: "傳", 22: "歌", 23: "賽", 24: "耶", 25: "哀",
    26: "結", 27: "但", 28: "何", 29: "珥", 30: "摩",
    31: "俄", 32: "拿", 33: "彌", 34: "鴻", 35: "哈",
    36: "番", 37: "該", 38: "亞", 39: "瑪",
    40: "太", 41: "可", 42: "路", 43: "約", 44: "徒",
    45: "羅", 46: "林前", 47: "林後", 48: "加", 49: "弗",
    50: "腓", 51: "西", 52: "帖前", 53: "帖後", 54: "提前",
    55: "提後", 56: "多", 57: "門", 58: "來", 59: "雅",
    60: "彼前", 61: "彼後", 62: "約一", 63: "約二", 64: "約三",
    65: "猶", 66: "啟",
}

BOOK_ABBR_EN = {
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
NAME_TO_BOOK = {v.lower(): k for k, v in BOOK_ABBR_EN.items()}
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

CAT_TC = {
    "Bible Book": "聖經書卷",
    "Person": "聖經人物",
    "Location": "聖經地名",
    "People & Nation": "民族與群體",
    "Divine Name & Title": "神聖稱號",
    "Theology & Doctrine": "神學與教義",
    "Worship, Law & Institutions": "敬拜、律法與制度",
    "History, Culture & Daily Life": "歷史、文化與日常生活",
    "Flora, Fauna & Realia": "動植物與聖經實物",
    "Language, Text & Canon": "語言、文本與正典",
}

REL_TC = {
    "Father": "父親",
    "Mother": "母親",
    "Husband": "丈夫",
    "Wife / Concubine": "妻子／妾",
    "Son": "兒子",
    "Daughter": "女兒",
    "Brother": "兄弟",
    "Sister": "姊妹",
    "Half-brother [same father]": "同父異母兄弟",
    "Half-sister [same father]": "同父異母姊妹",
    "Half-brother [same mother]": "同母異父兄弟",
    "Half-sister [same mother]": "同母異父姊妹",
}

SEX_TC = {"M": "男", "F": "女"}

TAG_LABELS_TC = {
    "ot_books": "舊約書卷",
    "nt_books": "新約書卷",
    "people": "聖經人物",
    "locations": "地理與歷史",
    "theology": "神學教義",
    "worship_canon": "敬拜、律法與正典",
}


def norm_key(s: str) -> str:
    s = html.unescape(s or "").strip()
    s = re.sub(r"\s*\([^)]*\)\s*$", "", s)
    s = re.sub(r"['’`]", "", s)
    s = re.sub(r"[-–—_/]+", " ", s)
    s = re.sub(r"[^a-zA-Z0-9\s]", "", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def load_abt_tc():
    abt = {}
    max_v = defaultdict(int)
    with open(ABT_TC_TSV, "r", encoding="utf-8") as f:
        r = csv.reader(f, delimiter="\t")
        next(r)
        for row in r:
            b, c, v = int(row[0]), int(row[1]), int(row[2])
            abt[(b, c, v)] = row[3].strip()
            if v > max_v[(b, c)]:
                max_v[(b, c)] = v
    return abt, max_v


def load_exlbli_tc():
    conn = sqlite3.connect(str(EXLB_DB))
    m = {path: loc for path, loc in conn.execute("SELECT path, location FROM exlbli_tc")}
    conn.close()
    return m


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


def format_passages_tc(bcvs, valid_bcvs, max_v):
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
        abbr = BOOK_ABBR_TC[b]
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
    return "；".join(parts)


def format_bcv_link_tc(bcvs):
    if not bcvs:
        return ""
    b, c1, v1 = bcvs[0]
    _, c2, v2 = bcvs[-1]
    abbr = BOOK_ABBR_TC[b]
    if len(bcvs) == 1:
        return f'<ref onclick="bcv({b},{c1},{v1})">{abbr} {c1}:{v1}</ref>'
    if c1 == c2:
        return f'<ref onclick="bcv({b},{c1},{v1},{c2},{v2})">{abbr} {c1}:{v1}-{v2}</ref>'
    return f'<ref onclick="bcv({b},{c1},{v1},{c2},{v2})">{abbr} {c1}:{v1}-{c2}:{v2}</ref>'


def esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def md_inline_to_html(s: str) -> str:
    t = esc(s)
    t = re.sub(r"\*\*([^\*]+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<!\*)\*([^\*]+?)\*(?!\*)", r"<i>\1</i>", t)
    return t


def entry_link_tc(headword_tc: str) -> str:
    safe_js = headword_tc.replace("\\", "\\\\").replace('"', '&quot;').replace("'", "\\'")
    return f"<ref onclick='searchEntry(\"ABE-TC\", \"{safe_js}\")'>{esc(headword_tc)}</ref>"


def wrap_lexeme(lex: str) -> str:
    if not lex:
        return ""
    if any("\u0590" <= ch <= "\u05ff" for ch in lex):
        return f"<heb>{esc(lex)}</heb>"
    if any("\u0370" <= ch <= "\u03ff" or "\u1f00" <= ch <= "\u1fff" for ch in lex):
        return f"<grk>{esc(lex)}</grk>"
    return esc(lex)


def main():
    print("Loading ABT-TC (tc_translation.tsv)...")
    abt_tc, max_v = load_abt_tc()
    valid_bcvs = set(abt_tc.keys())
    print(f"  Loaded {len(abt_tc)} ABT-TC verses")

    exlbli_tc_names = load_exlbli_tc()

    v7_en_to_tc = {}
    with open(V7_CATEGORIES, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            en = (r.get("ABT_EN") or "").strip()
            tc = (r.get("ABT_TC") or "").strip()
            if en and tc and en not in v7_en_to_tc:
                v7_en_to_tc[en] = tc

    idx_rows = list(
        csv.DictReader(open(ENC_DIR / "encyclopedia_index.tsv", encoding="utf-8"), delimiter="\t")
    )
    conn_p = sqlite3.connect(str(PIPELINE_DB))
    dossiers = {r[0]: json.loads(r[1]) for r in conn_p.execute("SELECT id, dossier_json FROM DOSSIERS")}
    authored_en = {r[0]: json.loads(r[1]) for r in conn_p.execute("SELECT id, article_json FROM AUTHORED")}
    authored_tc = {
        r[0]: (r[1], r[2], json.loads(r[3]), r[4], r[5])
        for r in conn_p.execute("SELECT id, headword_en, headword_tc, article_tc_json, char_count, source_wave FROM AUTHORED_TC")
    }
    conn_p.close()
    print(f"  Index={len(idx_rows)}, AUTHORED_TC={len(authored_tc)}")

    # Build lookup: norm_key(EN) -> headword_tc (for 100% valid internal links!)
    en_key_to_tc_hw = {}
    for r in idx_rows:
        aid = r["ID"]
        hw_en = r["Headword"]
        hw_tc = authored_tc[aid][1] if aid in authored_tc else (v7_en_to_tc.get(hw_en) or hw_en)
        en_key_to_tc_hw[norm_key(hw_en)] = hw_tc

    out_tsv_path = ENC_DIR / "ABE-TC.tsv"
    out_db_path = ENC_DIR / "ABE-TC.data"
    out_idx_tc_path = ENC_DIR / "encyclopedia_index_tc.tsv"
    if out_db_path.exists():
        out_db_path.unlink()

    conn_out = sqlite3.connect(str(out_db_path))
    cur_out = conn_out.cursor()
    cur_out.execute("CREATE TABLE ABE (path TEXT PRIMARY KEY, content TEXT)")
    cur_out.execute(
        "CREATE TABLE ABE_INDEX ("
        "path TEXT, headword TEXT, headword_en TEXT, norm_key TEXT, is_alias INTEGER, "
        "category TEXT, tier INTEGER, lat TEXT, lng TEXT)"
    )

    tsv_fields = [
        "ID", "Headword_TC", "Headword_EN", "Aliases", "Category_TC", "Category_EN",
        "Tier", "AuthoredMode", "CharCount",
        "Lexeme", "Transliteration", "Strongs", "Meaning_TC", "Meaning_EN",
        "Lat", "Lng", "KeyVerses_TC", "ContentHTML",
    ]
    idx_tc_fields = [
        "ID", "Headword_TC", "Headword_EN", "Aliases", "Category_TC", "Category_EN",
        "Tier", "Lexeme", "Transliteration", "Strongs", "Meaning_TC", "Meaning_EN",
        "FirstOccurrence", "Occurrences", "ExlblIDs", "Lat", "Lng",
        "PersonIDs", "RelationshipCount", "References", "Passages_TC",
    ]

    abt_tc_quotes_total = 0
    translated_count = 0
    idx_tc_rows = []

    with open(out_tsv_path, "w", encoding="utf-8", newline="") as f_tsv:
        writer = csv.DictWriter(f_tsv, fieldnames=tsv_fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()

        abe_batch = []
        idx_batch = []

        for r in idx_rows:
            aid = r["ID"]
            hw_en = r["Headword"]
            k_en = norm_key(hw_en)
            cat_en = r["Category"]
            cat_tc = CAT_TC.get(cat_en, cat_en)
            tier = int(r["Tier"])
            aliases_list = [a.strip() for a in r["Aliases"].split("|") if a.strip()] if r["Aliases"] else []
            dos = dossiers.get(aid, {})

            if aid in authored_tc:
                _, hw_tc, tc_obj, _, _ = authored_tc[aid]
                translated_count += 1
                authored_mode = "Flagship" if tier == 1 else "Authored"
            else:
                hw_tc = v7_en_to_tc.get(hw_en) or hw_en
                tc_obj = {"parts": []}
                authored_mode = "Pending"

            parts = [f'<h1 class="window">{entry_link_tc(hw_tc)}</h1>']

            # Infobox (Traditional Chinese labels; non-language-specific tags/data preserved!)
            info_rows = [f'<b>分類：</b>{esc(cat_tc)} &middot; <b>編號：</b>{esc(aid)} &middot; <b>英文詞條：</b>{esc(hw_en)}']
            if aliases_list:
                info_rows.append(f'<b>別稱：</b>{esc("、".join(aliases_list[:10]))}')
            if r["Lexeme"] or r["Transliteration"] or r["Strongs"]:
                lb = []
                if r["Lexeme"]:
                    lb.append(wrap_lexeme(r["Lexeme"]))
                if r["Transliteration"]:
                    lb.append(f'<i>{esc(r["Transliteration"])}</i>')
                if r["Strongs"]:
                    lb.append(f'({esc(r["Strongs"])})')
                info_rows.append(f'<b>原文語言：</b>{" ".join(lb)}')
            if r["Meaning_TC"] or r["Meaning_EN"]:
                mb = []
                if r["Meaning_TC"]:
                    mb.append(esc(r["Meaning_TC"]))
                if r["Meaning_EN"]:
                    mb.append(f'（{esc(r["Meaning_EN"])}）')
                info_rows.append(f'<b>名字含義（v7）：</b>{"".join(mb)}')
            if r["FirstOccurrence"] or (r["Occurrences"] and int(r["Occurrences"]) > 0):
                ob = []
                if r["FirstOccurrence"]:
                    fb = parse_ref_to_bcvs(r["FirstOccurrence"], abt_tc, max_v)
                    ob.append(f'首見：{format_bcv_link_tc(fb) if fb else esc(r["FirstOccurrence"])}')
                if r["Occurrences"] and int(r["Occurrences"]) > 0:
                    ob.append(f'出現次數：{r["Occurrences"]} 次')
                info_rows.append(f'<b>聖經記載：</b>{" &middot; ".join(ob)}')

            sites = dos.get("sites", [])
            if sites:
                site_bits = []
                for srec in sites:
                    if srec.get("Lat") and srec.get("Lng"):
                        sname_tc = exlbli_tc_names.get(srec["BL"]) or v7_en_to_tc.get(srec["Name"]) or srec["Name"]
                        site_bits.append(f'{esc(sname_tc)} ({esc(srec["BL"])})：{esc(srec["Lat"])}, {esc(srec["Lng"])}')
                if site_bits:
                    info_rows.append(f'<b>地理坐標（exlbli）：</b>{"；".join(site_bits)}')

            parts.append('<div class="abe-infobox"><p>' + '<br/>'.join(info_rows) + '</p></div>')

            # Body sections (Traditional Chinese)
            tc_parts = tc_obj.get("parts", [])
            if tc_parts:
                multi_f = len(tc_parts) > 1
                parts.append('<div class="abe-body">')
                for fp in tc_parts:
                    ftag = fp.get("tag", "")
                    if multi_f:
                        parts.append(f'<h2 class="abe-part">{TAG_LABELS_TC.get(ftag, esc(ftag))}</h2>')
                    h_tag = "h3" if multi_f else "h2"
                    if fp.get("summary"):
                        parts.append(f'<{h_tag}>概覽</{h_tag}><p>{md_inline_to_html(fp["summary"])}</p>')
                    if fp.get("etymology_linguistics"):
                        parts.append(f'<{h_tag}>詞源與語言背景</{h_tag}><p>{md_inline_to_html(fp["etymology_linguistics"])}</p>')
                    if fp.get("historical_context"):
                        parts.append(f'<{h_tag}>歷史、文化與考古背景</{h_tag}><p>{md_inline_to_html(fp["historical_context"])}</p>')
                    if fp.get("canonical_theology"):
                        parts.append(f'<{h_tag}>正典與神學發展</{h_tag}><p>{md_inline_to_html(fp["canonical_theology"])}</p>')
                    if fp.get("nuance_and_debates"):
                        parts.append(f'<{h_tag}>學術細微辨析與詮釋筆記</{h_tag}><p>{md_inline_to_html(fp["nuance_and_debates"])}</p>')
                    if fp.get("christological_significance"):
                        parts.append(f'<{h_tag}>基督論與救贖意義</{h_tag}><p>{md_inline_to_html(fp["christological_significance"])}</p>')
                parts.append('</div>')

            # Uncapped Biblical Bearers & Relationships (localized!)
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
                        rtype_tc = REL_TC.get(rtype, rtype)
                        linked = []
                        for rn in rnames:
                            rk = norm_key(rn)
                            if rk in en_key_to_tc_hw and rk != k_en:
                                linked.append(entry_link_tc(en_key_to_tc_hw[rk]))
                            else:
                                linked.append(esc(v7_en_to_tc.get(rn, rn)))
                        rel_chunks.append(f'<b>{esc(rtype_tc)}：</b>{"、".join(linked)}')
                    if multi_b:
                        sex_lbl = SEX_TC.get(bobj.get("Sex", ""), bobj.get("Sex", ""))
                        body = "；".join(rel_chunks) if rel_chunks else "聖經記載之同名人物（無明確家譜親屬記錄）"
                        rel_html_items.append(f'<li><b>第 {bi} 位（{esc(bobj["BP"])}，{esc(sex_lbl)}）：</b>{body}</li>')
                    elif rel_chunks:
                        rel_html_items.append(f'<li>{"；".join(rel_chunks)}</li>')

            if rel_html_items:
                heading = f'聖經同名人物與關係（共 {len(bearers)} 位）' if len(bearers) > 1 else '聖經人物關係'
                parts.append(f'<h2>{heading}</h2><ul>' + "".join(rel_html_items) + '</ul>')

            # Key Scripture Passages (100% Verbatim ABT-TC from tc_translation.tsv!)
            en_art = authored_en.get(aid, {})
            key_verse_refs = []
            see_also_tc = []
            seen_kv = set()
            for ep in en_art.get("parts", []):
                ec = ep.get("content", {})
                for vr in ec.get("key_verses", []):
                    bcvs = parse_ref_to_bcvs(vr, abt_tc, max_v)
                    if bcvs and tuple(bcvs) not in seen_kv:
                        seen_kv.add(tuple(bcvs))
                        key_verse_refs.append(bcvs)
                for sa in ec.get("see_also", []):
                    sk = norm_key(sa)
                    if sk in en_key_to_tc_hw and sk != k_en:
                        see_also_tc.append(en_key_to_tc_hw[sk])

            try:
                all_bcvs = [x for x in ast.literal_eval(r["References"]) if x in valid_bcvs]
            except Exception:
                all_bcvs = []

            if not key_verse_refs and all_bcvs:
                for bcv in all_bcvs[:4]:
                    key_verse_refs.append([bcv])

            kv_labels_tc = []
            if key_verse_refs:
                q_items = []
                for bcv_list in key_verse_refs:
                    ref_html = format_bcv_link_tc(bcv_list)
                    vtexts = [abt_tc[x] for x in bcv_list if x in abt_tc]
                    if not vtexts:
                        continue
                    abt_tc_quotes_total += len(vtexts)
                    b0, c0, v0 = bcv_list[0]
                    _, c1, v1 = bcv_list[-1]
                    abbr = BOOK_ABBR_TC[b0]
                    lbl = f"{abbr} {c0}:{v0}" if len(bcv_list) == 1 else (
                        f"{abbr} {c0}:{v0}-{v1}" if c0 == c1 else f"{abbr} {c0}:{v0}-{c1}:{v1}"
                    )
                    kv_labels_tc.append(lbl)
                    q_items.append(f'<li><b>{ref_html}（ABT-TC）：</b>「{esc("".join(vtexts))}」</li>')
                if q_items:
                    parts.append('<h2>聖經經文選錄（同心聖經譯本 ABT-TC）</h2><ul>' + "".join(q_items) + '</ul>')

            # See Also
            if see_also_tc:
                dedup_sa = list(dict.fromkeys(see_also_tc))
                sa_html = " &middot; ".join(entry_link_tc(x) for x in dedup_sa)
                parts.append(f'<p class="abe-seealso"><b>參見：</b>{sa_html}</p>')

            full_html = "".join(parts)
            plain_cc = len(re.sub(r"<[^>]+>", "", full_html).strip())

            writer.writerow({
                "ID": aid,
                "Headword_TC": hw_tc,
                "Headword_EN": hw_en,
                "Aliases": r["Aliases"],
                "Category_TC": cat_tc,
                "Category_EN": cat_en,
                "Tier": tier,
                "AuthoredMode": authored_mode,
                "CharCount": plain_cc,
                "Lexeme": r["Lexeme"],
                "Transliteration": r["Transliteration"],
                "Strongs": r["Strongs"],
                "Meaning_TC": r["Meaning_TC"],
                "Meaning_EN": r["Meaning_EN"],
                "Lat": r["Lat"],
                "Lng": r["Lng"],
                "KeyVerses_TC": "；".join(kv_labels_tc),
                "ContentHTML": full_html,
            })

            idx_tc_rows.append({
                "ID": aid,
                "Headword_TC": hw_tc,
                "Headword_EN": hw_en,
                "Aliases": r["Aliases"],
                "Category_TC": cat_tc,
                "Category_EN": cat_en,
                "Tier": tier,
                "Lexeme": r["Lexeme"],
                "Transliteration": r["Transliteration"],
                "Strongs": r["Strongs"],
                "Meaning_TC": r["Meaning_TC"],
                "Meaning_EN": r["Meaning_EN"],
                "FirstOccurrence": r["FirstOccurrence"],
                "Occurrences": r["Occurrences"],
                "ExlblIDs": r["ExlblIDs"],
                "Lat": r["Lat"],
                "Lng": r["Lng"],
                "PersonIDs": r["PersonIDs"],
                "RelationshipCount": r["RelationshipCount"],
                "References": str(all_bcvs),
                "Passages_TC": format_passages_tc(all_bcvs, valid_bcvs, max_v),
            })

            abe_batch.append((aid, full_html))
            idx_batch.append((aid, hw_tc, hw_en, hw_tc.lower(), 0, cat_tc, tier, r["Lat"], r["Lng"]))
            idx_batch.append((aid, hw_en, hw_en, k_en, 1, cat_tc, tier, r["Lat"], r["Lng"]))
            for al in aliases_list:
                ak = norm_key(al)
                if ak and ak != k_en:
                    idx_batch.append((aid, al, hw_en, ak, 1, cat_tc, tier, r["Lat"], r["Lng"]))

            if len(abe_batch) >= 2000:
                cur_out.executemany("INSERT INTO ABE (path, content) VALUES (?, ?)", abe_batch)
                cur_out.executemany(
                    "INSERT INTO ABE_INDEX (path, headword, headword_en, norm_key, is_alias, category, tier, lat, lng) VALUES (?,?,?,?,?,?,?,?,?)",
                    idx_batch,
                )
                abe_batch.clear()
                idx_batch.clear()

        if abe_batch:
            cur_out.executemany("INSERT INTO ABE (path, content) VALUES (?, ?)", abe_batch)
            cur_out.executemany(
                "INSERT INTO ABE_INDEX (path, headword, headword_en, norm_key, is_alias, category, tier, lat, lng) VALUES (?,?,?,?,?,?,?,?,?)",
                idx_batch,
            )

    cur_out.execute("CREATE INDEX idx_abetc_norm ON ABE_INDEX(norm_key)")
    cur_out.execute("CREATE INDEX idx_abetc_hw ON ABE_INDEX(headword)")
    cur_out.execute("CREATE INDEX idx_abetc_cat ON ABE_INDEX(category)")
    conn_out.commit()
    conn_out.close()

    with open(out_idx_tc_path, "w", encoding="utf-8", newline="") as f_idx:
        w = csv.DictWriter(f_idx, fieldnames=idx_tc_fields, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(idx_tc_rows)

    print(f"\n=== ABE-TC ASSEMBLY COMPLETE ===")
    print(f"  encyclopedia_index_tc.tsv: {len(idx_tc_rows)} rows ({os.path.getsize(out_idx_tc_path)/1e6:.2f} MB)")
    print(f"  ABE-TC.tsv:                {out_tsv_path} ({os.path.getsize(out_tsv_path)/1e6:.2f} MB)")
    print(f"  ABE-TC.data:               {out_db_path} ({os.path.getsize(out_db_path)/1e6:.2f} MB)")
    print(f"  Translated entries:        {translated_count}/{len(idx_rows)}")
    print(f"  Verbatim ABT-TC quotes:    {abt_tc_quotes_total}")


if __name__ == "__main__":
    main()
