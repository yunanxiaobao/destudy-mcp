"""Pure-stdlib DIY German Master's Application Workbench tools (v0.3).

All tools are deterministic, sub-10ms, and immune to single-school webpage staleness:
  1. Candidate discovery (`search_programs`, `get_program`, `get_program_stats`)
  2. Transcript parser, Bavarian grade converter & target-GPA simulator (`analyze_transcript_and_gpa`)
  3. ECTS conversion & GI 4-pillar module matching + Theoretical CS trap detector (`audit_ects_and_modules`)
  4. Standardized German-style English Module Handbook generator (`generate_module_handbook_template`)
  5. German gap-free (`lückenlos`) CV chronology validator (`validate_cv_timeline`)
  6. Multi-school upfront + 2-year city/state study budget calculator (`calc_study_budget`)
  7. Persistent personal profile & shortlist CRM (`manage_workspace`)
  8. Personalized prioritized Checklist / TodoList generator & tracker (`manage_todo_plan`)
  9. Backwards milestone timeline planner (`build_timeline`)
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

from destudy_mcp.db import (
    DB_PATH,
    FACTS_PATH,
    USER_DB_PATH,
    db_stats,
    ensure_workspace_db,
    get_program_by_id,
    now_iso,
    query_programs,
)

# Standard Chinese 5-tier / letter grade conversions used when transcripts mix numeric & qualitative grades
GRADE_TEXT_MAP: dict[str, float] = {
    "优": 90.0, "优秀": 90.0, "excellent": 90.0, "a": 92.0, "a+": 95.0, "a-": 88.0,
    "良": 80.0, "良好": 80.0, "good": 80.0, "b+": 85.0, "b": 80.0, "b-": 77.0,
    "中": 70.0, "中等": 70.0, "average": 70.0, "fair": 70.0, "c+": 75.0, "c": 70.0,
    "及格": 60.0, "pass_graded": 60.0, "d": 62.0,
}
PASS_FAIL_LABELS = {"合格", "通过", "pass", "p", "免修", "exempt", "satisfactory", "s"}
GENERAL_ED_KEYWORDS = (
    "思想道德", "马克思主义", "毛泽东", "习近平", "近代史", "形势与政策", "军事", "军训",
    "体育", "体能", "健康教育", "劳动教育", "心理健康", "大学语文", "职业规划", "就业指导",
    "physical education", "military", "ideological", "political",
)

# Multi-track German STEM curriculum classification & fatal Chinese syllabus blind-spot rules
TRACK_PILLAR_RULES: dict[str, list[tuple[str, tuple[str, ...]]]] = {
    "cs": [
        ("Theoretical_CS", (
            "自动机", "形式语言", "可计算性", "计算理论", "计算复杂", "复杂度", "数理逻辑", "形式化方法",
            "automata", "formal language", "computability", "complexity", "theory of computation",
            "mathematical logic", "formal verification", "petri", "turing",
        )),
        ("Theo_Partial_Candidates", (
            "编译原理", "编译技术", "算法设计与分析", "算法分析", "离散数学",
            "compiler", "algorithm design", "analysis of algorithms", "discrete math",
        )),
        ("Mathematics", (
            "高等数学", "微积分", "数学分析", "线性代数", "概率论", "数理统计", "随机过程",
            "数值分析", "计算方法", "最优化", "凸优化", "复变函数", "积分变换", "常微分方程", "运筹学",
            "calculus", "mathematical analysis", "linear algebra", "probability", "statistics",
            "stochastic", "numerical", "optimization", "differential equation",
        )),
        ("Computer_Engineering", (
            "计算机组成", "体系结构", "微机原理", "嵌入式", "数字逻辑", "数字电路", "模拟电路",
            "电路原理", "信号与系统", "单片机", "硬件", "计算机网络", "通信原理", "芯片", "fpga", "verilog",
            "computer organization", "computer architecture", "digital logic", "circuit",
            "embedded", "microprocessor", "computer network", "hardware", "signals and systems",
        )),
        ("Practical_CS", (
            "程序设计", "c语言", "c++", "java", "python", "面向对象", "数据结构", "操作系统",
            "数据库", "软件工程", "人工智能", "机器学习", "深度学习", "计算机视觉", "自然语言处理",
            "数据挖掘", "计算机图形学", "信息安全", "密码学", "分布式", "云计算", "大数据", "web",
            "programming", "data structure", "operating system", "database", "software engineering",
            "artificial intelligence", "machine learning", "deep learning", "computer graphics",
            "cybersecurity", "cryptography", "distributed", "human-computer",
        )),
        ("Thesis_Project", (
            "毕业设计", "毕业论文", "综合实训", "课程设计", "科研训练",
            "bachelor thesis", "thesis", "capstone", "final project",
        )),
    ],
    "ds_ai": [
        ("Probability_Statistics_Optimization", (
            "概率论", "数理统计", "随机过程", "统计学习", "回归分析", "时间序列", "多元统计", "贝叶斯",
            "最优化", "凸优化", "运筹学", "数值分析", "计算方法",
            "probability", "statistics", "stochastic", "regression", "time series", "bayesian",
            "optimization", "convex", "numerical",
        )),
        ("Math_Analysis_Linear_Algebra", (
            "高等数学", "微积分", "数学分析", "线性代数", "高等代数", "矩阵论", "离散数学", "常微分方程", "实变函数",
            "calculus", "mathematical analysis", "linear algebra", "matrix", "discrete math", "differential equation",
        )),
        ("Core_ML_AI_Data", (
            "人工智能", "机器学习", "深度学习", "数据挖掘", "数据科学", "计算机视觉", "自然语言处理",
            "模式识别", "强化学习", "知识图谱", "信息检索", "推荐系统",
            "artificial intelligence", "machine learning", "deep learning", "data mining", "data science",
            "computer vision", "natural language", "pattern recognition", "reinforcement learning",
        )),
        ("CS_Foundations_Systems", (
            "程序设计", "c语言", "c++", "java", "python", "面向对象", "数据结构", "算法",
            "数据库", "操作系统", "计算机网络", "软件工程", "分布式", "大数据", "云计算",
            "programming", "data structure", "algorithm", "database", "operating system",
            "computer network", "software engineering", "distributed", "big data",
        )),
        ("Thesis_Project", (
            "毕业设计", "毕业论文", "综合实训", "课程设计", "科研训练",
            "bachelor thesis", "thesis", "capstone", "final project",
        )),
    ],
    "ee_it": [
        ("Electromagnetic_Fields_Physics", (
            "电磁场", "电磁波", "电动力学", "微波技术", "天线", "大学物理", "普通物理", "半导体物理", "固体物理",
            "electromagnetic", "maxwell", "electrodynamics", "microwave", "antenna", "physics", "semiconductor physics",
        )),
        ("Higher_Mathematics", (
            "高等数学", "微积分", "数学分析", "线性代数", "复变函数", "积分变换", "概率论", "数理统计",
            "随机过程", "常微分方程", "偏微分方程", "矢量分析", "数值分析", "计算方法",
            "calculus", "linear algebra", "complex", "integral transform", "laplace", "fourier",
            "probability", "statistics", "stochastic", "differential equation", "numerical",
        )),
        ("Circuits_and_Electronics", (
            "电路原理", "电路分析", "电路基础", "模拟电子", "模拟电路", "模电", "数字电子", "数字电路", "数电",
            "数字逻辑", "电力电子", "高频电子", "集成电路", "cmos", "电机学", "电力系统", "供配电", "高电压",
            "circuit", "analog electronic", "digital electronic", "digital logic", "power electronic",
            "integrated circuit", "electrical machine", "power system",
        )),
        ("Signals_Control_Communications", (
            "信号与系统", "数字信号处理", "dsp", "自动控制", "现代控制", "控制工程", "过程控制", "运动控制",
            "通信原理", "移动通信", "信息论", "编码理论", "传感器", "检测技术", "仪器",
            "signals and systems", "signal processing", "control", "regelungstechnik", "communication",
            "information theory", "sensor", "measurement",
        )),
        ("Embedded_Computing_Software", (
            "程序设计", "c语言", "c++", "python", "数据结构", "微机原理", "单片机", "嵌入式",
            "计算机组成", "计算机网络", "fpga", "verilog", "vhdl", "操作系统",
            "programming", "microcontroller", "microprocessor", "embedded", "fpga", "computer network",
        )),
        ("Thesis_Project", (
            "毕业设计", "毕业论文", "综合实训", "课程设计", "电工实习", "电子工艺实习",
            "bachelor thesis", "thesis", "capstone", "final project",
        )),
    ],
    "me_auto": [
        ("Engineering_Mechanics_TM1_TM3", (
            "理论力学", "静力学", "运动学", "动力学", "材料力学", "工程力学", "弹性力学", "结构力学", "振动", "有限元",
            "statics", "strength of materials", "elastostatics", "dynamics", "kinematics",
            "engineering mechanics", "technische mechanik", "finite element", "vibration",
        )),
        ("Thermo_Fluid_Heat_Transfer", (
            "工程热力学", "热力学", "流体力学", "工程流体", "传热学", "热工基础", "空气动力学", "内燃机", "动力机械",
            "thermodynamics", "thermodynamik", "fluid mechanics", "strömungsmechanik", "heat transfer",
            "wärmeübertragung", "aerodynamics",
        )),
        ("Engineering_Mathematics", (
            "高等数学", "微积分", "线性代数", "概率论", "数理统计", "复变函数", "积分变换",
            "常微分方程", "偏微分方程", "数值分析", "计算方法",
            "calculus", "linear algebra", "probability", "statistics", "differential equation", "numerical",
        )),
        ("Machine_Design_Materials_Manufacturing", (
            "机械制图", "工程制图", "画法几何", "机械原理", "机械设计", "工程材料", "机械工程材料", "材料科学基础",
            "金属工艺", "互换性", "公差", "机械制造", "制造技术", "成形", "cad", "汽车构造", "汽车理论", "汽车设计",
            "machine design", "machine element", "maschinenelemente", "technical drawing", "materials science",
            "werkstoffkunde", "manufacturing", "fertigungstechnik", "tolerance", "automotive", "vehicle",
        )),
        ("Control_Mechatronics_Electrical", (
            "控制工程", "自动控制", "现代控制", "测试技术", "传感器", "电工", "电子技术", "电工学",
            "机电传动", "液压", "气压", "单片机", "嵌入式", "机器人", "plc", "程序设计", "c语言", "python",
            "control", "mechatronics", "measurement", "electrical", "hydraulics", "pneumatics", "robotics", "programming",
        )),
        ("Thesis_Project", (
            "毕业设计", "毕业论文", "机械设计课程设计", "金工实习", "生产实习", "综合实训",
            "bachelor thesis", "thesis", "capstone", "final project",
        )),
    ],
}

TRACK_LABELS = {
    "cs": "Computer Science / Informatik (GI 4-Pillar Standard)",
    "ds_ai": "Data Science / Artificial Intelligence / Machine Learning",
    "ee_it": "Electrical Engineering & Information Technology (ETIT: 电气/电子/通信/自动化)",
    "me_auto": "Mechanical, Automotive, Robotics & Mechatronics (Maschinenbau: 机械/车辆/机电)",
}

CITY_LIVING_EUR_MONTH: dict[str, tuple[str, int]] = {
    "munich": ("high (Munich/Frankfurt tier)", 1350),
    "münchen": ("high (Munich/Frankfurt tier)", 1350),
    "frankfurt": ("high (Munich/Frankfurt tier)", 1250),
    "stuttgart": ("medium-high (Stuttgart/Hamburg tier)", 1120),
    "hamburg": ("medium-high (Stuttgart/Hamburg tier)", 1150),
    "berlin": ("medium (Berlin/Cologne/Karlsruhe/Freiburg tier)", 1080),
    "karlsruhe": ("medium (Berlin/Cologne/Karlsruhe/Freiburg tier)", 1020),
    "freiburg": ("medium (Berlin/Cologne/Karlsruhe/Freiburg tier)", 1050),
    "heidelberg": ("medium (Berlin/Cologne/Karlsruhe/Freiburg tier)", 1050),
    "cologne": ("medium (Berlin/Cologne/Karlsruhe/Freiburg tier)", 1080),
    "bonn": ("medium (Berlin/Cologne/Karlsruhe/Freiburg tier)", 1000),
    "aachen": ("affordable (Aachen/Darmstadt/Erlangen/Saarbrücken tier)", 940),
    "darmstadt": ("affordable (Aachen/Darmstadt/Erlangen/Saarbrücken tier)", 960),
    "erlangen": ("affordable (Aachen/Darmstadt/Erlangen/Saarbrücken tier)", 940),
    "saarbrücken": ("affordable (Aachen/Darmstadt/Erlangen/Saarbrücken tier)", 890),
    "saarbruecken": ("affordable (Aachen/Darmstadt/Erlangen/Saarbrücken tier)", 890),
    "dresden": ("very affordable (East Germany student-friendly tier)", 850),
    "leipzig": ("very affordable (East Germany student-friendly tier)", 860),
    "cottbus": ("very affordable (East Germany student-friendly tier)", 800),
    "chemnitz": ("very affordable (East Germany student-friendly tier)", 790),
}


@lru_cache(maxsize=1)
def load_facts() -> dict:
    return json.loads(FACTS_PATH.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- 1. Catalog Discovery
def search_programs(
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
    return query_programs(
        keyword=keyword,
        university=university,
        city=city,
        language=language,
        intake=intake,
        max_tuition_eur=max_tuition_eur,
        max_ielts=max_ielts,
        gre_policy=gre_policy,
        source_type=source_type,
        limit=limit,
        db_path=db_path,
    )


def get_program(program_id: str, db_path: Path = DB_PATH) -> dict | None:
    return get_program_by_id(program_id, db_path=db_path)


def get_program_stats(db_path: Path = DB_PATH) -> dict:
    return db_stats(db_path=db_path)


# ---------------------------------------------------------------- 2. Bavarian Grade & Transcript Simulator
def convert_grade(score: float, max_score: float = 100.0, min_pass: float = 60.0) -> dict:
    """Modified Bavarian Formula: N = 1 + 3 * (Nmax - Nd) / (Nmax - Nmin), truncated after 1 decimal."""
    if max_score <= min_pass:
        raise ValueError("max_score must be greater than min_pass")
    raw = 1 + 3 * (max_score - score) / (max_score - min_pass)
    clamped = min(max(raw, 1.0), 5.0)
    german = int(clamped * 10 + 1e-9) / 10
    if german <= 1.5:
        label = "sehr gut (very good)"
    elif german <= 2.5:
        label = "gut (good)"
    elif german <= 3.5:
        label = "befriedigend (satisfactory)"
    elif german <= 4.0:
        label = "ausreichend (sufficient)"
    else:
        label = "nicht bestanden (fail)"
    return {
        "input_score": round(score, 3),
        "german_grade": german,
        "raw_untruncated": round(raw, 4),
        "label": label,
        "formula": f"1 + 3 × ({max_score} − {score:.2f}) / ({max_score} − {min_pass}) = {raw:.3f} → truncated {german}",
        "note": "German scale: 1.0 best, 4.0 lowest pass (truncated after 1st decimal, never rounded).",
    }


def _parse_course_score(raw_score: float | int | str | None) -> tuple[float | None, str]:
    if raw_score is None:
        return None, "missing"
    if isinstance(raw_score, (int, float)):
        return float(raw_score), "numeric"
    s = str(raw_score).strip()
    low = s.lower()
    if low in PASS_FAIL_LABELS:
        return None, "pass_fail_excluded"
    if low in GRADE_TEXT_MAP:
        return GRADE_TEXT_MAP[low], f"mapped({s}->{GRADE_TEXT_MAP[low]})"
    try:
        return float(s), "numeric"
    except ValueError:
        return None, f"unparsed({s})"


def _is_general_ed(name: str) -> bool:
    low = name.lower()
    return any(k in low for k in GENERAL_ED_KEYWORDS)


def analyze_transcript_and_gpa(
    score: float | None = None,
    courses: list[dict[str, Any]] | None = None,
    max_score: float = 100.0,
    min_pass: float = 60.0,
    target_german_grade: float | None = None,
    current_credits: float | None = None,
    remaining_credits: float | None = None,
) -> dict:
    """Compute Bavarian grade from either a single average `score` OR a full `courses` list,
    separate Core Major GPA vs Overall GPA, and optionally run a What-If Target GPA simulation.
    """
    out: dict[str, Any] = {}
    eff_score = score
    eff_credits = current_credits or 0.0

    if courses:
        total_w = total_pts = 0.0
        core_w = core_pts = 0.0
        excluded_pf = []
        parsed_rows = []
        for c in courses:
            cname = str(c.get("name", "")).strip()
            cred = float(c.get("credits", 0.0) or 0.0)
            num_score, kind = _parse_course_score(c.get("score"))
            if num_score is None or cred <= 0:
                if kind == "pass_fail_excluded":
                    excluded_pf.append(cname)
                continue
            if num_score < min_pass:
                # Failed unretaken courses generally aren't counted until passed, flag it
                parsed_rows.append({"name": cname, "credits": cred, "score": num_score, "note": "below_min_pass"})
            total_w += cred
            total_pts += cred * num_score
            is_core = c.get("is_core")
            if is_core is None:
                is_core = not _is_general_ed(cname)
            if is_core:
                core_w += cred
                core_pts += cred * num_score
            parsed_rows.append({"name": cname, "credits": cred, "score": num_score, "is_core": bool(is_core)})

        if total_w > 0:
            eff_score = total_pts / total_w
            eff_credits = total_w
            out["overall"] = {
                "graded_credits": round(total_w, 2),
                "weighted_average": round(eff_score, 3),
                **convert_grade(eff_score, max_score, min_pass),
            }
        if core_w > 0:
            core_avg = core_pts / core_w
            out["core_major_only"] = {
                "core_credits": round(core_w, 2),
                "weighted_average": round(core_avg, 3),
                **convert_grade(core_avg, max_score, min_pass),
                "note": "Excludes ideological/PE/military general-ed courses; useful when departments assess major-specific GPA.",
            }
        out["excluded_pass_fail_courses"] = excluded_pf
        out["graded_course_count"] = len(parsed_rows)
    elif eff_score is not None:
        out["overall"] = convert_grade(eff_score, max_score, min_pass)
    else:
        raise ValueError("Provide either `score` or a non-empty `courses` list.")

    # Target German Grade What-If Simulator
    if target_german_grade is not None and eff_score is not None:
        # Because German grades truncate (e.g. 2.0999 -> 2.0), hitting truncated <= G means raw < G + 0.1
        target_g = round(float(target_german_grade), 1)
        raw_limit_truncated = target_g + 0.0999
        req_overall_truncated = max_score - ((raw_limit_truncated - 1.0) / 3.0) * (max_score - min_pass)
        req_overall_exact = max_score - ((target_g - 1.0) / 3.0) * (max_score - min_pass)

        sim: dict[str, Any] = {
            "target_german_grade": target_g,
            "min_overall_score_via_truncation": round(req_overall_truncated, 2),
            "min_overall_score_exact_untruncated": round(req_overall_exact, 2),
        }
        if eff_credits > 0 and remaining_credits and remaining_credits > 0:
            total_c = eff_credits + remaining_credits
            needed_rem_trunc = (req_overall_truncated * total_c - eff_score * eff_credits) / remaining_credits
            needed_rem_exact = (req_overall_exact * total_c - eff_score * eff_credits) / remaining_credits
            sim["current_credits"] = round(eff_credits, 2)
            sim["remaining_credits"] = round(remaining_credits, 2)
            sim["required_avg_on_remaining_credits_truncated"] = round(needed_rem_trunc, 2)
            sim["required_avg_on_remaining_credits_exact"] = round(needed_rem_exact, 2)
            sim["achievable"] = needed_rem_trunc <= max_score
            if needed_rem_trunc > max_score:
                max_possible_overall = (eff_score * eff_credits + max_score * remaining_credits) / total_c
                best_german = convert_grade(max_possible_overall, max_score, min_pass)["german_grade"]
                sim["advice"] = (
                    f"Even scoring {max_score} on all {remaining_credits} remaining credits yields overall "
                    f"{max_possible_overall:.2f} (German {best_german}). Consider retaking low-scoring high-credit courses if your university overwrites transcript grades."
                )
            elif needed_rem_trunc <= eff_score:
                sim["advice"] = f"You are already on track! Maintaining >= {max(min_pass, needed_rem_trunc):.1f} keeps you at <= {target_g}."
            else:
                sim["advice"] = (
                    f"Thanks to German 1-decimal truncation (< {target_g + 0.1:.1f} → {target_g}), you need an average of "
                    f"> {needed_rem_trunc:.2f} across your remaining {remaining_credits} credits."
                )
        out["target_simulation"] = sim

    return out


# ---------------------------------------------------------------- 3. Multi-Track STEM ECTS & Module Auditor
def _infer_track_from_courses(courses: list[dict[str, Any]]) -> str:
    joined = " ".join(str(c.get("name", "")).lower() for c in courses)
    if any(k in joined for k in ("理论力学", "材料力学", "机械设计", "机械原理", "工程热力学", "汽车构造", "statics", "thermodynamics", "maschinenelemente")):
        return "me_auto"
    if any(k in joined for k in ("电磁场", "模拟电子", "电路原理", "自动控制原理", "电力系统", "电机学", "electromagnetic", "analog electronic", "power system")) and not any(
        k in joined for k in ("编译原理", "软件工程", "compiler", "software engineering")
    ):
        return "ee_it"
    return "cs"


def _classify_course_pillar(name: str, track: str, explicit_cat: str | None = None) -> str:
    if explicit_cat:
        return explicit_cat
    if _is_general_ed(name):
        return "General_Ed_Non_STEM"
    low = name.lower()
    for pillar, keywords in TRACK_PILLAR_RULES[track]:
        if any(k in low for k in keywords):
            return pillar
    return "Other_Elective_or_Domain"


def _evaluate_track_warnings(
    track: str,
    buckets: dict[str, dict[str, Any]],
    mapped_courses: list[dict[str, Any]],
    false_classifications: list[str],
) -> list[str]:
    warnings: list[str] = []
    all_names_low = " ".join(c["name"].lower() for c in mapped_courses)

    if track == "cs":
        if false_classifications:
            warnings.append(
                f"⚠️ 致命归类雷区：你将 {false_classifications} 归入了 Theoretical_CS。德国高校（KIT/RWTH/TUD/TUM）严格规定数据结构、普通编程、数值计算不属于 Theoretische Informatik，强填会被直接判 0 学分！"
            )
        strict_theo_180 = buckets.get("Theoretical_CS", {}).get("ects_180_scale", 0.0)
        strict_theo_240 = buckets.get("Theoretical_CS", {}).get("ects_240_scale", 0.0)
        partial_theo = buckets.get("Theo_Partial_Candidates", {}).get("courses", [])
        if strict_theo_180 < 10.0:
            warnings.append(
                f"⚠️ 理论计算机学分预警（留德 CS 头号拒信原因）：严格意义上的 Theoretical CS（自动机/形式语言/可计算性/复杂度/数理逻辑）仅折合 {strict_theo_180} ECTS (180制) / {strict_theo_240} ECTS (240制)，低于 KIT(15 CP)、RWTH(15-18 CP)、TUD(10 ECTS) 常见门槛。"
            )
            if partial_theo:
                warnings.append(
                    f"💡 补救提示：你修过 {partial_theo}。撰写英文课程描述时，务必如实详列其中的正规文法/有限自动机（编译原理前端）、NP完全性/规约证明（算法分析）、一阶谓词逻辑（离散数学）章节与学时占比，争取按比例折算。"
                )

    elif track == "ds_ai":
        if false_classifications:
            warnings.append(
                f"⚠️ 统计与数学归类雷区：{false_classifications} 属于工程工具/编程应用课，德国 Data Science 招生委不会将其计入数理统计或高等数学学分！"
            )
        stat_180 = buckets.get("Probability_Statistics_Optimization", {}).get("ects_180_scale", 0.0)
        cs_180 = buckets.get("CS_Foundations_Systems", {}).get("ects_180_scale", 0.0)
        if stat_180 < 10.0:
            warnings.append(
                f"⚠️ 概率统计与优化学分偏低：当前仅折合 {stat_180} ECTS (180制)。国内计科往往只开一门 3 学分《概率论与数理统计》，申纯 Data Science（如 LMU/TUM DEA/FAU DS）常要求 12–18 ECTS 统计+优化，建议优先选计算机学院下的 AI/ML 项目或在选修课补修《随机过程》《最优化》《数理统计》。"
            )
        if cs_180 < 15.0:
            warnings.append(
                f"⚠️ 计算机系统与算法基础偏弱：当前仅折合 {cs_180} ECTS (180制)。若你是数学/统计本科跨申计算机系下的 AI 硕士（如 Saarland DSAI / Freiburg CS-AI），需重点核查是否满足数据结构算法、数据库与软件工程的最低 ECTS 要求。"
            )

    elif track == "ee_it":
        em_courses = [
            c["name"] for c in mapped_courses
            if any(k in c["name"].lower() for k in ("电磁场", "电磁波", "电动力学", "微波", "electromagnetic", "maxwell", "electrodynamics"))
        ]
        if not em_courses:
            warnings.append(
                "⚠️ 电磁场理论缺失预警（留德 EE/ETIT 头号拒信/补课雷区）：未检测到《电磁场与电磁波 / 工程电磁场》（Elektromagnetische Felder / Maxwell-Gleichungen）！国内自动化/部分电子信息方向常未必修电磁场，而 RWTH Aachen、KIT、TUM、TU Darmstadt 电气学院普遍将其列为核心硬指标（常要求 6–10 ECTS）；若未修读，选校务必仔细排查是否可开条件录取（Auflagen）或转向偏控制/嵌入式/Mechatronics 项目，同时在《大学物理（下）》课程描述中详列麦克斯韦方程组章节学时。"
            )
        if not any(k in all_names_low for k in ("复变", "积分变换", "信号与系统", "complex", "laplace", "fourier", "signals")):
            warnings.append(
                "⚠️ 复变函数与积分变换提示：德国 ETIT 高等数学与信号类审核极看重复变函数、傅里叶与拉普拉斯变换（Laplace-/Fourier-Transformation），请确保在数学或《信号与系统》课程描述中明确写出对应章节。"
            )

    elif track == "me_auto":
        thermo_180 = buckets.get("Thermo_Fluid_Heat_Transfer", {}).get("ects_180_scale", 0.0)
        mech_courses = buckets.get("Engineering_Mechanics_TM1_TM3", {}).get("courses", [])
        if thermo_180 < 8.0:
            warnings.append(
                f"⚠️ 热流学分严重不足预警（留德机械头号杀手）：当前《工程热力学 + 流体力学 + 传热学》（Thermodynamik / Strömungsmechanik / Wärmeübertragung）合计仅 {thermo_180} ECTS (180制)！国内『机械设计制造及其自动化』常少开或选修热流三门课，直接申 TUM Maschinenbau、RWTH、KIT、Stuttgart 极易因热流缺分被拒或背上沉重补课（Auflagen）。若只学过一门《热工基础》，务必在课程描述中清晰拆分热力学第一/第二定律与传热学章节，并优先考虑偏 Mechatronics / Robotics / 制造方向项目。"
            )
        if any("理论力学" in c or "工程力学" in c for c in mech_courses):
            warnings.append(
                "💡 德国工程力学（TM1/TM2/TM3）拆分技巧：德国高校严格按 TM1（静力学 Statik）、TM2（材料力学 Elastostatik）、TM3（运动学与动力学 Kinematik/Kinetik）三门独立核算学分！国内通常合并为《理论力学》（含静力学+运动学+动力学）和《材料力学》两门课——撰写英文课程描述与匹配表时，务必把《理论力学》明确标出 Statics 与 Dynamics 各自占用的学时比例，避免招生官漏算 TM1 或 TM3！"
            )

    return warnings


def audit_ects_and_modules(
    courses: list[dict[str, Any]],
    total_graduation_credits: float = 160.0,
    degree_years: int = 4,
    target_track: str = "auto",
) -> dict:
    """Convert Chinese credits to German ECTS (180-ECTS and 240-ECTS conventions),
    group into German disciplinary pillars (`cs` | `ds_ai` | `ee_it` | `me_auto`),
    and detect fatal Chinese curriculum blind spots before application.
    """
    if total_graduation_credits <= 0:
        raise ValueError("total_graduation_credits must be > 0")
    norm_track = target_track.strip().lower()
    if norm_track in ("auto", ""):
        norm_track = _infer_track_from_courses(courses)
    if norm_track not in TRACK_PILLAR_RULES:
        raise ValueError(f"target_track must be one of: auto, {', '.join(TRACK_PILLAR_RULES)}")

    factor_180 = 180.0 / total_graduation_credits
    factor_240 = 240.0 / total_graduation_credits
    recommended_scale = 240 if degree_years >= 4 else 180

    buckets: dict[str, dict[str, Any]] = {}
    mapped_courses: list[dict[str, Any]] = []
    false_classifications: list[str] = []

    for c in courses:
        cname = str(c.get("name", "")).strip()
        cred = float(c.get("credits", 0.0) or 0.0)
        if cred <= 0 or not cname:
            continue
        user_cat = c.get("category")
        auto_cat = _classify_course_pillar(cname, norm_track)
        if norm_track == "cs" and user_cat == "Theoretical_CS" and auto_cat in ("Practical_CS", "Mathematics", "Computer_Engineering"):
            false_classifications.append(cname)
        elif norm_track == "ds_ai" and user_cat in ("Probability_Statistics_Optimization", "Math_Analysis_Linear_Algebra") and auto_cat == "CS_Foundations_Systems":
            false_classifications.append(cname)
        pillar = user_cat or auto_cat

        ects_180 = round(cred * factor_180, 2)
        ects_240 = round(cred * factor_240, 2)
        row = {
            "name": cname,
            "cn_credits": cred,
            "ects_180_scale": ects_180,
            "ects_240_scale": ects_240,
            "pillar": pillar,
            "score": c.get("score"),
        }
        mapped_courses.append(row)
        b = buckets.setdefault(pillar, {"cn_credits": 0.0, "ects_180_scale": 0.0, "ects_240_scale": 0.0, "courses": []})
        b["cn_credits"] = round(b["cn_credits"] + cred, 2)
        b["ects_180_scale"] = round(b["ects_180_scale"] + ects_180, 2)
        b["ects_240_scale"] = round(b["ects_240_scale"] + ects_240, 2)
        b["courses"].append(cname)

    warnings = _evaluate_track_warnings(norm_track, buckets, mapped_courses, false_classifications)

    md_lines = [
        "| Course Name | CN Credits | ECTS (180-scale) | ECTS (240-scale) | German Disciplinary Pillar |",
        "|---|---:|---:|---:|---|",
    ]
    for r in mapped_courses:
        md_lines.append(
            f"| {r['name']} | {r['cn_credits']} | {r['ects_180_scale']} | {r['ects_240_scale']} | {r['pillar']} |"
        )

    return {
        "target_track": norm_track,
        "track_label": TRACK_LABELS[norm_track],
        "total_graduation_credits": total_graduation_credits,
        "conversion_formula": {
            "180_ects_scale": f"1 CN credit = {factor_180:.3f} ECTS (used when German uni normalizes entire Bachelor's to 180 ECTS)",
            "240_ects_scale": f"1 CN credit = {factor_240:.3f} ECTS (used when 4-year Chinese Bachelor's is recognized at 60 ECTS/year = 240 ECTS; default for {degree_years}-yr degree: {recommended_scale})",
        },
        "pillar_summary": buckets,
        "warnings_and_remedies": warnings,
        "markdown_table": "\n".join(md_lines),
    }


# ---------------------------------------------------------------- 4. Module Handbook Template Generator
def generate_module_handbook_template(
    university_cn_en: str = "[Your University Name]",
    major_en: str = "B.Eng. in Computer Science and Technology",
    total_grad_credits: float = 160.0,
    contact_hours_per_credit: int = 16,
    courses: list[dict[str, Any]] | None = None,
) -> dict:
    """Generate a German-admission-compliant English Module Handbook (Course Description) Markdown draft
    for students whose Chinese university does not issue an official English Module Handbook.
    """
    ects_per_credit_180 = round(180.0 / total_grad_credits, 2)
    ects_per_credit_240 = round(240.0 / total_grad_credits, 2)
    sample_courses = courses or [
        {
            "code": "CS201",
            "name_en": "Discrete Mathematics",
            "name_cn": "离散数学",
            "semester": "2",
            "credits": 4.0,
            "assessment": "Closed-book Final Written Exam (70%) + Assignments (30%)",
            "topics": "Propositional & first-order predicate logic; formal proofs; set theory, relations & functions; algebraic structures; graph theory & trees; combinatorics.",
        },
        {
            "code": "CS305",
            "name_en": "Principles of Compiler Construction",
            "name_cn": "编译原理",
            "semester": "5",
            "credits": 3.5,
            "assessment": "Written Exam (60%) + Compiler Lab Project (40%)",
            "topics": "Chomsky hierarchy & formal grammars; regular expressions, DFA/NFA & lexical analysis; context-free grammars, LL/LR pushdown automata & syntax parsing; syntax-directed translation; intermediate code generation & optimization.",
        },
    ]

    blocks = [
        f"# Official Module Description (Course Syllabus Compilation)\n",
        f"**Institution:** {university_cn_en}  ",
        f"**Degree Program:** {major_en} (4-Year Full-Time Undergraduate Program, 8 Semesters)  ",
        f"**Graduation Credit Requirement:** {total_grad_credits} Chinese Credits  ",
        f"**Credit & Workload System Note (for German Admissions Committees):**  ",
        f"- 1 Chinese Credit = {contact_hours_per_credit} lecture/lab contact hours (*Präsenzzeit*, 45–50 min/period) + approx. {contact_hours_per_credit * 2} hours of independent study, homework & exam preparation (*Selbststudium*) = ~{contact_hours_per_credit * 3} total workload hours.  ",
        f"- Normalized to European Credit Transfer System: **1 Chinese Credit ≈ {ects_per_credit_180} ECTS** (on a 180-ECTS Bachelor scale) or **{ects_per_credit_240} ECTS** (on a 4-year 240-ECTS scale).  ",
        f"- Official Curriculum URL (if publicly accessible): `[Insert University Academic Affairs Office URL or state 'Internal campus intranet; stamped & verified by Faculty Dean's Office below']`\n",
        "---\n",
    ]

    for idx, c in enumerate(sample_courses, 1):
        cred = float(c.get("credits", 3.0) or 3.0)
        contact_h = int(round(cred * contact_hours_per_credit))
        self_h = contact_h * 2
        e180 = round(cred * ects_per_credit_180, 2)
        e240 = round(cred * ects_per_credit_240, 2)
        code = c.get("code") or f"MOD-{idx:02d}"
        name_en = c.get("name_en") or c.get("name") or "Course Title"
        name_cn = c.get("name_cn") or ""
        title_str = f"{code}: {name_en}" + (f" ({name_cn})" if name_cn else "")
        topics = c.get("topics") or "[Fill 6–10 concrete chapter/weekly syllabus topics from your textbook/syllabus — DO NOT fabricate unstudied topics]"
        outcomes = c.get("outcomes") or (
            "Upon successful completion of this module, students are able to understand the core theoretical foundations, "
            "apply formal methods/algorithms to solve engineering problems, and implement/analyze practical solutions in this subject area."
        )
        blocks.append(
            f"## {idx}. {title_str}\n\n"
            f"| Attribute | Specification |\n"
            f"|---|---|\n"
            f"| **Recommended Semester** | Semester {c.get('semester', '[1-8]')} (Compulsory / Core Module) |\n"
            f"| **Credits & Equivalent ECTS** | {cred} Chinese Credits (≈ {e180} ECTS @180 / {e240} ECTS @240) |\n"
            f"| **Total Workload (*Arbeitsaufwand*)** | {contact_h + self_h} hours ({contact_h} h Contact Hours *Präsenzzeit* + {self_h} h Self-Study *Selbststudium*) |\n"
            f"| **Teaching & Examination Form** | Lectures + Exercises/Labs; {c.get('assessment', 'Written Examination (120 min) + Coursework')} |\n"
            f"| **Prerequisites** | {c.get('prerequisites', 'Foundational undergraduate mathematics & programming')} |\n\n"
            f"**Learning Outcomes (*Qualifikationsziele*):**  \n{outcomes}\n\n"
            f"**Course Contents (*Inhalte*):**  \n{topics}\n\n"
            f"**Recommended Literature:**  \n{c.get('literature', '[Author, Textbook Title, Publisher]')}\n\n---\n"
        )

    blocks.append(
        "## Official Verification & Stamp Block (学校学院/教务处签章栏)\n\n"
        "We hereby certify that the above English module descriptions accurately reflect the official undergraduate curriculum completed by the applicant.\n\n"
        "- **Faculty / Academic Affairs Office:** ___________________________  \n"
        "- **Authorized Signature & Title:** ___________________________  \n"
        "- **Official Seal / Stamp (盖章处) & Date:** ___________________________  \n"
        "- **Contact Email / Phone for Verification:** ___________________________\n"
    )

    return {
        "markdown_template": "\n".join(blocks),
        "critical_tips": [
            "德国高校（如 TU Dresden）明确要求 Module Handbook 要么附带学校官网公开可查的课纲 URL，要么导出 PDF 后去本科所在【学院教务办或学校教务处】加盖公章+签字（骑缝章更稳）。",
            "务必在【寒假或暑假放假前】完成定稿并找学院盖好章扫描成机器可读（非纯拍照模糊件）PDF！",
            "严禁无中生有编造没学过的知识点（例如没学过图灵机硬写图灵机）：APS 审核面谈及 KIT/TUM 招生面试经常对照你交的课程描述现场抽问公式和定义。",
        ],
    }


# ---------------------------------------------------------------- 5. German Gap-Free CV Validator
def _parse_ym(s: str) -> tuple[int, int]:
    m = re.match(r"^\s*(\d{4})[-/.](\d{1,2})\s*$", s)
    if not m:
        raise ValueError(f"Date '{s}' must be in 'YYYY-MM' format (e.g. '2022-09').")
    y, mo = int(m.group(1)), int(m.group(2))
    if not (1 <= mo <= 12):
        raise ValueError(f"Invalid month in '{s}'.")
    return y, mo


def _ym_to_index(ym: tuple[int, int]) -> int:
    return ym[0] * 12 + (ym[1] - 1)


def _index_to_ym(idx: int) -> str:
    y, m0 = divmod(idx, 12)
    return f"{y:04d}-{m0 + 1:02d}"


def validate_cv_timeline(
    entries: list[dict[str, str]],
    reference_ym: str | None = None,
    max_allowed_gap_months: int = 2,
) -> dict:
    """Validate that a German Tabular CV (Tabellarischer Lebenslauf) is strictly gap-free (`lückenlos`)
    from high-school graduation to `reference_ym` (defaults to current YYYY-MM).
    Each entry: `{"start": "YYYY-MM", "end": "YYYY-MM" | "present", "title": "..."}`.
    """
    if not entries:
        raise ValueError("entries must contain at least one chronological period.")
    today = date.today()
    ref_tuple = _parse_ym(reference_ym) if reference_ym else (today.year, today.month)
    ref_idx = _ym_to_index(ref_tuple)

    intervals: list[tuple[int, int, str]] = []
    for e in entries:
        st = _ym_to_index(_parse_ym(e["start"]))
        end_raw = str(e.get("end", "present")).strip().lower()
        en = ref_idx if end_raw in ("present", "now", "至今", "current", "") else _ym_to_index(_parse_ym(end_raw))
        if en < st:
            raise ValueError(f"Entry '{e.get('title')}' has end ({e.get('end')}) earlier than start ({e.get('start')}).")
        intervals.append((st, en, e.get("title", "")))

    intervals.sort(key=lambda x: (x[0], x[1]))
    min_idx = intervals[0][0]
    covered = set()
    for st, en, _ in intervals:
        for m in range(st, en + 1):
            covered.add(m)

    gaps = []
    cur_gap_start = None
    for m in range(min_idx, ref_idx + 1):
        if m not in covered:
            if cur_gap_start is None:
                cur_gap_start = m
        else:
            if cur_gap_start is not None:
                gap_len = m - cur_gap_start
                if gap_len > max_allowed_gap_months:
                    gaps.append({
                        "gap_start": _index_to_ym(cur_gap_start),
                        "gap_end": _index_to_ym(m - 1),
                        "months": gap_len,
                        "remedy": "Add an explicit CV entry explaining this period (e.g. 'Preparation for APS & Language Examinations / Independent Technical Project / Internship').",
                    })
                cur_gap_start = None
    if cur_gap_start is not None:
        gap_len = ref_idx - cur_gap_start + 1
        if gap_len > max_allowed_gap_months:
            gaps.append({
                "gap_start": _index_to_ym(cur_gap_start),
                "gap_end": _index_to_ym(ref_idx),
                "months": gap_len,
                "remedy": "Add a 'YYYY-MM – Present' entry up to the application month so uni-assist/admissions see what you are currently doing.",
            })

    return {
        "span_checked": f"{_index_to_ym(min_idx)} to {_index_to_ym(ref_idx)}",
        "is_gap_free_lueckenlos": len(gaps) == 0,
        "gaps_detected": gaps,
        "german_cv_rules": [
            "必须包含从【高中毕业（Gaokao / Hochschulzugangsberechtigung）】起至今的完整时间线。",
            "德式学术简历采用严格表格体（Tabellarischer Lebenslauf），按时间倒序或正序统一精确到【年-月】，控制在 1–2 页 A4。",
            "末尾建议加上地点、日期与手写/电子签名（如 `Beijing, 15.05.2027`）。",
        ],
    }


# ---------------------------------------------------------------- 6. Study & Application Budget Calculator
def calc_study_budget(
    city: str = "Dresden",
    tuition_per_semester_eur: int = 0,
    semesters: int = 4,
    num_uni_assist_schools: int = 2,
    include_gre: bool = False,
    eur_to_cny: float = 7.8,
) -> dict:
    """Calculate both:
    (1) Mandatory 12-month Visa Blocked Account (Sperrkonto),
    (2) Upfront pre-departure application costs (APS, IELTS, GRE, uni-assist tiered fees, visa, flight),
    (3) Realistic full-program (default 4 semesters / 24 months) total cost in EUR & CNY by German city tier.
    """
    ba = load_facts()["blocked_account"]
    sperrkonto_12m = ba["monthly_eur"] * 12

    city_key = city.strip().lower()
    tier_label, monthly_living = ("medium (German average student city)", 1020)
    for k, val in CITY_LIVING_EUR_MONTH.items():
        if k in city_key:
            tier_label, monthly_living = val
            break

    uni_assist_eur = (75 + max(0, num_uni_assist_schools - 1) * 30) if num_uni_assist_schools > 0 else 0
    upfront_cny = {
        "aps_china_fee_cny": 2500,
        "notarization_and_translation_cny": 1200,
        "ielts_or_toefl_exam_cny": 2170,
        "gre_exam_cny": 1665 if include_gre else 0,
        "uni_assist_fees_cny": round(uni_assist_eur * eur_to_cny),
        "sperrkonto_setup_and_visa_fee_cny": round((100 + 75) * eur_to_cny),
        "one_way_flight_cny": 5500,
    }
    upfront_total_cny = sum(upfront_cny.values())

    months_total = semesters * 6
    tuition_total_eur = tuition_per_semester_eur * semesters
    semester_contrib_total_eur = 300 * semesters  # ~300 EUR/sem incl. Deutschlandsemesterticket
    living_total_eur = monthly_living * months_total  # includes rent, food, statutory health insurance (~135 EUR/mo)
    study_total_eur = tuition_total_eur + semester_contrib_total_eur + living_total_eur
    grand_total_cny = round(upfront_total_cny + study_total_eur * eur_to_cny)

    return {
        "city": city,
        "city_cost_tier": tier_label,
        "sperrkonto_first_year": {
            "monthly_eur": ba["monthly_eur"],
            "total_12m_eur": sperrkonto_12m,
            "approx_cny": round(sperrkonto_12m * eur_to_cny),
            "as_of": ba["as_of"],
            "source": ba["source"],
        },
        "upfront_application_costs_cny": {**upfront_cny, "total_upfront_cny": upfront_total_cny},
        "full_program_estimate": {
            "semesters": semesters,
            "months": months_total,
            "tuition_total_eur": tuition_total_eur,
            "semester_contributions_eur": semester_contrib_total_eur,
            "estimated_living_and_insurance_eur": living_total_eur,
            "monthly_living_assumed_eur": monthly_living,
            "total_in_germany_eur": study_total_eur,
            "grand_total_incl_upfront_approx_cny": grand_total_cny,
            "exchange_rate_assumed": eur_to_cny,
        },
        "note": "Monthly living estimate already includes German statutory student health insurance (~135 EUR/mo). Part-time HiWi/Werkstudent jobs (up to 20h/week, ~538–1,100 EUR/mo) often offset living expenses in year 2.",
    }


def calc_blocked_account(months: int = 12) -> dict:
    """Backwards-compatible wrapper for quick Sperrkonto checks."""
    ba = load_facts()["blocked_account"]
    return {
        "months": months,
        "monthly_eur": ba["monthly_eur"],
        "total_eur": ba["monthly_eur"] * months,
        "as_of": ba["as_of"],
        "source": ba["source"],
        "note": ba["note"].strip(),
    }


# ---------------------------------------------------------------- 7. Persistent User Workspace (Profile + Shortlist CRM)
def manage_workspace(
    action: str = "get_summary",
    profile_updates: dict[str, Any] | None = None,
    shortlist_item: dict[str, Any] | None = None,
    program_id: str | None = None,
    user_db_path: Path = USER_DB_PATH,
) -> dict:
    """Read or update the student's persistent profile and target program shortlist.
    Actions: 'get_summary' | 'update_profile' | 'upsert_shortlist' | 'remove_shortlist'.
    """
    conn = ensure_workspace_db(user_db_path)
    ts = now_iso()

    if action == "update_profile" and profile_updates:
        for k, v in profile_updates.items():
            conn.execute(
                "INSERT OR REPLACE INTO profile (key, value_json, updated_at) VALUES (?,?,?)",
                (str(k), json.dumps(v, ensure_ascii=False), ts),
            )
        conn.commit()

    elif action == "upsert_shortlist" and shortlist_item:
        pid = shortlist_item.get("program_id") or program_id
        if not pid:
            conn.close()
            raise ValueError("shortlist_item must include 'program_id'")
        cat_prog = get_program(pid) if DB_PATH.exists() else None
        uni = shortlist_item.get("university") or (cat_prog["university"] if cat_prog else "")
        pname = shortlist_item.get("program_name") or (cat_prog["name"] if cat_prog else pid)
        url = shortlist_item.get("official_url") or (cat_prog["url"] if cat_prog else "")
        conn.execute(
            """
            INSERT OR REPLACE INTO shortlist (
                program_id, university, program_name, tier, intake, verified_deadline,
                portal_type, gre_rule, lang_rule, ects_notes, postal_required,
                official_url, verified_at, status, notes, updated_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                pid,
                uni,
                pname,
                shortlist_item.get("tier", "match"),
                shortlist_item.get("intake", ""),
                shortlist_item.get("verified_deadline", ""),
                shortlist_item.get("portal_type", ""),
                shortlist_item.get("gre_rule", ""),
                shortlist_item.get("lang_rule", ""),
                shortlist_item.get("ects_notes", ""),
                1 if shortlist_item.get("postal_required") else 0,
                url,
                shortlist_item.get("verified_at", date.today().isoformat()),
                shortlist_item.get("status", "interested"),
                shortlist_item.get("notes", ""),
                ts,
            ),
        )
        conn.commit()

    elif action == "remove_shortlist" and program_id:
        conn.execute("DELETE FROM shortlist WHERE program_id = ?", (program_id,))
        conn.commit()

    prof_rows = conn.execute("SELECT key, value_json FROM profile ORDER BY key").fetchall()
    profile_dict = {r["key"]: json.loads(r["value_json"]) for r in prof_rows}
    sl_rows = [dict(r) for r in conn.execute("SELECT * FROM shortlist ORDER BY tier, verified_deadline, university").fetchall()]
    for r in sl_rows:
        r["postal_required"] = bool(r["postal_required"])
    todo_counts = dict(conn.execute("SELECT status, COUNT(*) FROM todos GROUP BY status").fetchall())
    conn.close()

    return {
        "profile": profile_dict,
        "shortlist_count": len(sl_rows),
        "shortlist": sl_rows,
        "todo_counts": todo_counts,
    }


