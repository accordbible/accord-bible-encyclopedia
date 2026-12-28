#!/usr/bin/env python3
"""
Step 1 (v2): Build the Upgraded Master Canonical Topic Index, Gap Topics,
References/Passages Verse Index, and Resumable Dossier + Checkpoint SQLite DB
for the Accord Bible Encyclopedia (ABE).

Key guarantees:
  1. 100% exact coverage of all 2,753 unique ABT_EN names from bible-names v7 name_categories.tsv.
  2. 100+ modern Bible-study gap topics (archaeology, manuscripts, hermeneutics, biblical theology, practical life).
  3. Uncapped multi-bearer (biblePeople.data / exlbp) and multi-site (exlbl / exlbli) disambiguation dossiers.
  4. References (strict sorted list of single (b,c,v) tuples) and Passages (compact ranges) on every index row.
  5. Resumable SQLite checkpoint DB (scripts/abe_pipeline.sqlite) pre-seeded with the 278 existing flagship essays.
"""

import csv
import glob
import html
import json
import os
import re
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

WORKSPACE = Path("/home/eliran/dev/biblematedata-data-custom")
ENC_DIR = WORKSPACE / "Encyclopedia"
SCRIPTS_DIR = WORKSPACE / "scripts"

DICT_DB = Path("/home/eliran/accordbible/data/data/dictionary.data")
ENC_DB = Path("/home/eliran/accordbible/data/data/encyclopedia.data")
EXLB_DB = Path("/home/eliran/accordbible/data/data/exlb3.data")
PEOPLE_DB = Path("/home/eliran/accordbible/data/data/biblePeople.data")
V7_MASTER = Path("/home/eliran/dev/bible-names/word_name_map_master_v7.tsv")
V7_CATEGORIES = Path("/home/eliran/dev/bible-names/v7_additional_features/name_categories.tsv")
V7_ALIASES = Path("/home/eliran/dev/bible-names/v7_additional_features/name_aliases.tsv")
REFINED_TSV = Path(
    "/home/eliran/dev/LXX-Rahlfs-1935/28_Refine_Translation_HebrewOT_GreekNT_Gemini/outputs/refined.tsv"
)
PIPELINE_DB = SCRIPTS_DIR / "abe_pipeline.sqlite"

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

BIBLE_BOOKS = [
    "Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy",
    "Joshua", "Judges", "Ruth", "1 Samuel", "2 Samuel",
    "1 Kings", "2 Kings", "1 Chronicles", "2 Chronicles", "Ezra",
    "Nehemiah", "Esther", "Job", "Psalms", "Proverbs",
    "Ecclesiastes", "Song of Solomon", "Isaiah", "Jeremiah", "Lamentations",
    "Ezekiel", "Daniel", "Hosea", "Joel", "Amos",
    "Obadiah", "Jonah", "Micah", "Nahum", "Habakkuk",
    "Zephaniah", "Haggai", "Zechariah", "Malachi",
    "Matthew", "Mark", "Luke", "John", "Acts",
    "Romans", "1 Corinthians", "2 Corinthians", "Galatians", "Ephesians",
    "Philippians", "Colossians", "1 Thessalonians", "2 Thessalonians", "1 Timothy",
    "2 Timothy", "Titus", "Philemon", "Hebrews", "James",
    "1 Peter", "2 Peter", "1 John", "2 John", "3 John",
    "Jude", "Revelation",
]
BIBLE_BOOKS_NORM = {b.lower(): b for b in BIBLE_BOOKS}

