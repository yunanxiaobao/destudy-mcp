"""Comprehensive unit, latency, and MCP stdio integration tests for `destudy-mcp` v0.3."""
from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

from destudy_mcp import core
from destudy_mcp.db import DB_PATH, build_db, parse_tuition_eur

ROOT = Path(__file__).resolve().parents[1]


def setup_module():
    # Rebuild catalog DB preserving cached DAAD courses
    build_db(DB_PATH)


def test_parse_tuition_decimal_fix():
    assert parse_tuition_eur("no tuition fees") == 0
    assert parse_tuition_eur("1,500.00 EUR") == 1500
    assert parse_tuition_eur("1.500,00 €") == 1500


def test_transcript_parser_and_target_gpa_simulator():
    courses = [
        {"name": "高等数学A", "credits": 5.0, "score": 88},
        {"name": "数据结构", "credits": 4.0, "score": "优"},       # mapped -> 90
        {"name": "操作系统", "credits": 4.0, "score": 82},
        {"name": "体育", "credits": 2.0, "score": 72},           # general-ed excluded from core_major_only
        {"name": "形势与政策", "credits": 1.0, "score": "合格"},   # pass/fail excluded completely
    ]
    res = core.analyze_transcript_and_gpa(
        courses=courses,
        target_german_grade=2.0,
        remaining_credits=25.0,
    )
    assert res["excluded_pass_fail_courses"] == ["形势与政策"]
    assert res["overall"]["graded_credits"] == 15.0
    assert res["core_major_only"]["core_credits"] == 13.0
    assert res["core_major_only"]["weighted_average"] > res["overall"]["weighted_average"]
    assert res["target_simulation"]["achievable"] is True

    # Truncation rule check: 84.2 -> 2.185 -> truncated 2.1
    single = core.analyze_transcript_and_gpa(score=84.2)
    assert single["overall"]["german_grade"] == 2.1


def test_ects_audit_across_four_stem_tracks():
    # 1. CS track: Theoretical CS trap & Compiler partial credit rescue
    cs_courses = [
        {"name": "高等数学", "credits": 10.0, "score": 86},
        {"name": "线性代数", "credits": 3.0, "score": 90},
        {"name": "概率论与数理统计", "credits": 3.0, "score": 85},
        {"name": "数据结构", "credits": 4.0, "score": 88, "category": "Theoretical_CS"},  # deliberate trap!
        {"name": "编译原理", "credits": 3.5, "score": 84},
        {"name": "操作系统", "credits": 4.0, "score": 87},
    ]
    audit_cs = core.audit_ects_and_modules(cs_courses, total_graduation_credits=160.0, target_track="cs")
    assert audit_cs["pillar_summary"]["Mathematics"]["ects_240_scale"] == 24.0
    assert any("数据结构" in w for w in audit_cs["warnings_and_remedies"])
    assert any("编译原理" in w for w in audit_cs["warnings_and_remedies"])

    # 2. EE/ETIT track: Automation major missing Electromagnetic Fields (电磁场)
    ee_courses = [
        {"name": "高等数学", "credits": 10.0},
        {"name": "电路原理", "credits": 4.5},
        {"name": "模拟电子技术", "credits": 4.0},
        {"name": "数字电子技术", "credits": 3.5},
        {"name": "自动控制原理", "credits": 4.0},
        {"name": "信号与系统", "credits": 3.5},
    ]
    audit_ee = core.audit_ects_and_modules(ee_courses, total_graduation_credits=160.0, target_track="auto")
    assert audit_ee["target_track"] == "ee_it"
    assert any("电磁场" in w for w in audit_ee["warnings_and_remedies"])

    # 3. Mechanical (Maschinenbau) track: Missing Thermo/Fluid & TM1-TM3 split guidance
    me_courses = [
        {"name": "高等数学", "credits": 10.0},
        {"name": "理论力学", "credits": 4.0},
        {"name": "材料力学", "credits": 4.0},
        {"name": "机械原理", "credits": 3.5},
        {"name": "机械设计", "credits": 4.0},
        {"name": "控制工程基础", "credits": 3.0},
    ]
    audit_me = core.audit_ects_and_modules(me_courses, total_graduation_credits=160.0, target_track="auto")
    assert audit_me["target_track"] == "me_auto"
    assert any("热流" in w for w in audit_me["warnings_and_remedies"])
    assert any("TM1" in w for w in audit_me["warnings_and_remedies"])

    # 4. Data Science / AI track: Low statistics ECTS & tool course misclassification
    ds_courses = [
        {"name": "高等数学", "credits": 10.0},
        {"name": "线性代数", "credits": 3.0},
        {"name": "概率论与数理统计", "credits": 3.0},
        {"name": "Python大数据处理", "credits": 3.0, "category": "Probability_Statistics_Optimization"},
        {"name": "机器学习", "credits": 3.5},
        {"name": "数据结构与算法", "credits": 4.0},
        {"name": "数据库系统", "credits": 3.5},
        {"name": "软件工程", "credits": 3.0},
        {"name": "操作系统", "credits": 4.0},
    ]
    audit_ds = core.audit_ects_and_modules(ds_courses, total_graduation_credits=160.0, target_track="ds_ai")
    assert any("Python大数据处理" in w for w in audit_ds["warnings_and_remedies"])
    assert any("概率统计与优化学分偏低" in w for w in audit_ds["warnings_and_remedies"])


