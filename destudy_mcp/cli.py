"""Zero-dependency CLI wrapper around `destudy_mcp.core` v0.3."""
from __future__ import annotations

import argparse
import json
import sys

from destudy_mcp import core


def main(argv: list[str] | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(prog="destudy-cli", description="DeStudy DIY Application Workbench CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("stats", help="Catalog summary statistics")
    sub.add_parser("workspace", help="Show user profile, shortlist, and todo summary")

    p_sp = sub.add_parser("search-programs", help="Filter 1,600+ German Master's programs")
    p_sp.add_argument("--keyword", default=None)
    p_sp.add_argument("--university", default=None)
    p_sp.add_argument("--city", default=None)
    p_sp.add_argument("--language", default=None)
    p_sp.add_argument("--intake", default=None, choices=["WS", "SS"])
    p_sp.add_argument("--max-tuition", type=int, default=None)
    p_sp.add_argument("--max-ielts", type=float, default=None)
    p_sp.add_argument("--gre-policy", default=None)
    p_sp.add_argument("--limit", type=int, default=12)

    p_gpa = sub.add_parser("gpa", help="Bavarian GPA conversion & Target GPA simulation")
    p_gpa.add_argument("--score", type=float, default=None)
    p_gpa.add_argument("--courses-json", default=None, help="JSON array of course objects")
    p_gpa.add_argument("--max-score", type=float, default=100.0)
    p_gpa.add_argument("--min-pass", type=float, default=60.0)
    p_gpa.add_argument("--target-grade", type=float, default=None)
    p_gpa.add_argument("--current-credits", type=float, default=None)
    p_gpa.add_argument("--remaining-credits", type=float, default=None)

    p_ects = sub.add_parser("audit-ects", help="ECTS conversion & German STEM pillar matching")
    p_ects.add_argument("--courses-json", required=True, help="JSON array of course objects")
    p_ects.add_argument("--total-credits", type=float, default=160.0)
    p_ects.add_argument("--years", type=int, default=4)
    p_ects.add_argument("--track", default="auto", choices=["auto", "cs", "ds_ai", "ee_it", "me_auto"])

    p_mh = sub.add_parser("module-template", help="Generate English Module Handbook Markdown draft")
    p_mh.add_argument("--university", default="[Your University Name]")
    p_mh.add_argument("--major", default="B.Eng. in Computer Science and Technology")
    p_mh.add_argument("--total-credits", type=float, default=160.0)
    p_mh.add_argument("--courses-json", default=None)

    p_cv = sub.add_parser("validate-cv", help="Check German CV chronology for gaps (lückenlos)")
    p_cv.add_argument("--entries-json", required=True)

    p_bg = sub.add_parser("budget", help="Calculate Sperrkonto + upfront + 2-year study budget")
    p_bg.add_argument("--city", default="Dresden")
    p_bg.add_argument("--tuition", type=int, default=0)
    p_bg.add_argument("--semesters", type=int, default=4)
    p_bg.add_argument("--uni-assist-count", type=int, default=2)
    p_bg.add_argument("--gre", action="store_true")

    p_td = sub.add_parser("todos", help="Generate or list personalized Checklist / TodoList")
    p_td.add_argument("--action", default="list", choices=["list", "auto_generate", "update_status", "clear"])
    p_td.add_argument("--intake", default=None)
    p_td.add_argument("--has-aps", action="store_true")
    p_td.add_argument("--has-lang", action="store_true")
    p_td.add_argument("--needs-gre", action="store_true")
    p_td.add_argument("--has-handbook", action="store_true")
    p_td.add_argument("--todo-id", type=int, default=None)
    p_td.add_argument("--status", default=None)

    p_tl = sub.add_parser("timeline", help="Backwards milestone schedule")
    p_tl.add_argument("--intake", required=True)
    p_tl.add_argument("--programs", nargs="*", default=None)
    p_tl.add_argument("--has-aps", action="store_true")
    p_tl.add_argument("--has-language-score", action="store_true")

    args = ap.parse_args(argv)
    if args.cmd == "stats":
        out = core.get_program_stats()
    elif args.cmd == "workspace":
        out = core.manage_workspace("get_summary")
    elif args.cmd == "search-programs":
        out = core.search_programs(
            keyword=args.keyword, university=args.university, city=args.city,
            language=args.language, intake=args.intake, max_tuition_eur=args.max_tuition,
            max_ielts=args.max_ielts, gre_policy=args.gre_policy, limit=args.limit,
        )
    elif args.cmd == "gpa":
        courses = json.loads(args.courses_json) if args.courses_json else None
        out = core.analyze_transcript_and_gpa(
            score=args.score, courses=courses, max_score=args.max_score, min_pass=args.min_pass,
            target_german_grade=args.target_grade, current_credits=args.current_credits,
            remaining_credits=args.remaining_credits,
        )
    elif args.cmd == "audit-ects":
        out = core.audit_ects_and_modules(json.loads(args.courses_json), args.total_credits, args.years, args.track)
    elif args.cmd == "module-template":
        courses = json.loads(args.courses_json) if args.courses_json else None
        out = core.generate_module_handbook_template(args.university, args.major, args.total_credits, courses=courses)
    elif args.cmd == "validate-cv":
        out = core.validate_cv_timeline(json.loads(args.entries_json))
    elif args.cmd == "budget":
        out = core.calc_study_budget(args.city, args.tuition, args.semesters, args.uni_assist_count, args.gre)
    elif args.cmd == "todos":
        out = core.manage_todo_plan(
            action=args.action, intake=args.intake, has_aps=args.has_aps or None,
            has_language_score=args.has_lang or None, needs_gre=args.needs_gre or None,
            has_module_handbook=args.has_handbook, todo_id=args.todo_id, new_status=args.status,
        )
    elif args.cmd == "timeline":
        out = core.build_timeline(args.intake, args.programs, args.has_aps, args.has_language_score)
    else:
        ap.error(f"Unknown command: {args.cmd}")
        return

    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