# Curated modern Bible-study gap topics (beyond 19th-century reference works)
GAP_TOPICS = [
    # Archaeology & Inscriptions
    ("Tel Dan Stele", "History, Culture & Daily Life"),
    ("Mesha Stele", "History, Culture & Daily Life"),
    ("Cyrus Cylinder", "History, Culture & Daily Life"),
    ("Ketef Hinnom Silver Scrolls", "Language, Text & Canon"),
    ("Siloam Inscription", "History, Culture & Daily Life"),
    ("Lachish Letters", "History, Culture & Daily Life"),
    ("Pilate Stone", "History, Culture & Daily Life"),
    ("Caiaphas Ossuary", "History, Culture & Daily Life"),
    ("Gallio Inscription", "History, Culture & Daily Life"),
    ("Merneptah Stele", "History, Culture & Daily Life"),
    ("Black Obelisk of Shalmaneser III", "History, Culture & Daily Life"),
    ("Sennacherib Prism", "History, Culture & Daily Life"),
    ("Gezer Calendar", "History, Culture & Daily Life"),
    ("Ugarit", "Location"),
    ("Qumran", "Location"),
    ("Nag Hammadi", "Language, Text & Canon"),
    ("Biblical Archaeology", "History, Culture & Daily Life"),
    # Manuscripts, Canon & Second Temple
    ("Codex Sinaiticus", "Language, Text & Canon"),
    ("Codex Vaticanus", "Language, Text & Canon"),
    ("Codex Alexandrinus", "Language, Text & Canon"),
    ("Papyrus P52", "Language, Text & Canon"),
    ("Aleppo Codex", "Language, Text & Canon"),
    ("Leningrad Codex", "Language, Text & Canon"),
    ("Targums", "Language, Text & Canon"),
    ("Midrash", "Language, Text & Canon"),
    ("Pesher", "Language, Text & Canon"),
    ("Halakha", "Worship, Law & Institutions"),
    ("Haggadah", "Worship, Law & Institutions"),
    ("Intertestamental Period", "History, Culture & Daily Life"),
    ("Second Temple Judaism", "History, Culture & Daily Life"),
    ("Diaspora Judaism", "History, Culture & Daily Life"),
    ("Hellenization", "History, Culture & Daily Life"),
    ("Maccabean Revolt", "History, Culture & Daily Life"),
    ("Hasmonean Dynasty", "History, Culture & Daily Life"),
    ("Herodian Dynasty", "History, Culture & Daily Life"),
    ("Pax Romana", "History, Culture & Daily Life"),
    ("Roman Crucifixion", "History, Culture & Daily Life"),
    ("Honor and Shame", "History, Culture & Daily Life"),
    ("Patronage", "History, Culture & Daily Life"),
    ("Greco-Roman Rhetoric", "Language, Text & Canon"),
    ("Ancient Near Eastern Treaties", "History, Culture & Daily Life"),
    ("Suzerain-Vassal Covenant", "Theology & Doctrine"),
    ("Nabataeans", "People & Nation"),
    ("Hittite Empire", "People & Nation"),
    ("Neo-Assyrian Empire", "People & Nation"),
    ("Neo-Babylonian Empire", "People & Nation"),
    ("Persian Empire", "People & Nation"),
    ("Roman Empire", "People & Nation"),
    # Hermeneutics & Literary Methods
    ("Biblical Theology", "Theology & Doctrine"),
    ("Covenant Theology", "Theology & Doctrine"),
    ("Redemptive History", "Theology & Doctrine"),
    ("Already and Not Yet", "Theology & Doctrine"),
    ("Synoptic Problem", "Language, Text & Canon"),
    ("New Perspective on Paul", "Theology & Doctrine"),
    ("Chiasm", "Language, Text & Canon"),
    ("Inclusio", "Language, Text & Canon"),
    ("Intertextuality", "Language, Text & Canon"),
    ("Exegesis", "Language, Text & Canon"),
    ("Eisegesis", "Language, Text & Canon"),
    ("Grammatical-Historical Method", "Language, Text & Canon"),
    ("Canonical Criticism", "Language, Text & Canon"),
    ("Narrative Criticism", "Language, Text & Canon"),
    ("Rhetorical Criticism", "Language, Text & Canon"),
    ("Biblical Chronology", "History, Culture & Daily Life"),
    ("Biblical Geography", "Location"),
    ("Divine Council", "Theology & Doctrine"),
    ("Temple Cosmology", "Theology & Doctrine"),
    # Systematic & Practical Biblical Studies
    ("Imago Dei", "Theology & Doctrine"),
    ("Missio Dei", "Theology & Doctrine"),
    ("Union with Christ", "Theology & Doctrine"),
    ("Penal Substitution", "Theology & Doctrine"),
    ("Christus Victor", "Theology & Doctrine"),
    ("Perseverance of the Saints", "Theology & Doctrine"),
    ("Christology", "Theology & Doctrine"),
    ("Pneumatology", "Theology & Doctrine"),
    ("Soteriology", "Theology & Doctrine"),
    ("Ecclesiology", "Theology & Doctrine"),
    ("Hamartiology", "Theology & Doctrine"),
    ("Bibliology", "Theology & Doctrine"),
    ("Angelology", "Theology & Doctrine"),
    ("Demonology", "Theology & Doctrine"),
    ("Theodicy", "Theology & Doctrine"),
    ("Lament", "Worship, Law & Institutions"),
    ("Spiritual Formation", "Theology & Doctrine"),
    ("Spiritual Warfare", "Theology & Doctrine"),
    ("Biblical Justice", "Theology & Doctrine"),
    ("Creation Care", "Theology & Doctrine"),
    ("Hospitality", "Worship, Law & Institutions"),
    ("Work and Vocation", "Theology & Doctrine"),
    ("Sabbath Rest", "Worship, Law & Institutions"),
    ("Biblical Leadership", "Worship, Law & Institutions"),
    ("Biblical Counseling", "Theology & Doctrine"),
    ("Biblical Stewardship", "Theology & Doctrine"),
    ("Forgiveness and Reconciliation", "Theology & Doctrine"),
    ("Suffering and Lament", "Theology & Doctrine"),
]

SKIP_TITLE_EXACT = {
    "", "a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l", "m",
    "n", "o", "p", "q", "r", "s", "t", "u", "v", "w", "x", "y", "z",
    "abbreviations", "contents", "preface", "introduction", "image index",
    "new and complete analysis of the holy bible", "index", "appendix",
    "bibliography", "errata", "foreword", "title page",
}
SKIP_TITLE_PATTERNS = [
    re.compile(r"^image\s+index", re.I),
    re.compile(r"^map\s+of\s+", re.I),
    re.compile(r"^\d+$"),
    re.compile(r"^.{1,2}$"),
]
TWO_CHAR_WHITELIST = {"ai", "ar", "er", "ir", "no", "og", "on", "ox", "so", "ur", "uz"}