# ---------------------------------------------------------------- 8. Personalized Checklist / TodoList Engine
def _intake_start(intake: str) -> date:
    norm = intake.upper().replace(" ", "")
    if len(norm) < 6 or not norm.startswith(("WS", "SS")) or not norm[-4:].isdigit():
        raise ValueError("intake must look like 'WS2027' or 'SS2027'")
    year = int(norm[-4:])
    return date(year, 10, 1) if norm.startswith("WS") else date(year, 4, 1)


def _parse_deadline_str(s: str, intake_start: date) -> date | None:
    if not s:
        return None
    s = s.strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        return date.fromisoformat(s)
    try:
        m, d = map(int, s.split("-"))
        dl = date(intake_start.year, m, d)
        return dl if dl < intake_start else date(intake_start.year - 1, m, d)
    except (ValueError, AttributeError):
        return None


def _priority_bucket(due: date, today: date) -> str:
    days = (due - today).days
    if days <= 18:
        return "P0_urgent_next_2_weeks"
    if days <= 45:
        return "P1_this_month"
    if days <= 150:
        return "P2_pre_application"
    return "P3_later_and_visa"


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
    today: date | None = None,
    user_db_path: Path = USER_DB_PATH,
) -> dict:
    """Generate, view, or update the user's personalized German application Checklist / TodoList.
    Actions:
      - 'auto_generate': Build a tailored P0/P1/P2/P3 action checklist from profile + shortlist + parameters.
      - 'list': Return current open & completed todos + rendered Markdown checklist.
      - 'update_status': Set `todo_id` status to 'todo' | 'in_progress' | 'done' | 'skipped'.
      - 'add': Insert a `custom_item` (`title`, `priority`, `category`, `due_date`, `program_ref`, `notes`).
      - 'clear': Wipe existing todos.
    """
    today = today or date.today()
    conn = ensure_workspace_db(user_db_path)
    ts = now_iso()

    if action == "clear":
        conn.execute("DELETE FROM todos")
        conn.commit()

    elif action == "update_status" and todo_id is not None and new_status:
        conn.execute("UPDATE todos SET status = ?, updated_at = ? WHERE id = ?", (new_status, ts, int(todo_id)))
        conn.commit()

    elif action == "add" and custom_item:
        conn.execute(
            """
            INSERT INTO todos (priority, category, title, due_date, program_ref, status, notes, updated_at)
            VALUES (?,?,?,?,?,?,?,?)
            """,
            (
                custom_item.get("priority", "P1_this_month"),
                custom_item.get("category", "Custom"),
                custom_item["title"],
                custom_item.get("due_date", ""),
                custom_item.get("program_ref", ""),
                custom_item.get("status", "todo"),
                custom_item.get("notes", ""),
                ts,
            ),
        )
        conn.commit()

    elif action == "auto_generate":
        prof = {
            r["key"]: json.loads(r["value_json"])
            for r in conn.execute("SELECT key, value_json FROM profile").fetchall()
        }
        sl = [dict(r) for r in conn.execute("SELECT * FROM shortlist").fetchall()]
        eff_intake = intake or prof.get("target_intake") or "WS2027"
        start = _intake_start(eff_intake)
        w = load_facts()["durations_weeks"]

        eff_aps = has_aps if has_aps is not None else bool(prof.get("has_aps", False))
        eff_lang = has_language_score if has_language_score is not None else bool(prof.get("has_language_score", False))
        eff_gre = (
            needs_gre
            if needs_gre is not None
            else any("mandatory" in (r.get("gre_rule") or "").lower() or "gre" in (r.get("gre_rule") or "").lower() for r in sl)
        )

        # Collect deadlines from shortlist (or fallback catalog)
        dl_items: list[tuple[date, str, dict]] = []
        for r in sl:
            dl = _parse_deadline_str(r.get("verified_deadline", ""), start)
            if not dl:
                cat = get_program(r["program_id"])
                if cat:
                    dl = _parse_deadline_str((cat.get("deadlines") or {}).get(eff_intake[:2].upper(), ""), start)
            if dl:
                dl_items.append((dl, f"{r['university']} ({r['program_name']})", r))
        dl_items.sort(key=lambda x: x[0])
        earliest_dl = dl_items[0][0] if dl_items else (start - timedelta(weeks=20))
        vpd_submit_date = earliest_dl - timedelta(weeks=w["uni_assist_vpd"])

        generated: list[tuple[str, str, str, date, str, str]] = []

        def plan(cat: str, title: str, due: date, prog_ref: str = "", notes: str = ""):
            eff_due = max(today + timedelta(days=3), due)
            prio = _priority_bucket(due, today)
            overdue_tag = f"（计划理想节点 {due.isoformat()} 已过，请立即启动！）" if due < today else ""
            generated.append((prio, cat, title, eff_due, prog_ref, (notes + overdue_tag).strip()))

        if not eff_aps:
            aps_due = vpd_submit_date - timedelta(weeks=w["aps"])
            plan("APS", "开具中英文在读证明/毕业证学位证公证 + 成绩单公证，在线注册 APS 并寄出纸质审核材料", aps_due, "", "APS 从寄件到面谈出证通常需 8–12 周")
            plan("APS", "整理大三大四高学分核心专业课英文知识卡片，进行 APS 全真模拟面谈演练", aps_due + timedelta(weeks=4), "", "可用 DeStudy Skill 的 APS 模拟考官模式练习")

        if not has_module_handbook:
            # Remind before winter/summer break!
            stamp_due = min(vpd_submit_date - timedelta(weeks=3), today + timedelta(days=30))
            plan(
                "Documents",
                "使用英文课程描述模板起草 Module Handbook，并在学校寒暑假放假前找学院/教务处签字盖章扫描 PDF",
                stamp_due,
                "",
                "德国理工科核查学分极严，假期教务处很难盖章，务必提前办妥",
            )

        if not eff_lang:
            plan("Language_GRE", "报考并考出合格英语/德语成绩（注意核对目标校单项小分线，如 TUD 要求雅思 7.0 小分≥6.0）", vpd_submit_date - timedelta(weeks=4))

        if eff_gre:
            plan("Language_GRE", "报考 GRE General Test 并完成 ETS 官方送分（如 KIT 等非里斯本公约强制要求项）", earliest_dl - timedelta(weeks=6))

        plan("Documents", "完成德式无断档表格简历（Tabellarischer Lebenslauf，从高中毕业起精确到月）并通过断档校验", vpd_submit_date - timedelta(weeks=2))

        if not sl:
            plan("Shortlist", "用 search_programs 确定 6–8 所冲刺/主申/保底目标项目，并逐一联网核验当年最新章程存入选校台", today + timedelta(days=7))
        else:
            needs_vpd = [f"{r['university']}" for r in sl if "vpd" in (r.get("portal_type") or "").lower() or "uni-assist" in (r.get("portal_type") or "").lower()]
            if needs_vpd or not any(r.get("portal_type") for r in sl):
                plan("VPD_Portal", f"在 uni-assist 提交 VPD / 网申审核并缴费（涉及：{', '.join(needs_vpd) or '需走 uni-assist 的目标院校'}）", vpd_submit_date, "", "预留 4–6 周审理期")
            for dl, label, r in dl_items:
                plan("Documents", f"针对 {label} 课程大纲定制 1–1.5 页德式学术动机信（Motivationsschreiben）", dl - timedelta(weeks=3), r["program_id"])
                postal_note = "⚠️ 注意该校需国际快递寄送纸质公证件，务必提前寄出确保截止前签收！" if r.get("postal_required") else "截止前完成网申系统上传与提交"
                plan("VPD_Portal", f"完成网申最终递交：{label}", dl - timedelta(days=5), r["program_id"], postal_note)

        plan("Visa_Finance", "收到录取通知后开设自保金账户（Sperrkonto）汇款、购买公立医保并递交德国留学签证", earliest_dl + timedelta(weeks=8))

        # Replace existing open auto-generated todos while keeping already 'done' items intact
        conn.execute("DELETE FROM todos WHERE status != 'done'")
        for prio, cat, title, due, prog_ref, notes in sorted(generated, key=lambda x: (x[0], x[3])):
            conn.execute(
                """
                INSERT INTO todos (priority, category, title, due_date, program_ref, status, notes, updated_at)
                VALUES (?,?,?,?,?,?,?,?)
                """,
                (prio, cat, title, due.isoformat(), prog_ref, "todo", notes, ts),
            )
        conn.commit()

    rows = [dict(r) for r in conn.execute("SELECT * FROM todos ORDER BY priority, due_date, id").fetchall()]
    conn.close()

    md_lines = []
    cur_prio = None
    prio_titles = {
        "P0_urgent_next_2_weeks": "### 🔥 P0：未来 2 周内立即行动",
        "P1_this_month": "### 📅 P1：近期 / 本月核心推进",
        "P2_pre_application": "### 🗂️ P2：网申截止前备齐与递交",
        "P3_later_and_visa": "### ✈️ P3：录取后自保金与签证赴德",
    }
    for r in rows:
        if r["priority"] != cur_prio:
            cur_prio = r["priority"]
            md_lines.append(prio_titles.get(cur_prio, f"### {cur_prio}"))
        box = "[x]" if r["status"] == "done" else ("[-]" if r["status"] == "skipped" else "[ ]")
        due_str = f" (截止参考: `{r['due_date']}`)" if r["due_date"] else ""
        note_str = f" — _{r['notes']}_" if r["notes"] else ""
        md_lines.append(f"- {box} **#{r['id']} [{r['category']}]** {r['title']}{due_str}{note_str}")

    return {
        "total": len(rows),
        "open_count": sum(1 for r in rows if r["status"] in ("todo", "in_progress")),
        "done_count": sum(1 for r in rows if r["status"] == "done"),
        "todos": rows,
        "markdown_checklist": "\n".join(md_lines) if md_lines else "（暂无待办事项，收集完用户信息后可调用 `action='auto_generate'` 自动生成）",
    }


