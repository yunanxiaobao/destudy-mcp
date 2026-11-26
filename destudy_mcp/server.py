"""DeStudy MCP Server v0.3 — End-to-End German Master's DIY Application Workbench.

Supports both `mcp` v1 (`FastMCP`) and `mcp` v2 (`MCPServer`), stdio & streamable-http.
"""
from __future__ import annotations

import json
import os
import sys
from typing import Any

try:
    from mcp.server.mcpserver import MCPServer as _MCPServer
    _IS_MCP_V2 = True
except ImportError:
    from mcp.server.fastmcp import FastMCP as _MCPServer
    _IS_MCP_V2 = False

from destudy_mcp import core

INSTRUCTIONS = (
    "End-to-end German Master's DIY Application Workbench for Chinese & international students.\n"
    "CORE WORKFLOW RULES:\n"
    "1. CANDIDATE DISCOVERY vs LIVE VERIFICATION: Use `search_programs` (1,611 DAAD + official programs) to filter "
    "candidate schools and get official URLs. NEVER rely solely on cached catalog notes for current-year deadlines, "
    "GRE, IELTS, or ECTS rules — always verify specific target programs live on their official URL via web search, "
    "then persist verified rules into the user's shortlist via `manage_workspace(action='upsert_shortlist', ...)`.\n"
    "2. DETERMINISTIC TOOLS: Never mentally compute Bavarian grades, target-GPA simulations, ECTS conversions, "
    "CV gaps, budgets, or timelines — call `analyze_transcript_and_gpa`, `audit_ects_and_modules`, "
    "`validate_cv_timeline`, `calc_study_budget`, and `build_timeline`.\n"
    "3. MODULE HANDBOOK SUPPORT: When a student has not yet written English course descriptions (Module Handbook), "
    "call `generate_module_handbook_template` to produce a German-university-compliant English draft ready for "
    "faculty stamping.\n"
    "4. PROACTIVE CHECKLIST / TODOLIST: At the start of planning, check `manage_workspace(action='get_summary')`. "
    "Once you know enough about the user's background, intake, APS/language status, or target shortlist, call "
    "`manage_todo_plan(action='auto_generate', ...)` to provide a prioritized P0/P1/P2/P3 Checklist / TodoList."
)

mcp = _MCPServer("destudy", instructions=INSTRUCTIONS)


# ------------------------------------------------------------------ 1. Discovery Tools
@mcp.tool()
def search_programs(
    keyword: str | None = None,
    university: str | None = None,
    city: str | None = None,
    language: str | None = None,
    intake: str | None = None,
    max_tuition_eur: int | None = None,
    max_ielts: float | None = None,
    gre_policy: str | None = None,
    limit: int = 12,
) -> list[dict]:
    """Filter the 1,600+ German Master's program SQLite catalog for candidate discovery & official URLs.
    After selecting specific target programs, ALWAYS verify current-semester admission statutes live on `url`.

    Args:
        keyword: English subject/title keyword(s), supports " OR " (e.g. "Artificial Intelligence OR Data Science").
        university: University name substring (e.g. "KIT", "TUM", "Dresden", "RWTH", "Saarland").
        city: German city in English/German (e.g. "Munich", "Berlin", "Dresden", "Aachen").
        language: Teaching language ("English" or "German").
        intake: "WS" (winter) or "SS" (summer).
        max_tuition_eur: Max non-EU tuition per semester in EUR (pass 0 for tuition-free programs).
        max_ielts: Max minimum IELTS score in catalog metadata.
        gre_policy: "no_gre", "mandatory", "optional", "recommended", or "none".
        limit: Max rows (1-30, default 12).
    """
    return core.search_programs(
        keyword=keyword,
        university=university,
        city=city,
        language=language,
        intake=intake,
        max_tuition_eur=max_tuition_eur,
        max_ielts=max_ielts,
        gre_policy=gre_policy,
        limit=max(1, min(limit, 30)),
    )


@mcp.tool()
def get_program(program_id: str) -> dict:
    """Get catalog record & official URL for one program by ID (e.g. 'kit-cs', 'tud-cs', 'daad-...')."""
    return core.get_program(program_id) or {"error": f"Program '{program_id}' not found"}


