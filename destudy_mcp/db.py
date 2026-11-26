"""Zero-dependency SQLite storage layer for `destudy-mcp` v0.3.

Splits storage cleanly into two SQLite files:
  1. `data/destudy.db` (Read-only catalog, safe to commit & refresh via `--daad`):
     1,600+ German Master's programs for structured candidate discovery & official URLs.
  2. `data/user_workspace.db` (Personal stateful workbench, gitignored):
     `profile` (student background), `shortlist` (target programs + live-verified rules),
     and `todos` (actionable prioritized checklist).
"""
from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "destudy.db"
USER_DB_PATH = DATA_DIR / "user_workspace.db"
FACTS_PATH = DATA_DIR / "facts.json"
CURATED_JSON_PATH = DATA_DIR / "curated_programs.json"
EXTRACTED_JSON_PATH = DATA_DIR / "extracted_programs.json"
DAAD_JSON_PATH = DATA_DIR / "daad_programs.json"

CATALOG_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS programs (
    id TEXT PRIMARY KEY,
    university TEXT NOT NULL,
    name TEXT NOT NULL,
    city TEXT DEFAULT '',
    state TEXT DEFAULT '',
    field TEXT DEFAULT '',
    degree TEXT DEFAULT 'M.Sc.',
    ects INTEGER,
    duration_semesters INTEGER,
    teaching_language TEXT DEFAULT '[]',
    intakes TEXT DEFAULT '[]',
    deadline_ws TEXT,
    deadline_ss TEXT,
    deadline_note TEXT DEFAULT '',
    portal TEXT DEFAULT '',
    tuition_non_eu_eur INTEGER,
    semester_fee_note TEXT DEFAULT '',
    ielts_min REAL,
    toefl_min INTEGER,
    language_requirement TEXT DEFAULT '',
    gre_policy TEXT DEFAULT 'unknown',
    gre_requirement TEXT DEFAULT '',
    aps_required INTEGER DEFAULT 1,
    notes TEXT DEFAULT '',
    url TEXT DEFAULT '',
    source_type TEXT DEFAULT 'daad_catalog',
    verified_at TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_programs_uni ON programs(university);
CREATE INDEX IF NOT EXISTS idx_programs_city ON programs(city);
CREATE INDEX IF NOT EXISTS idx_programs_tuition ON programs(tuition_non_eu_eur);
CREATE INDEX IF NOT EXISTS idx_programs_gre ON programs(gre_policy);
CREATE INDEX IF NOT EXISTS idx_programs_ielts ON programs(ielts_min);
CREATE INDEX IF NOT EXISTS idx_programs_source ON programs(source_type);
"""

WORKSPACE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS profile (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS shortlist (
    program_id TEXT PRIMARY KEY,
    university TEXT NOT NULL,
    program_name TEXT NOT NULL,
    tier TEXT DEFAULT 'match',
    intake TEXT DEFAULT '',
    verified_deadline TEXT DEFAULT '',
    portal_type TEXT DEFAULT '',
    gre_rule TEXT DEFAULT '',
    lang_rule TEXT DEFAULT '',
    ects_notes TEXT DEFAULT '',
    postal_required INTEGER DEFAULT 0,
    official_url TEXT DEFAULT '',
    verified_at TEXT DEFAULT '',
    status TEXT DEFAULT 'interested',
    notes TEXT DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS todos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    priority TEXT NOT NULL DEFAULT 'P1_this_month',
    category TEXT NOT NULL DEFAULT 'General',
    title TEXT NOT NULL,
    due_date TEXT DEFAULT '',
    program_ref TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'todo',
    notes TEXT DEFAULT '',
    updated_at TEXT NOT NULL
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def parse_tuition_eur(raw: str | int | None) -> int | None:
    """Parse non-EU tuition in EUR while safely stripping trailing decimal cents (.00 / ,00)."""
    if raw is None:
        return None
    if isinstance(raw, int):
        return raw
    s = str(raw).strip()
    if not s:
        return None
    low = s.lower()
    if "no tuition" in low or low in ("none", "0", "free"):
        return 0
    m = re.search(r"(\d[\d,\.]*)\s*(?:eur|€)", s, re.I)
    if not m:
        return None
    num_str = re.sub(r"[.,]\d{2}$", "", m.group(1))
    digits = re.sub(r"[,\.]", "", num_str)
    return int(digits) if digits.isdigit() else None


def parse_intakes(raw: str | None) -> list[str]:
    if not raw:
        return []
    low = raw.lower()
    out = []
    if "winter" in low:
        out.append("WS")
    if "summer" in low:
        out.append("SS")
    return out


def parse_semesters(raw: str | None) -> int | None:
    if not raw:
        return None
    m = re.search(r"(\d+)\s*semester", raw, re.I)
    return int(m.group(1)) if m else None


def infer_gre_policy(text: str | None) -> str:
    low = (text or "").lower()
    if "mandatory" in low or ("required" in low and "not required" not in low):
        return "mandatory"
    if "optional" in low:
        return "optional"
    if "recommend" in low:
        return "recommended"
    if "not required" in low or "no gre" in low or low == "none":
        return "none"
    return "unknown"


def daad_course_to_dict(c: dict, fetched_at: str = "") -> dict:
    link = c.get("link") or ""
    url = f"https://www2.daad.de{link}" if link.startswith("/") else link
    tuition_str = c.get("tuitionFees") or ""
    cost_str = c.get("costString") or ""
    lang_en = c.get("languageLevelEnglish") or ""
    lang_de = c.get("languageLevelGerman") or ""
    lang_parts = [p for p in (f"English: {lang_en}" if lang_en else "", f"German: {lang_de}" if lang_de else "") if p]
    lang_req = "; ".join(lang_parts)
    ielts_m = re.search(r"IELTS[^\d]*(\d(?:\.\d)?)", lang_req, re.I)
    toefl_m = re.search(r"TOEFL[^\d]*(\d{2,3})", lang_req, re.I)
    return {
        "id": f"daad-{c['id']}",
        "university": (c.get("academy") or "").strip(),
        "name": (c.get("courseName") or "").strip(),
        "city": (c.get("city") or "").strip(),
        "state": "",
        "field": (c.get("subject") or "").strip(),
        "degree": "M.Sc." if "science" in (c.get("courseName") or "").lower() else "Master",
        "ects": None,
        "duration_semesters": parse_semesters(c.get("programmeDuration")),
        "teaching_language": c.get("languages") or ["English"],
        "intakes": parse_intakes(c.get("beginning")),
        "deadline_ws": None,
        "deadline_ss": None,
        "deadline_note": (c.get("applicationDeadline") or "").strip(),
        "portal": "",
        "tuition_non_eu_eur": parse_tuition_eur(tuition_str or cost_str),
        "semester_fee_note": " / ".join(p for p in (tuition_str, cost_str) if p),
        "ielts_min": float(ielts_m.group(1)) if ielts_m else None,
        "toefl_min": int(toefl_m.group(1)) if toefl_m else None,
        "language_requirement": lang_req,
        "gre_policy": "unknown",
        "gre_requirement": "",
        "aps_required": True,
        "notes": "",
        "url": url,
        "source_type": "daad_catalog",
        "verified_at": fetched_at[:10],
    }


def normalize_program_dict(p: dict, default_source: str) -> dict:
    dls = p.get("deadlines") or {}
    lang_req = (p.get("language_requirement") or "").strip()
    ielts_min = p.get("ielts_min")
    if ielts_min is None and lang_req:
        m = re.search(r"IELTS[^\d]*(\d(?:\.\d)?)", lang_req, re.I)
        ielts_min = float(m.group(1)) if m else None
    toefl_min = p.get("toefl_min")
    if toefl_min is None and lang_req:
        m = re.search(r"TOEFL[^\d]*(\d{2,3})", lang_req, re.I)
        toefl_min = int(m.group(1)) if m else None
    gre_req = (p.get("gre_requirement") or "").strip()
    gre_policy = p.get("gre_policy") or infer_gre_policy(gre_req)
    if gre_policy not in ("mandatory", "optional", "recommended", "none", "unknown"):
        gre_policy = infer_gre_policy(gre_req)
    tuition = p.get("tuition_non_eu_eur")
    if tuition is None and "tuition_non_eu_eur_per_semester" in p:
        tuition = p.get("tuition_non_eu_eur_per_semester")
    return {
        "id": p["id"],
        "university": (p.get("university") or "").strip(),
        "name": (p.get("name") or "").strip(),
        "city": (p.get("city") or "").strip(),
        "state": (p.get("state") or "").strip(),
        "field": (p.get("field") or "").strip(),
        "degree": (p.get("degree") or "M.Sc.").strip(),
        "ects": p.get("ects"),
        "duration_semesters": p.get("duration_semesters"),
        "teaching_language": p.get("teaching_language") or ["English"],
        "intakes": p.get("intakes") or [],
        "deadline_ws": p.get("deadline_ws") or dls.get("WS"),
        "deadline_ss": p.get("deadline_ss") or dls.get("SS"),
        "deadline_note": (p.get("deadline_note") or "").strip(),
        "portal": (p.get("portal") or "").strip(),
        "tuition_non_eu_eur": tuition,
        "semester_fee_note": (p.get("semester_fee_note") or "").strip(),
        "ielts_min": ielts_min,
        "toefl_min": toefl_min,
        "language_requirement": lang_req,
        "gre_policy": gre_policy,
        "gre_requirement": gre_req,
        "aps_required": bool(p.get("aps_required", True)),
        "notes": (p.get("notes") or "").strip(),
        "url": (p.get("url") or "").strip(),
        "source_type": p.get("source_type") or default_source,
        "verified_at": str(p.get("verified_at") or ""),
    }


def _upsert_program(conn: sqlite3.Connection, rec: dict) -> None:
    conn.execute(
        """
        INSERT OR REPLACE INTO programs (
            id, university, name, city, state, field, degree, ects, duration_semesters,
            teaching_language, intakes, deadline_ws, deadline_ss, deadline_note, portal,
            tuition_non_eu_eur, semester_fee_note, ielts_min, toefl_min, language_requirement,
            gre_policy, gre_requirement, aps_required, notes, url, source_type, verified_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            rec["id"], rec["university"], rec["name"], rec["city"], rec["state"], rec["field"],
            rec["degree"], rec["ects"], rec["duration_semesters"],
            json.dumps(rec["teaching_language"], ensure_ascii=False),
            json.dumps(rec["intakes"], ensure_ascii=False),
            rec["deadline_ws"], rec["deadline_ss"], rec["deadline_note"], rec["portal"],
            rec["tuition_non_eu_eur"], rec["semester_fee_note"], rec["ielts_min"], rec["toefl_min"],
            rec["language_requirement"], rec["gre_policy"], rec["gre_requirement"],
            1 if rec["aps_required"] else 0, rec["notes"], rec["url"], rec["source_type"], rec["verified_at"],
        ),
    )