def norm_key(s: str) -> str:
    s = html.unescape(s or "").strip()
    s = re.sub(r"\s*\([^)]*\)\s*$", "", s)
    s = re.sub(r"['’`]", "", s)
    s = re.sub(r"[-–—_/]+", " ", s)
    s = re.sub(r"[^a-zA-Z0-9\s]", "", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def clean_display_title(s: str) -> str:
    s = html.unescape(s or "").strip()
    s = re.sub(r"\s+", " ", s)
    if not re.match(r"^[1-3]\s+(Samuel|Kings|Chronicles|Corinthians|Thessalonians|Timothy|Peter|John)\b", s, re.I):
        s = re.sub(r"^\d+[\.:\)\s]+\s*", "", s)
    if "[" in s and "]" not in s:
        s = s.replace("[", "")
    if s.isupper() and len(s) > 3 and s != "LORD":
        s = s.title()
        for w in [" Of ", " The ", " And ", " In ", " To ", " For ", " On ", " At ", " By ", " With ", " From ", " Or ", " As ", " A ", " An "]:
            s = s.replace(w, w.lower())
    return s.strip(" .,:;")


def strip_html(h: str) -> str:
    t = re.sub(r"<[^>]+>", " ", h or "")
    t = html.unescape(t)
    return re.sub(r"\s+", " ", t).strip()


def extract_h1_or_h2(h: str) -> str:
    m = re.search(r"<h1[^>]*>(.*?)</h1>", h or "", re.S | re.I)
    if not m:
        m = re.search(r"<h2[^>]*>(.*?)</h2>", h or "", re.S | re.I)
    return strip_html(m.group(1)) if m else ""


def is_redirect_stub(text_plain: str) -> str | None:
    t = re.sub(r"\s+", " ", text_plain or "").strip()
    if len(t) > 160:
        return None
    m = re.match(r"^(?:[^\.]{0,50}\.\s*)?(?:See|Compare|Same as|Also spelled)\s+([A-Za-z][A-Za-z0-9\s\-']{1,50})\.?$", t, re.I)
    return m.group(1).strip() if m else None


def should_skip_title(raw_title: str) -> bool:
    t = clean_display_title(raw_title)
    tl = t.lower()
    if tl in SKIP_TITLE_EXACT:
        return True
    if tl in TWO_CHAR_WHITELIST:
        return False
    for pat in SKIP_TITLE_PATTERNS:
        if pat.match(t):
            return True
    if len(t) > 75:
        return True
    return False


def load_valid_bcvs():
    valid = set()
    max_v = defaultdict(int)
    with open(REFINED_TSV, "r", encoding="utf-8") as f:
        r = csv.reader(f, delimiter="\t")
        next(r)
        for row in r:
            b, c, v = int(row[0]), int(row[1]), int(row[2])
            valid.add((b, c, v))
            if v > max_v[(b, c)]:
                max_v[(b, c)] = v
    return valid, max_v


def format_passages_compact(bcvs, valid_bcvs, max_v):
    """Format sorted unique BCV tuples into compact range string matching promises.tsv style."""
    if not bcvs:
        return ""
    ordered = sorted(set(bcvs))
    # Group contiguous runs by book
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


def extract_all_bcvs_from_html(h: str, valid_bcvs, max_v):
    """Extract all valid single (b,c,v) tuples from <ref onclick="bcv(...)"> tags."""
    out = set()
    for m in re.finditer(r'bcv\((\d+),(\d+),(\d+)(?:,(\d+),(\d+))?\)', h or ""):
        b, c1, v1 = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if m.group(4) and m.group(5):
            c2, v2 = int(m.group(4)), int(m.group(5))
            if c2 < c1 or c2 - c1 > 10:
                if (b, c1, v1) in valid_bcvs:
                    out.add((b, c1, v1))
                continue
            for c in range(c1, c2 + 1):
                mv = max_v.get((b, c), 0)
                if mv == 0:
                    continue
                s = v1 if c == c1 else 1
                e = min(v2, mv) if c == c2 else mv
                for v in range(s, e + 1):
                    if (b, c, v) in valid_bcvs:
                        out.add((b, c, v))
        else:
            if (b, c1, v1) in valid_bcvs:
                out.add((b, c1, v1))
    return out


def clean_snippet(h: str, max_chars: int = 550) -> str:
    s = re.sub(r"<h[1-3][^>]*>.*?</h[1-3]>", " ", h or "", flags=re.S | re.I)
    s = re.sub(r"<(script|style|table)[^>]*>.*?</\1>", " ", s, flags=re.S | re.I)
    s = strip_html(s)
    if len(s) > max_chars:
        s = s[:max_chars].rsplit(" ", 1)[0] + "..."
    return s


def main():
    ENC_DIR.mkdir(parents=True, exist_ok=True)
    SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)

    print("1. Loading refined.tsv (ABT) valid BCVs...")
    valid_bcvs, max_v = load_valid_bcvs()
    print(f"   {len(valid_bcvs)} valid BCVs")

    print("2. Loading bible-names v7 (master + name_categories.tsv + aliases)...")
    v7 = {}
    with open(V7_MASTER, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            en = (r.get("EnglishName") or "").strip()
            if not en:
                continue
            k = norm_key(en)
            if k not in v7:
                v7[k] = {
                    "EnglishName": en,
                    "ChineseNames": Counter(),
                    "NameTypes": Counter(),
                    "Categories": Counter(),
                    "Lexemes": Counter(),
                    "Transliterations": Counter(),
                    "Strongs": Counter(),
                    "exlbpIDs": Counter(),
                    "exlblIDs": Counter(),
                    "meanings_EN": Counter(),
                    "meanings_TC": Counter(),
                    "first_ref": r.get("lexeme_first_reference", "").strip(),
                    "alias_groups": set(),
                    "occurrences": 0,
                    "bcvs": set(),
                }
            d = v7[k]
            d["occurrences"] += 1
            if r.get("Book") and r.get("Chapter") and r.get("Verse"):
                bcv = (int(r["Book"]), int(r["Chapter"]), int(r["Verse"]))
                if bcv in valid_bcvs:
                    d["bcvs"].add(bcv)
            if r.get("ChineseName"):
                d["ChineseNames"][r["ChineseName"].strip()] += 1
            if r.get("NameType"):
                d["NameTypes"][r["NameType"].strip()] += 1
            if r.get("category"):
                d["Categories"][r["category"].strip()] += 1
            if r.get("Lexeme"):
                d["Lexemes"][r["Lexeme"].strip()] += 1
            if r.get("transliteration"):
                d["Transliterations"][r["transliteration"].strip()] += 1
            if r.get("LexicalEntry"):
                for tok in r["LexicalEntry"].split(","):
                    tok = tok.strip()
                    if tok and (tok.startswith("H") or tok.startswith("G")):
                        d["Strongs"][tok] += 1
            if r.get("exlbpID"):
                d["exlbpIDs"][r["exlbpID"].strip()] += 1
            if r.get("exlblID"):
                d["exlblIDs"][r["exlblID"].strip()] += 1
            if r.get("meaning_EN"):
                d["meanings_EN"][r["meaning_EN"].strip()] += 1
            if r.get("meaning_TC"):
                d["meanings_TC"][r["meaning_TC"].strip()] += 1
            if r.get("alias_group"):
                d["alias_groups"].add(r["alias_group"].strip())

    # Load name_categories.tsv to guarantee 100% (2,753 / 2,753) ABT_EN coverage!
    v7_cat_names = {}  # exact ABT_EN -> list of rows
    with open(V7_CATEGORIES, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            en = (r.get("ABT_EN") or "").strip()
            if en:
                v7_cat_names.setdefault(en, []).append(r)
    print(f"   v7 master keys={len(v7)}, name_categories unique ABT_EN={len(v7_cat_names)}")

    print("3. Loading exlb3.data (exlbli + exlbl + exlbp)...")
    conn_ex = sqlite3.connect(str(EXLB_DB))
    exlbli_by_id = {}
    exlbli_by_key = defaultdict(list)
    for path, loc, lat, lng in conn_ex.execute("SELECT path, location, lat, lng FROM exlbli"):
        rec = {"path": path, "location": loc, "lat": str(lat or "").strip(), "lng": str(lng or "").strip()}
        exlbli_by_id[path] = rec
        for part in loc.split("/"):
            part = part.strip()
            if part:
                exlbli_by_key[norm_key(part)].append(rec)

    exlbl_bcvs = {}
    for path, content in conn_ex.execute("SELECT path, content FROM exlbl"):
        exlbl_bcvs[path] = extract_all_bcvs_from_html(content, valid_bcvs, max_v)
    exlbp_snippets = {}
    for path, content in conn_ex.execute("SELECT path, content FROM exlbp"):
        exlbp_snippets[path] = clean_snippet(content, 240)

    print("4. Loading biblePeople.data (ALL bearers, uncapped)...")
    conn_bp = sqlite3.connect(str(PEOPLE_DB))
    bp_info = {}
    bp_by_key = defaultdict(list)
    for pid, name, sex in conn_bp.execute("SELECT DISTINCT PersonID, Name, Sex FROM PEOPLE"):
        bp_info[pid] = {"PersonID": pid, "Name": name, "Sex": sex, "rels": defaultdict(list), "bcvs": set()}
        bp_by_key[norm_key(name)].append(pid)
    for pid, b, c, v in conn_bp.execute("SELECT PersonID, Book, Chapter, Verse FROM PEOPLE"):
        if pid in bp_info and (b, c, v) in valid_bcvs:
            bp_info[pid]["bcvs"].add((b, c, v))
    for pid, name, sex, rpid, rel, order in conn_bp.execute(
        "SELECT PersonID, Name, Sex, RelatedPersonID, Relationship, RelationshipOrder FROM PEOPLERELATIONSHIP ORDER BY RelationshipOrder"
    ):
        if rel == "[Reference]" or pid not in bp_info or rpid not in bp_info:
            continue
        rname = bp_info[rpid]["Name"]
        if rname not in bp_info[pid]["rels"][rel]:
            bp_info[pid]["rels"][rel].append(rname)
    conn_bp.close()

    # Master entries dict keyed by canonical key (Note: keep 'LORD' and 'Lord' distinct? Let's keep 'LORD' as divine name and alias 'Lord' OR keep separate key 'lord_title' -> better: keep exact 'LORD' and 'Lord' both present if needed, or let's check!)
    entries = {}

    def ensure_entry(key, display_title, source_tag, path_id="", is_v7=False, force_exact_hw=False):
        if key not in entries:
            entries[key] = {
                "Headword": display_title,
                "Aliases": set(),
                "Sources": set(),
                "SourcePaths": defaultdict(list),
                "is_v7": is_v7,
                "is_gap": False,
                "is_flagship": False,
                "has_exlbt": False,
                "has_exlbp": False,
                "has_exlbl": False,
                "bcvs": set(),
                "snippets": [],
                "gap_cat": None,
            }
        e = entries[key]
        e["Sources"].add(source_tag)
        if path_id:
            e["SourcePaths"][source_tag].append(path_id)
        if is_v7 or force_exact_hw:
            e["Headword"] = display_title
            if is_v7:
                e["is_v7"] = True
        elif display_title.lower() != e["Headword"].lower():
            e["Aliases"].add(display_title)
        return e

    # Seed 66 Bible Books
    for b in BIBLE_BOOKS:
        ensure_entry(norm_key(b), b, "CANON", force_exact_hw=True)

    # Seed 100% of name_categories.tsv ABT_EN names (all 2,753!)
    for abten, cat_rows in v7_cat_names.items():
        # Preserve both 'LORD' and 'Lord' as distinct entries if both exist in name_categories.tsv!
        k = "lord_title" if abten == "Lord" else norm_key(abten)
        e = ensure_entry(k, abten, "V7", is_v7=True, force_exact_hw=True)
        # Attach v7 master BCVs if available
        vk = norm_key(abten)
        if vk in v7 and abten != "Lord":
            e["bcvs"] |= v7[vk]["bcvs"]

    # Seed any remaining v7 master names
    for k, d in v7.items():
        if k not in entries and not should_skip_title(d["EnglishName"]):
            e = ensure_entry(k, d["EnglishName"], "V7", is_v7=True)
            e["bcvs"] |= d["bcvs"]
        elif k in entries:
            entries[k]["bcvs"] |= d["bcvs"]
            for al in d["alias_groups"]:
                if al and norm_key(al) != k:
                    entries[k]["Aliases"].add(al)

    # Seed existing flagship essays
    existing_flagship = {}
    for fp in sorted(glob.glob(str(SCRIPTS_DIR / "abe_flagship_*.json"))):
        tag = os.path.basename(fp).replace("abe_flagship_", "").replace(".json", "")
        with open(fp, "r", encoding="utf-8") as f:
            fd = json.load(f)
        for hw, obj in fd.items():
            k = norm_key(hw)
            e = ensure_entry(k, hw, "ABE_FLAGSHIP")
            e["is_flagship"] = True
            existing_flagship.setdefault(k, []).append((tag, hw, obj))

    # Seed modern Bible-study gap topics
    for ghw, gcat in GAP_TOPICS:
        k = norm_key(ghw)
        e = ensure_entry(k, ghw, "ABE_GAP")
        e["is_gap"] = True
        e["gap_cat"] = gcat

    # Seed exlbli locations
    for loc_id, rec in exlbli_by_id.items():
        parts = [p.strip() for p in rec["location"].split("/") if p.strip()]
        primary = parts[0]
        if should_skip_title(primary):
            continue
        matched_k = next((norm_key(p) for p in parts if norm_key(p) in entries), None)
        k = matched_k or norm_key(primary)
        e = ensure_entry(k, clean_display_title(primary), "EXLBL", loc_id)
        e["has_exlbl"] = True
        e["bcvs"] |= exlbl_bcvs.get(loc_id, set())
        for p in parts[1:]:
            if norm_key(p) != k:
                e["Aliases"].add(clean_display_title(p))

    # Seed biblePeople
    for pid, info in bp_info.items():
        nm = info["Name"]
        if should_skip_title(nm):
            continue
        k = norm_key(nm)
        e = ensure_entry(k, clean_display_title(nm), "BPEOPLE", f"BP{pid}")
        e["has_exlbp"] = True
        e["bcvs"] |= info["bcvs"]

    print("5. Scanning encyclopedia.data (ISB, HAS, KIT, DCG, DAC)...")
    conn_enc = sqlite3.connect(str(ENC_DB))
    redirects = []
    for tbl in ["ISB", "HAS", "KIT", "DCG", "DAC"]:
        for path, content in conn_enc.execute(f"SELECT path, content FROM {tbl}"):
            raw_t = extract_h1_or_h2(content)
            if should_skip_title(raw_t):
                continue
            plain = strip_html(content)
            body_plain = plain[len(raw_t):].strip() if plain.startswith(raw_t) else plain
            redir = is_redirect_stub(body_plain)
            if redir:
                redirects.append((clean_display_title(raw_t), norm_key(redir)))
                continue
            k = norm_key(raw_t)
            if not k:
                continue
            e = ensure_entry(k, clean_display_title(raw_t), tbl, path)
            e["bcvs"] |= extract_all_bcvs_from_html(content, valid_bcvs, max_v)
            if len(e["snippets"]) < 3:
                sn = clean_snippet(content, 480)
                if len(sn) > 35:
                    e["snippets"].append(f"[{tbl}] {sn}")

    print("6. Scanning dictionary.data...")
    conn_dict = sqlite3.connect(str(DICT_DB))
    for path, content in conn_dict.execute("SELECT path, content FROM Dictionary"):
        raw_t = extract_h1_or_h2(content)
        if should_skip_title(raw_t):
            continue
        plain = strip_html(content)
        body_plain = plain[len(raw_t):].strip() if plain.startswith(raw_t) else plain
        redir = is_redirect_stub(body_plain)
        if redir:
            redirects.append((clean_display_title(raw_t), norm_key(redir)))
            continue
        k = norm_key(raw_t)
        if not k:
            continue
        pref = re.match(r"[A-Za-z]+", path or "")
        src = f"DICT:{pref.group(0)}" if pref else "DICT"
        e = ensure_entry(k, clean_display_title(raw_t), src, path)
        e["bcvs"] |= extract_all_bcvs_from_html(content, valid_bcvs, max_v)
        if len(e["snippets"]) < 3:
            sn = clean_snippet(content, 380)
            if len(sn) > 30:
                e["snippets"].append(f"[{src}] {sn}")
    conn_dict.close()

    print("7. Scanning exlbt (NAV, HIT, TCR, TOR, TOP)...")
    for path, content in conn_ex.execute("SELECT path, content FROM exlbt"):
        raw_t = extract_h1_or_h2(content)
        if not raw_t:
            continue
        if ">" in raw_t:
            parts = [p.strip() for p in raw_t.split(">") if p.strip()]
            raw_t = parts[-1] if parts else raw_t
        raw_t = re.sub(r",\s*(General Scriptures Concerning|Instances Of|Figurative|Unclassified Scriptures.*|See .*)$", "", raw_t, flags=re.I).strip()
        if should_skip_title(raw_t):
            continue
        k = norm_key(raw_t)
        if not k:
            continue
        if k not in entries and len(raw_t.split()) > 5:
            continue
        pref = re.match(r"[A-Za-z]+", path or "")
        src = f"EXLBT:{pref.group(0)}" if pref else "EXLBT"
        e = ensure_entry(k, clean_display_title(raw_t), src, path)
        e["has_exlbt"] = True
        e["bcvs"] |= extract_all_bcvs_from_html(content, valid_bcvs, max_v)
    conn_ex.close()

    print("8. Scanning MSC (biblical-matched only)...")
    for path, content in conn_enc.execute("SELECT path, content FROM MSC"):
        raw_t = extract_h1_or_h2(content)
        if not raw_t:
            continue
        k = norm_key(raw_t)
        if k in entries:
            entries[k]["Sources"].add("MSC")
            entries[k]["SourcePaths"]["MSC"].append(path)
            entries[k]["bcvs"] |= extract_all_bcvs_from_html(content, valid_bcvs, max_v)
            if len(entries[k]["snippets"]) < 3:
                sn = clean_snippet(content, 400)
                if len(sn) > 35:
                    entries[k]["snippets"].append(f"[MSC] {sn}")
    conn_enc.close()

    for src_title, tgt_key in redirects:
        if tgt_key in entries and norm_key(src_title) != tgt_key:
            entries[tgt_key]["Aliases"].add(src_title)

    # Keep biblical topics only
    kept = {}
    for k, e in entries.items():
        if (
            k in BIBLE_BOOKS_NORM
            or e["is_v7"]
            or e["is_flagship"]
            or e["is_gap"]
            or e["has_exlbl"]
            or e["has_exlbp"]
            or len(e["Sources"]) >= 2
            or bool(e["Sources"] & {"ISB", "HAS", "KIT", "DCG", "DAC"})
            or len(e["bcvs"]) >= 1
        ):
            kept[k] = e

    print(f"9. Building encyclopedia_index.tsv & abe_pipeline.sqlite ({len(kept)} entries)...")
    rows = []
    dossiers = []

    for k, e in kept.items():
        hw = e["Headword"]
        v7d = v7.get(norm_key(hw)) if hw != "Lord" else None
        # Collect ALL exlbli records (uncapped!)
        exl_recs = list(exlbli_by_key.get(norm_key(hw), []))
        if v7d:
            seen_lids = {r["path"] for r in exl_recs}
            for lid, _ in v7d["exlblIDs"].most_common():
                if lid in exlbli_by_id and lid not in seen_lids:
                    exl_recs.append(exlbli_by_id[lid])
                    seen_lids.add(lid)
        # Collect ALL biblePeople PersonIDs (uncapped!)
        bp_ids = sorted(set(bp_by_key.get(norm_key(hw), [])))

        # Category
        if k in BIBLE_BOOKS_NORM:
            cat = "Bible Book"
            hw = BIBLE_BOOKS_NORM[k]
        elif e["gap_cat"]:
            cat = e["gap_cat"]
        elif hw in ("LORD", "Lord") or (v7d and v7d["Categories"].most_common(1) and v7d["Categories"].most_common(1)[0][0] == "divine"):
            cat = "Divine Name & Title"
        elif v7d and v7d["NameTypes"].most_common(1):
            nt = v7d["NameTypes"].most_common(1)[0][0].lower()
            if nt == "person":
                cat = "Person"
            elif nt in ("place", "location"):
                cat = "Location"
            elif nt in ("group", "nation", "people", "tribe", "gentilic"):
                cat = "People & Nation"
            else:
                cat = "Person" if bp_ids else ("Location" if exl_recs else "History, Culture & Daily Life")
        elif exl_recs and not bp_ids:
            cat = "Location"
        elif bp_ids and not exl_recs:
            cat = "Person"
        elif e["has_exlbt"] and not (e["has_exlbl"] or e["has_exlbp"]):
            cat = "Theology & Doctrine"
        else:
            cat = "History, Culture & Daily Life"

        src_count = len(e["Sources"])
        occ = v7d["occurrences"] if v7d else 0
        major_enc_count = len(e["Sources"] & {"ISB", "HAS", "KIT", "DCG", "DAC", "MSC"})
        rel_total = sum(sum(len(v) for v in bp_info[pid]["rels"].values()) for pid in bp_ids)

        if cat == "Bible Book" or e["is_flagship"] or e["is_gap"] or (occ >= 80 and major_enc_count >= 3) or (src_count >= 12 and major_enc_count >= 4):
            tier = 1
        elif src_count >= 4 or major_enc_count >= 2 or occ >= 10 or rel_total >= 4 or bool(exl_recs) or e["is_v7"]:
            tier = 2
        else:
            tier = 3

        # Build ALL bearers list (uncapped!)
        bearers = []
        for pid in bp_ids:
            p = bp_info[pid]
            bearers.append({
                "BP": f"BP{pid}",
                "Name": p["Name"],
                "Sex": p["Sex"],
                "Relations": dict(p["rels"]),
                "SampleVerses": format_passages_compact(sorted(p["bcvs"])[:12], valid_bcvs, max_v),
                "ExlbpHint": exlbp_snippets.get(f"BP{pid}", ""),
            })

        # Build ALL sites list (uncapped!)
        sites = []
        for rec in exl_recs:
            sites.append({
                "BL": rec["path"],
                "Name": rec["location"],
                "Lat": rec["lat"],
                "Lng": rec["lng"],
                "SampleVerses": format_passages_compact(sorted(exlbl_bcvs.get(rec["path"], set()))[:12], valid_bcvs, max_v),
            })

        # References & Passages (matching promises.tsv exact format!)
        sorted_bcvs = sorted(e["bcvs"])
        # Cap References in index only? No — keep full sorted unique single verses!
        refs_str = str(sorted_bcvs) if sorted_bcvs else "[]"
        passages_str = format_passages_compact(sorted_bcvs, valid_bcvs, max_v)

        chinese_name = v7d["ChineseNames"].most_common(1)[0][0] if (v7d and v7d["ChineseNames"]) else ""
        if not chinese_name and hw in v7_cat_names:
            chinese_name = v7_cat_names[hw][0].get("ABT_TC", "")
        lexeme = v7d["Lexemes"].most_common(1)[0][0] if (v7d and v7d["Lexemes"]) else ""
        if not lexeme and hw in v7_cat_names:
            lexeme = v7_cat_names[hw][0].get("lexeme", "")
        translit = v7d["Transliterations"].most_common(1)[0][0] if (v7d and v7d["Transliterations"]) else ""
        meaning_en = v7d["meanings_EN"].most_common(1)[0][0] if (v7d and v7d["meanings_EN"]) else ""
        meaning_tc = v7d["meanings_TC"].most_common(1)[0][0] if (v7d and v7d["meanings_TC"]) else ""
        strongs = ",".join(s for s, _ in v7d["Strongs"].most_common(5)) if v7d else ""
        first_ref = v7d["first_ref"] if v7d else ""
        all_lats = ";".join(s["Lat"] for s in sites if s["Lat"])
        all_lngs = ";".join(s["Lng"] for s in sites if s["Lng"])
        exlbl_ids = ",".join(s["BL"] for s in sites)
        person_ids = ",".join(str(p) for p in bp_ids)
        aliases = " | ".join(sorted(a for a in e["Aliases"] if a and a.lower() != hw.lower())[:12])

        rows.append({
            "Key": k,
            "Headword": hw,
            "Aliases": aliases,
            "Category": cat,
            "Tier": tier,
            "IsV7": 1 if e["is_v7"] else 0,
            "SourceCount": src_count,
            "Sources": ",".join(sorted(e["Sources"])),
            "Lexeme": lexeme,
            "Transliteration": translit,
            "Strongs": strongs,
            "Meaning_EN": meaning_en,
            "Meaning_TC": meaning_tc,
            "ChineseName": chinese_name,
            "FirstOccurrence": first_ref,
            "Occurrences": occ,
            "ExlblIDs": exlbl_ids,
            "Lat": all_lats,
            "Lng": all_lngs,
            "PersonIDs": person_ids,
            "RelationshipCount": rel_total,
            "VerseCount": len(sorted_bcvs),
            "References": refs_str,
            "Passages": passages_str,
            "_bearers": bearers,
            "_sites": sites,
            "_snippets": e["snippets"],
            "_is_flagship": e["is_flagship"],
        })

    rows.sort(key=lambda r: (r["Headword"].lower(), r["Key"]))
    for idx, r in enumerate(rows, 1):
        r["ID"] = f"ABE{idx:05d}"

    # Write encyclopedia_index.tsv
    idx_fields = [
        "ID", "Headword", "Aliases", "Category", "Tier", "SourceCount", "Sources",
        "Lexeme", "Transliteration", "Strongs", "Meaning_EN", "Meaning_TC",
        "ChineseName", "FirstOccurrence", "Occurrences",
        "ExlblIDs", "Lat", "Lng", "PersonIDs", "RelationshipCount",
        "References", "Passages",
    ]
    out_idx = ENC_DIR / "encyclopedia_index.tsv"
    with open(out_idx, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=idx_fields, delimiter="\t", extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    # Create/Update resumable abe_pipeline.sqlite (preserving any existing AUTHORED rows!)
    conn_p = sqlite3.connect(str(PIPELINE_DB))
    cur_p = conn_p.cursor()
    cur_p.execute(
        "CREATE TABLE IF NOT EXISTS DOSSIERS ("
        "id TEXT PRIMARY KEY, headword TEXT, category TEXT, tier INTEGER, "
        "is_v7 INTEGER, dossier_json TEXT)"
    )
    cur_p.execute(
        "CREATE TABLE IF NOT EXISTS AUTHORED ("
        "id TEXT PRIMARY KEY, headword TEXT, tier INTEGER, "
        "article_json TEXT, word_count INTEGER, source_wave TEXT, updated_at TEXT)"
    )
    cur_p.execute("DELETE FROM DOSSIERS")

    now_iso = datetime.now(timezone.utc).isoformat()
    dossier_batch = []
    flagship_seeded = 0

    for r in rows:
        d_obj = {
            "id": r["ID"],
            "headword": r["Headword"],
            "aliases": r["Aliases"],
            "category": r["Category"],
            "tier": r["Tier"],
            "lexeme": r["Lexeme"],
            "transliteration": r["Transliteration"],
            "strongs": r["Strongs"],
            "meaning_en": r["Meaning_EN"],
            "meaning_tc": r["Meaning_TC"],
            "chinese_name": r["ChineseName"],
            "first_occurrence": r["FirstOccurrence"],
            "occurrences": r["Occurrences"],
            "bearers": r["_bearers"],
            "sites": r["_sites"],
            "passages_preview": r["Passages"][:500],
            "source_snippets": r["_snippets"],
        }
        dossier_batch.append((r["ID"], r["Headword"], r["Category"], r["Tier"], r["IsV7"], json.dumps(d_obj, ensure_ascii=False)))

        # Pre-seed already-authored Flagship essays into AUTHORED if not present
        fk = norm_key(r["Headword"])
        if r["_is_flagship"] and fk in existing_flagship:
            fentries = existing_flagship[fk]
            # Convert to unified article_json format
            art = {"parts": [{"tag": t, "content": o} for t, _, o in fentries]}
            wc = sum(
                len(str(o.get(fld, "")).split())
                for _, _, o in fentries
                for fld in ("summary", "etymology_linguistics", "historical_context", "canonical_theology", "nuance_and_debates", "christological_significance")
            )
            cur_p.execute(
                "INSERT OR IGNORE INTO AUTHORED (id, headword, tier, article_json, word_count, source_wave, updated_at) VALUES (?,?,?,?,?,?,?)",
                (r["ID"], r["Headword"], r["Tier"], json.dumps(art, ensure_ascii=False), wc, "flagship_v1", now_iso),
            )
            flagship_seeded += 1

    cur_p.executemany(
        "INSERT INTO DOSSIERS (id, headword, category, tier, is_v7, dossier_json) VALUES (?,?,?,?,?,?)",
        dossier_batch,
    )
    cur_p.execute("CREATE INDEX IF NOT EXISTS idx_dos_tier ON DOSSIERS(tier, is_v7)")
    conn_p.commit()

    authored_cnt = cur_p.execute("SELECT COUNT(*) FROM AUTHORED").fetchone()[0]
    conn_p.close()

    # Verify 100% name_categories.tsv ABT_EN coverage!
    idx_hw_set = {r["Headword"] for r in rows}
    missing_abten = [n for n in v7_cat_names if n not in idx_hw_set]

    tier_c = Counter(r["Tier"] for r in rows)
    print(f"\n=== STEP 1 COMPLETE ===")
    print(f"  encyclopedia_index.tsv: {len(rows)} canonical entries (size={os.path.getsize(out_idx)/1e6:.2f} MB)")
    print(f"  By Tier: {dict(sorted(tier_c.items()))}")
    print(f"  ABT_EN (name_categories.tsv) coverage: {len(v7_cat_names) - len(missing_abten)}/{len(v7_cat_names)} (missing={len(missing_abten)} {missing_abten[:5]})")
    print(f"  abe_pipeline.sqlite: DOSSIERS={len(rows)}, AUTHORED pre-seeded={authored_cnt}")


if __name__ == "__main__":
    main()