@mcp.tool()
def get_program_stats() -> dict:
    """Summary counts of the 1,600+ German Master's SQLite catalog."""
    return core.get_program_stats()


# ------------------------------------------------------------------ 2. Academic & Document Tools
@mcp.tool()
def analyze_transcript_and_gpa(
    score: float | None = None,
    courses: list[dict[str, Any]] | None = None,
    max_score: float = 100.0,
    min_pass: float = 60.0,
    target_german_grade: float | None = None,
    current_credits: float | None = None,
    remaining_credits: float | None = None,
) -> dict:
    """Convert GPA / 0-100 average OR parse a full course list into German 1.0-5.0 Bavarian grades
    (truncated after 1 decimal), compute Core Major GPA (excluding ideological/PE courses), and run a
    What-If Target GPA Simulator for remaining credits.

    Args:
        score: Overall average score (if not passing `courses`).
        courses: Optional list of `{"name": "高等数学", "credits": 5.0, "score": 88}` (supports 优/良/中/及格 and skips 合格/通过).
        max_score: Maximum possible grade on transcript (default 100).
        min_pass: Minimum passing grade on transcript (default 60).
        target_german_grade: Optional target German grade to simulate (e.g. 2.0 or 1.9).
        current_credits: Completed graded credits (used when `score` is passed without `courses`).
        remaining_credits: Remaining credits before graduation for What-If simulation (e.g. 30.0).
    """
    return core.analyze_transcript_and_gpa(
        score=score,
        courses=courses,
        max_score=max_score,
        min_pass=min_pass,
        target_german_grade=target_german_grade,
        current_credits=current_credits,
        remaining_credits=remaining_credits,
    )


@mcp.tool()
def audit_ects_and_modules(
    courses: list[dict[str, Any]],
    total_graduation_credits: float = 160.0,
    degree_years: int = 4,
    target_track: str = "auto",
) -> dict:
    """Convert Chinese undergraduate credits into German ECTS (both 180-ECTS and 240-ECTS scales),
    categorize courses into German STEM disciplinary pillars (`cs`, `ds_ai`, `ee_it`, `me_auto`),
    and detect fatal Chinese curriculum blind spots (e.g. missing Theoretical CS Automata, missing
    EE Electromagnetic Fields, missing ME Thermodynamics/Fluids, or TM1/TM2/TM3 splitting).

    Args:
        courses: List of `{"name": "...", "credits": 4.0, "score": 85, "category": optional}`.
        total_graduation_credits: Total Chinese credits required for the Bachelor's degree (e.g. 150-170).
        degree_years: Standard duration of Bachelor's program in years (default 4).
        target_track: `"auto"` (infer from courses), `"cs"` (Computer Science), `"ds_ai"` (Data Science / AI),
                      `"ee_it"` (Electrical/Electronic/Automation/Comms), or `"me_auto"` (Mechanical/Automotive/Robotics/Mechatronics).
    """
    return core.audit_ects_and_modules(
        courses=courses,
        total_graduation_credits=total_graduation_credits,
        degree_years=degree_years,
        target_track=target_track,
    )


@mcp.tool()
def generate_module_handbook_template(
    university_cn_en: str = "[Your University Name]",
    major_en: str = "B.Eng. in Computer Science and Technology",
    total_grad_credits: float = 160.0,
    contact_hours_per_credit: int = 16,
    courses: list[dict[str, Any]] | None = None,
) -> dict:
    """Generate a German-university-compliant English Module Handbook (Course Description) Markdown draft
    with ECTS/Workload conversion notes, Learning Outcomes, Syllabus structure, and Official Dean's Stamp block.
    Ideal when the user has not written course descriptions yet or their university lacks an English syllabus.

    Args:
        university_cn_en: Undergraduate university name in English (and Chinese).
        major_en: English title of undergraduate degree & major.
        total_grad_credits: Total credits required for graduation (default 160).
        contact_hours_per_credit: Lecture/lab contact hours per Chinese credit (typically 16 or 18).
        courses: Optional list of `{"code": "CS201", "name_en": "...", "name_cn": "...", "semester": "3", "credits": 4.0, "assessment": "...", "topics": "...", "literature": "..."}`.
    """
    return core.generate_module_handbook_template(
        university_cn_en=university_cn_en,
        major_en=major_en,
        total_grad_credits=total_grad_credits,
        contact_hours_per_credit=contact_hours_per_credit,
        courses=courses,
    )