def test_module_handbook_generator_and_cv_validator():
    mh = core.generate_module_handbook_template(
        university_cn_en="Tongji University (同济大学)",
        major_en="B.Eng. Computer Science",
        total_grad_credits=160.0,
    )
    assert "Präsenzzeit" in mh["markdown_template"]
    assert "Official Seal / Stamp" in mh["markdown_template"]

    # CV with an unexplained 5-month gap after graduation
    cv_bad = core.validate_cv_timeline(
        [
            {"start": "2018-09", "end": "2021-06", "title": "High School (Gaokao)"},
            {"start": "2021-09", "end": "2025-06", "title": "B.Eng. Computer Science"},
        ],
        reference_ym="2025-12",
    )
    assert cv_bad["is_gap_free_lueckenlos"] is False
    assert any(g["months"] == 6 for g in cv_bad["gaps_detected"])

    cv_good = core.validate_cv_timeline(
        [
            {"start": "2018-09", "end": "2021-06", "title": "High School"},
            {"start": "2021-09", "end": "2025-06", "title": "B.Eng. Computer Science"},
            {"start": "2025-07", "end": "present", "title": "APS & IELTS Preparation + Research"},
        ],
        reference_ym="2025-12",
    )
    assert cv_good["is_gap_free_lueckenlos"] is True


def test_budget_workspace_and_todo_checklist(tmp_path: Path):
    # Tiered uni-assist fee: 3 schools -> 75 + 2*30 = 135 EUR
    b_munich = core.calc_study_budget(city="Munich", tuition_per_semester_eur=6000, num_uni_assist_schools=3, include_gre=True)
    b_dresden = core.calc_study_budget(city="Dresden", tuition_per_semester_eur=0, num_uni_assist_schools=1)
    assert b_munich["sperrkonto_first_year"]["total_12m_eur"] == 992 * 12
    assert b_munich["full_program_estimate"]["total_in_germany_eur"] > b_dresden["full_program_estimate"]["total_in_germany_eur"]

    # Isolated temporary workspace DB
    ws_db = tmp_path / "test_user_workspace.db"
    core.manage_workspace(
        action="update_profile",
        profile_updates={"major": "Computer Science", "gpa": 84.2, "target_intake": "WS2027", "has_aps": False},
        user_db_path=ws_db,
    )
    core.manage_workspace(
        action="upsert_shortlist",
        shortlist_item={
            "program_id": "kit-cs",
            "university": "KIT",
            "program_name": "M.Sc. Computer Science",
            "tier": "reach",
            "intake": "WS2027",
            "verified_deadline": "06-15",
            "portal_type": "direct_portal",
            "gre_rule": "Mandatory: V>=151, Q>=164, AW>=4.0",
        },
        user_db_path=ws_db,
    )
    summary = core.manage_workspace(action="get_summary", user_db_path=ws_db)
    assert summary["profile"]["gpa"] == 84.2
    assert summary["shortlist_count"] == 1

    todo_res = core.manage_todo_plan(
        action="auto_generate",
        intake="WS2027",
        has_aps=False,
        has_language_score=False,
        has_module_handbook=False,
        today=date(2026, 11, 25),
        user_db_path=ws_db,
    )
    assert todo_res["total"] >= 6
    assert "Module Handbook" in todo_res["markdown_checklist"]
    assert "GRE" in todo_res["markdown_checklist"]

    first_id = todo_res["todos"][0]["id"]
    updated = core.manage_todo_plan(
        action="update_status", todo_id=first_id, new_status="done", user_db_path=ws_db
    )
    assert updated["done_count"] == 1
    assert "[x]" in updated["markdown_checklist"]


def test_mcp_stdio_v03_roundtrip():
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def _run():
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "destudy_mcp.server"],
            cwd=str(ROOT),
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                tools_resp = await session.list_tools()
                names = {t.name for t in tools_resp.tools}
                expected = {
                    "search_programs",
                    "get_program",
                    "get_program_stats",
                    "analyze_transcript_and_gpa",
                    "audit_ects_and_modules",
                    "generate_module_handbook_template",
                    "validate_cv_timeline",
                    "calc_study_budget",
                    "manage_workspace",
                    "manage_todo_plan",
                    "build_timeline",
                }
                assert expected.issubset(names)

                t0 = time.perf_counter()
                res = await session.call_tool(
                    "analyze_transcript_and_gpa",
                    {"score": 83.6, "current_credits": 120, "remaining_credits": 35, "target_german_grade": 2.0},
                )
                rpc_ms = (time.perf_counter() - t0) * 1000
                assert not res.is_error
                assert rpc_ms < 200

                prompts = {p.name for p in (await session.list_prompts()).prompts}
                assert {"aps_mock_interview", "motivation_letter_review"}.issubset(prompts)

    asyncio.run(_run())