def build_db(db_path: Path = DB_PATH) -> dict:
    """Build or rebuild `destudy.db` catalog while preserving cached DAAD rows if raw JSON is absent."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    preserved_daad_rows: list[tuple] = []
    if db_path.exists() and not DAAD_JSON_PATH.exists():
        old_conn = sqlite3.connect(db_path)
        try:
            preserved_daad_rows = old_conn.execute(
                "SELECT * FROM programs WHERE source_type = 'daad_catalog'"
            ).fetchall()
        except sqlite3.OperationalError:
            preserved_daad_rows = []
        finally:
            old_conn.close()

    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    conn.executescript(CATALOG_SCHEMA_SQL)

    counts = {"daad_catalog": 0, "llm_extracted": 0, "curated_official": 0}

    if DAAD_JSON_PATH.exists():
        raw = json.loads(DAAD_JSON_PATH.read_text(encoding="utf-8"))
        fetched_at = raw.get("fetched_at", "")
        for c in raw.get("courses", []):
            _upsert_program(conn, daad_course_to_dict(c, fetched_at))
            counts["daad_catalog"] += 1
    elif preserved_daad_rows:
        conn.executemany(
            f"INSERT OR REPLACE INTO programs VALUES ({','.join(['?'] * len(preserved_daad_rows[0]))})",
            preserved_daad_rows,
        )
        counts["daad_catalog"] = len(preserved_daad_rows)

    if EXTRACTED_JSON_PATH.exists():
        for item in json.loads(EXTRACTED_JSON_PATH.read_text(encoding="utf-8")):
            _upsert_program(conn, normalize_program_dict(item, "llm_extracted"))
            counts["llm_extracted"] += 1

    if CURATED_JSON_PATH.exists():
        for item in json.loads(CURATED_JSON_PATH.read_text(encoding="utf-8")):
            _upsert_program(conn, normalize_program_dict(item, "curated_official"))
            counts["curated_official"] += 1

    conn.commit()
    conn.close()
    return counts


def ensure_db(db_path: Path = DB_PATH) -> Path:
    if not db_path.exists():
        build_db(db_path)
    return db_path


def ensure_workspace_db(user_db_path: Path = USER_DB_PATH) -> sqlite3.Connection:
    user_db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(user_db_path)
    conn.row_factory = sqlite3.Row
    conn.executescript(WORKSPACE_SCHEMA_SQL)
    return conn


def _row_to_program(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["teaching_language"] = json.loads(d["teaching_language"] or "[]")
    d["intakes"] = json.loads(d["intakes"] or "[]")
    d["aps_required"] = bool(d["aps_required"])
    d["deadlines"] = {k: v for k, v in (("WS", d["deadline_ws"]), ("SS", d["deadline_ss"])) if v}
    d["live_verify_note"] = (
        "Catalog metadata is for candidate discovery. Before committing to deadlines, GRE, IELTS, or ECTS rules, "
        "always verify the current semester's Zulassungsordnung on `url` via live web search."
    )
    return d


def query_programs(
    keyword: str | None = None,
    university: str | None = None,
    city: str | None = None,
    language: str | None = None,
    intake: str | None = None,
    max_tuition_eur: int | None = None,
    max_ielts: float | None = None,
    gre_policy: str | None = None,
    source_type: str | None = None,
    limit: int = 15,
    db_path: Path = DB_PATH,
) -> list[dict]:
    ensure_db(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    clauses, params = [], []

    if keyword:
        terms = [t.strip().lower() for t in re.split(r"\s+OR\s+|[,|/]", keyword, flags=re.I) if t.strip()]
        if terms:
            or_parts = []
            for t in terms:
                like = f"%{t}%"
                or_parts.append(
                    "(LOWER(name) LIKE ? OR LOWER(field) LIKE ? OR LOWER(university) LIKE ? OR LOWER(notes) LIKE ?)"
                )
                params.extend([like, like, like, like])
            clauses.append("(" + " OR ".join(or_parts) + ")")
    if university:
        clauses.append("LOWER(university) LIKE ?")
        params.append(f"%{university.lower()}%")
    if city:
        clauses.append("LOWER(city) LIKE ?")
        params.append(f"%{city.lower()}%")
    if language:
        clauses.append("LOWER(teaching_language) LIKE ?")
        params.append(f"%{language.lower()}%")
    if intake:
        clauses.append("LOWER(intakes) LIKE ?")
        params.append(f"%{intake.lower()}%")
    if max_tuition_eur is not None:
        clauses.append("tuition_non_eu_eur IS NOT NULL AND tuition_non_eu_eur <= ?")
        params.append(int(max_tuition_eur))
    if max_ielts is not None:
        clauses.append("ielts_min IS NOT NULL AND ielts_min <= ?")
        params.append(float(max_ielts))
    if gre_policy:
        gp = gre_policy.lower()
        if gp in ("no_gre", "not_required", "none_or_optional"):
            clauses.append("gre_policy IN ('none', 'optional', 'recommended')")
        else:
            clauses.append("LOWER(gre_policy) = ?")
            params.append(gp)
    if source_type:
        clauses.append("source_type = ?")
        params.append(source_type)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    order = (
        "ORDER BY CASE source_type "
        "WHEN 'curated_official' THEN 0 "
        "WHEN 'llm_extracted' THEN 1 "
        "ELSE 2 END, university, name"
    )
    sql = f"SELECT * FROM programs {where} {order} LIMIT ?"
    params.append(max(1, min(limit, 100)))
    rows = [_row_to_program(r) for r in conn.execute(sql, params).fetchall()]
    conn.close()
    return rows


def get_program_by_id(program_id: str, db_path: Path = DB_PATH) -> dict | None:
    ensure_db(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM programs WHERE id = ?", (program_id,)).fetchone()
    conn.close()
    return _row_to_program(row) if row else None


def db_stats(db_path: Path = DB_PATH) -> dict:
    ensure_db(db_path)
    conn = sqlite3.connect(db_path)
    total = conn.execute("SELECT COUNT(*) FROM programs").fetchone()[0]
    by_src = dict(conn.execute("SELECT source_type, COUNT(*) FROM programs GROUP BY source_type").fetchall())
    free = conn.execute("SELECT COUNT(*) FROM programs WHERE tuition_non_eu_eur = 0").fetchone()[0]
    cs_ai = conn.execute(
        "SELECT COUNT(*) FROM programs WHERE LOWER(name) LIKE '%computer%' OR LOWER(name) LIKE '%informat%' "
        "OR LOWER(name) LIKE '%artificial intelligence%' OR LOWER(name) LIKE '%data science%' "
        "OR LOWER(name) LIKE '%machine learning%' OR LOWER(field) LIKE '%computer%'"
    ).fetchone()[0]
    unis = conn.execute("SELECT COUNT(DISTINCT university) FROM programs").fetchone()[0]
    conn.close()
    return {
        "total_programs": total,
        "distinct_universities": unis,
        "tuition_free_programs": free,
        "cs_ai_ds_programs": cs_ai,
        "by_source": by_src,
    }