@mcp.tool()
def validate_cv_timeline(
    entries: list[dict[str, str]],
    reference_ym: str | None = None,
    max_allowed_gap_months: int = 2,
) -> dict:
    """Check that a German Tabular CV (Tabellarischer Lebenslauf) has no unexplained chronological gaps
    (`lückenlos` requirement from high school graduation to present).

    Args:
        entries: List of `{"start": "YYYY-MM", "end": "YYYY-MM" or "present", "title": "..."}`.
        reference_ym: Optional end month `"YYYY-MM"` (defaults to current month).
        max_allowed_gap_months: Max gap in months before flagging (default 2).
    """
    return core.validate_cv_timeline(
        entries=entries,
        reference_ym=reference_ym,
        max_allowed_gap_months=max_allowed_gap_months,
    )


@mcp.tool()
def calc_study_budget(
    city: str = "Dresden",
    tuition_per_semester_eur: int = 0,
    semesters: int = 4,
    num_uni_assist_schools: int = 2,
    include_gre: bool = False,
    eur_to_cny: float = 7.8,
) -> dict:
    """Calculate (1) 12-month Visa Blocked Account (Sperrkonto), (2) upfront application costs (APS, IELTS, GRE,
    tiered uni-assist fees 75€ + 30€*(n-1), visa, flight), and (3) realistic 2-year total cost by German city tier."""
    return core.calc_study_budget(
        city=city,
        tuition_per_semester_eur=tuition_per_semester_eur,
        semesters=semesters,
        num_uni_assist_schools=num_uni_assist_schools,
        include_gre=include_gre,
        eur_to_cny=eur_to_cny,
    )


# ------------------------------------------------------------------ 3. Stateful Workbench & Checklist Tools
@mcp.tool()
def manage_workspace(
    action: str = "get_summary",
    profile_updates: dict[str, Any] | None = None,
    shortlist_item: dict[str, Any] | None = None,
    program_id: str | None = None,
) -> dict:
    """Manage the student's persistent personal profile and shortlisted target programs (`data/user_workspace.db`).

    Args:
        action: One of `"get_summary"`, `"update_profile"`, `"upsert_shortlist"`, `"remove_shortlist"`.
        profile_updates: Dict of student facts to save when `action="update_profile"` (e.g. `major`, `gpa`, `german_grade`, `target_intake`, `has_aps`, `has_language_score`, `undergrad_type`).
        shortlist_item: Dict when `action="upsert_shortlist"`: `program_id`, `university`, `program_name`, `tier` (`reach`/`match`/`safety`), `intake`, `verified_deadline` (`MM-DD` or `YYYY-MM-DD`), `portal_type` (`uni-assist_vpd` / `direct_portal`), `gre_rule`, `lang_rule`, `ects_notes`, `postal_required` (bool), `official_url`, `status`, `notes`.
        program_id: Target `program_id` when `action="remove_shortlist"`.
    """
    return core.manage_workspace(
        action=action,
        profile_updates=profile_updates,
        shortlist_item=shortlist_item,
        program_id=program_id,
    )


@mcp.tool()
def manage_todo_plan(
    action: str = "list",
    intake: str | None = None,
    has_aps: bool | None = None,
    has_language_score: bool | None = None,
    needs_gre: bool | None = None,
    has_module_handbook: bool = False,
    todo_id: int | None = None,
    new_status: str | None = None,
    custom_item: dict[str, str] | None = None,
) -> dict:
    """Generate, view, or check off the student's personalized prioritized Checklist / TodoList (`P0` next 2 weeks,
    `P1` this month, `P2` pre-application, `P3` post-admission visa). Call `action='auto_generate'` once you know
    enough about the student's situation and target schools!

    Args:
        action: `"auto_generate"` | `"list"` | `"update_status"` | `"add"` | `"clear"`.
        intake: Target semester (e.g. `"WS2027"` or `"SS2027"`).
        has_aps: Whether the user already holds the APS certificate.
        has_language_score: Whether the user already has qualifying IELTS/TOEFL/German scores.
        needs_gre: Whether any target program requires/recommends GRE.
        has_module_handbook: Whether the user already has a stamped English Module Handbook PDF.
        todo_id: Item ID when `action="update_status"`.
        new_status: `"todo"` | `"in_progress"` | `"done"` | `"skipped"`.
        custom_item: `{"title": "...", "priority": "P0_urgent_next_2_weeks", "category": "Documents", "due_date": "YYYY-MM-DD", "notes": "..."}` when `action="add"`.
    """
    return core.manage_todo_plan(
        action=action,
        intake=intake,
        has_aps=has_aps,
        has_language_score=has_language_score,
        needs_gre=needs_gre,
        has_module_handbook=has_module_handbook,
        todo_id=todo_id,
        new_status=new_status,
        custom_item=custom_item,
    )