# ---------------------------------------------------------------- 9. Backwards Milestone Timeline
def build_timeline(
    intake: str,
    program_ids: list[str] | None = None,
    has_aps: bool = False,
    has_language_score: bool = False,
    today: date | None = None,
    db_path: Path = DB_PATH,
    user_db_path: Path = USER_DB_PATH,
) -> dict:
    today = today or date.today()
    start = _intake_start(intake)
    w = load_facts()["durations_weeks"]

    # Check user's live-verified shortlist deadlines first, then catalog fallback
    sl_map: dict[str, dict] = {}
    if user_db_path.exists():
        uconn = ensure_workspace_db(user_db_path)
        sl_map = {r["program_id"]: dict(r) for r in uconn.execute("SELECT * FROM shortlist").fetchall()}
        uconn.close()

    deadlines = []
    target_ids = program_ids if program_ids is not None else list(sl_map.keys())
    for pid in target_ids:
        if pid in sl_map and sl_map[pid].get("verified_deadline"):
            dl = _parse_deadline_str(sl_map[pid]["verified_deadline"], start)
            if dl:
                deadlines.append({
                    "program": f"{sl_map[pid]['university']} – {sl_map[pid]['program_name']}",
                    "deadline": dl,
                    "note": sl_map[pid].get("notes", "Verified in shortlist"),
                })
                continue
        p = get_program(pid, db_path=db_path)
        if not p:
            continue
        dl_str = (p.get("deadlines") or {}).get(intake[:2].upper())
        dl = _parse_deadline_str(dl_str, start) if dl_str else None
        if dl:
            deadlines.append({"program": f"{p['university']} – {p['name']}", "deadline": dl, "note": p.get("deadline_note", "")})

    deadlines.sort(key=lambda d: d["deadline"])
    first_deadline = deadlines[0]["deadline"] if deadlines else start - timedelta(weeks=22)

    milestones: list[dict] = []

    def add(when: date, task: str, why: str = ""):
        milestones.append({"date": when, "task": task, "why": why})

    apply_ready = first_deadline - timedelta(weeks=w["uni_assist_vpd"] + 2)
    if not has_aps:
        add(apply_ready - timedelta(weeks=w["aps"]), "提交 APS 留德人员审核部材料", "中国大陆本科毕业生申请绝大多数德国高校须持有 APS 证书")
    if not has_language_score:
        add(apply_ready - timedelta(weeks=w["language_test"]), "报考并取得合格语言成绩（IELTS / TOEFL / TestDaF / DSH）", "多数德国高校不接受截止后补交语言")
    add(apply_ready, "备齐公证件、盖章版英文课程描述（Module Handbook）、欧标无断档 CV 与德式动机信", "需在寒暑假前办妥学校盖章，并预留 VPD 审理期")
    add(first_deadline - timedelta(weeks=w["uni_assist_vpd"]), "递交 uni-assist VPD / 网申初审材料", "uni-assist 审理通常需 4–6 周")
    for d in deadlines:
        add(d["deadline"], f"网申截止：{d['program']}", d["note"])
    admit = first_deadline + timedelta(weeks=8)
    add(admit, "预计收到录取通知（Zulassungsbescheid），开通自保金账户（Sperrkonto）并汇款")
    add(admit + timedelta(weeks=1), "办理德国公立入境医保并预约递签", f"签证审理约 {w['visa_processing']} 周")
    add(start - timedelta(weeks=w["housing_search"]), "申请学生宿舍（Studierendenwerk）并同步找 WG")
    add(start - timedelta(weeks=2), "抵达德国，完成落户登记（Anmeldung）与入学注册（Immatrikulation）")
    add(start, f"{intake.upper()} 学期正式开学")

    milestones.sort(key=lambda x: x["date"])
    for x in milestones:
        x["status"] = "已过期 ⚠️" if x["date"] < today else ""
        x["date"] = x["date"].isoformat()

    return {
        "intake": intake.upper(),
        "semester_start": start.isoformat(),
        "milestones": milestones,
        "disclaimer": "各校具体网申开放与截止日期请务必通过官网实时核验后存入 shortlist。",
    }