@mcp.tool()
def build_timeline(
    intake: str,
    program_ids: list[str] | None = None,
    has_aps: bool = False,
    has_language_score: bool = False,
) -> dict:
    """Build a backwards-planned milestone schedule from target intake & shortlisted/catalog deadlines."""
    return core.build_timeline(
        intake=intake,
        program_ids=program_ids,
        has_aps=has_aps,
        has_language_score=has_language_score,
    )


# ------------------------------------------------------------------ Resources & Prompts
@mcp.resource("destudy://stats")
def stats_resource() -> str:
    return json.dumps(core.get_program_stats(), ensure_ascii=False, indent=2)


@mcp.resource("destudy://workspace")
def workspace_resource() -> str:
    return json.dumps(core.manage_workspace("get_summary"), ensure_ascii=False, indent=2)


@mcp.resource("destudy://todos")
def todos_resource() -> str:
    return core.manage_todo_plan("list")["markdown_checklist"]


@mcp.prompt()
def aps_mock_interview(courses_summary: str, language: str = "English") -> str:
    """Run a realistic Beijing/Shanghai APS technical mock interview based on the student's transcript."""
    return (
        f"You are a technical examiner at APS China (Akademische Prüfstelle Beijing/Shanghai) conducting a "
        f"realistic {language} mock interview for a Chinese undergraduate applicant.\n"
        f"Applicant's courses / thesis:\n{courses_summary}\n\n"
        "Follow authentic APS interview mechanics:\n"
        "1. Start with ONE short 3-minute written warm-up problem from a high-credit core major course.\n"
        "2. Ask ONE question at a time across 4–5 turns, drilling from surface definitions down to concrete formulas, "
        "diagrams/block charts the student would sketch on scratch paper, and edge cases.\n"
        "3. After each student reply, briefly critique clarity (APS rewards concise, structured explanations + drawing "
        "over memorized textbook paragraphs), give a cleaner phrasing, and ask the next follow-up."
    )


@mcp.prompt()
def motivation_letter_review(target_program: str, letter: str) -> str:
    """Critique and rewrite a Motivation Letter in authentic German academic style (anti-US-fluff)."""
    return (
        f"You are a German university admissions committee professor reviewing a Motivationsschreiben for: {target_program}.\n"
        "Audit and rewrite the draft strictly following German academic admissions culture:\n"
        "1. Ruthlessly cut childhood stories, emotional clichés, and generic praise of Germany or university rankings.\n"
        "2. Anchor paragraph 1–2 in concrete undergraduate modules (ECTS), thesis methodology, and technical projects.\n"
        "3. Connect explicitly to named specialization tracks, official modules (from Modulhandbuch), and 1–2 relevant "
        "chairs/institutes (Lehrstühle) of the target program.\n"
        "4. Keep strict 1 to 1.5 A4 page length and sober, factual academic tone.\n\n"
        f"Draft:\n{letter}"
    )


def main() -> None:
    if "--http" in sys.argv:
        host = os.getenv("MCP_HOST", "127.0.0.1")
        port = int(os.getenv("MCP_PORT", "8765"))
        if _IS_MCP_V2:
            mcp.run(transport="streamable-http", host=host, port=port)
        else:
            mcp.settings.host = host
            mcp.settings.port = port
            mcp.run(transport="streamable-http")
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
