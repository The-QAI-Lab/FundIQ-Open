"""Prep plan: turn "what you're missing" into a dated checklist that counts back from the deadline.

Lead times are conservative rules of thumb (how long this item usually takes *including waiting on other people*),
not the funder's rules. Everything is scheduled backwards from `deadline - SUBMIT_BUFFER_DAYS`.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from .schemas import Opportunity

SUBMIT_BUFFER_DAYS = 3

# key -> (lead_days, kind, ask)   kind: "doc" (you write it) | "people" (others must act) | "admin" (offices) | "longterm"
LEAD: dict[str, tuple[int, str]] = {
    "cv": (4, "doc"), "personal_statement": (14, "doc"), "research_statement": (21, "doc"), "proposal_draft": (21, "doc"),
    "writing_sample": (10, "doc"), "portfolio": (14, "doc"),
    "recommendation_letters": (28, "people"), "letters_of_support": (21, "people"),
    "transcripts": (10, "admin"), "test_scores": (60, "admin"), "sam_registration": (42, "admin"), "irb_approval": (45, "admin"),
    "institutional_signoff": (10, "admin"), "budget": (14, "admin"), "cost_share": (21, "admin"),
    "data_management_plan": (5, "doc"), "preliminary_data": (30, "doc"),
    "publications": (60, "longterm"), "work_experience": (90, "longterm"), "research_experience": (90, "longterm"),
    "leadership": (60, "longterm"), "community_service": (60, "longterm"), "financial_need": (7, "admin"),
}
# material keys a user can tick off to update their profile
MATERIAL_KEYS = {"cv", "personal_statement", "research_statement", "recommendation_letters", "transcripts", "writing_sample",
                 "portfolio", "proposal_draft", "test_scores", "sam_registration", "preliminary_data", "budget",
                 "letters_of_support", "data_management_plan", "irb_approval", "institutional_signoff", "cost_share"}
OUTLINES: dict[str, list[str]] = {
    "personal_statement": ["Hook: the moment or problem that set your direction (2–3 sentences)", "What you've done: 2 concrete experiences with outcomes (numbers if you have them)",
                           "Why this program: what it uniquely enables, in its own language", "Plan: what you'll do with it in the next 2–3 years",
                           "Impact: who benefits beyond you", "Close: tie back to the hook"],
    "research_statement": ["Question & why it matters (1 paragraph)", "What's known / the gap", "Aims (2–3) and approach for each",
                           "Timeline with milestones", "Expected outcomes, risks and fallbacks", "Broader impacts / who uses the results"],
    "proposal_draft": ["Problem & significance", "Specific aims", "Methods per aim", "Timeline & deliverables", "Team & resources", "Evaluation & outcomes"],
    "recommendation_letters": ["Pick 3 people who know specific work of yours", "Email each 4–6 weeks ahead: program, deadline, submission method",
                               "Attach CV, draft statement, and a bullet list of what you'd like them to mention", "Send a gentle reminder 1 week before; thank them after"],
    "budget": ["List personnel, equipment, supplies, travel, other", "Check allowed/unallowed costs and indirect-cost rate", "Write a one-line justification per line", "Review with your sponsored-programs office"],
    "data_management_plan": ["Data types & volume", "Storage and backup", "Metadata/standards", "Sharing & access (and any limits)", "Retention & responsibilities"],
}


def _lead(key: str) -> tuple[int, str]:
    return LEAD.get(key, (14, "doc"))


def build_plan(opp: Opportunity, analysis: dict, today: date | None = None) -> dict:
    today = today or date.today()
    deadline = None
    if opp.deadline:
        try:
            deadline = date.fromisoformat(opp.deadline[:10])
        except ValueError:
            deadline = None
    days_left = (deadline - today).days if deadline else None
    submit_by = deadline - timedelta(days=SUBMIT_BUFFER_DAYS) if deadline else None
    todo = [r for r in analysis.get("requirements", []) if r["status"] in ("missing", "unknown") and not r.get("blocking")]
    tasks = []
    for r in todo:
        lead, kind = _lead(r["key"])
        due = submit_by - timedelta(days=1) if submit_by else None
        start = (due - timedelta(days=lead)) if due else None
        if kind == "longterm":
            status = "not_feasible" if days_left is not None and days_left < lead else "long_term"
        elif start is None:
            status = "no_deadline"
        elif start < today:
            status = "late" if (due is not None and due >= today and (due - today).days >= max(lead // 3, 2)) else "not_feasible"
        else:
            status = "tight" if (start - today).days <= 7 else "on_track"
        tasks.append({
            "key": r["key"], "label": r["label"], "kind": kind, "lead_days": lead, "advice": r.get("advice", ""),
            "start_by": start.isoformat() if start else None, "due_by": due.isoformat() if due else None,
            "status": status, "can_mark_done": r["key"] in MATERIAL_KEYS, "has_outline": r["key"] in OUTLINES,
            "outline": OUTLINES.get(r["key"], []), "unknown": r["status"] == "unknown"})
    tasks.sort(key=lambda t: (t["start_by"] or "9999", -t["lead_days"]))
    steps = [{"key": "review", "label": "Final review: read the call's checklist line by line", "kind": "milestone",
              "due_by": (submit_by - timedelta(days=1)).isoformat() if submit_by else None, "status": "milestone"},
             {"key": "submit", "label": "Submit (leave a 3-day buffer for portal problems)", "kind": "milestone",
              "due_by": submit_by.isoformat() if submit_by else None, "status": "milestone"}]
    if deadline:
        steps.append({"key": "deadline", "label": "Official deadline", "kind": "milestone", "due_by": deadline.isoformat(), "status": "milestone"})
    biggest = max((t["lead_days"] for t in tasks if t["kind"] != "longterm"), default=0)
    summary = {"deadline": deadline.isoformat() if deadline else None, "days_left": days_left, "tasks": len(tasks),
               "start_today": sum(t["status"] in ("late", "tight") for t in tasks),
               "not_feasible": [t["label"] for t in tasks if t["status"] == "not_feasible"],
               "weeks_needed": -(-(biggest + SUBMIT_BUFFER_DAYS + 1) // 7) if biggest else 0}
    if deadline is None:
        summary["message"] = (f"No fixed deadline listed. Budget about {summary['weeks_needed']} weeks, and confirm the next cycle's date on the official page."
                              if tasks else "No fixed deadline listed and nothing missing — confirm the next cycle's date on the official page.")
    elif days_left is not None and days_left < 0:
        summary["message"] = "This deadline has passed — use the plan for the next cycle."
    elif summary["not_feasible"]:
        summary["message"] = "Some items can't realistically be finished before this deadline: " + ", ".join(summary["not_feasible"]) + ". Consider the next cycle or a program with fewer requirements."
    elif summary["start_today"]:
        summary["message"] = f"{summary['start_today']} item(s) need to start right now to make the deadline."
    else:
        summary["message"] = "You're on track — start the earliest item on its date."
    return {"summary": summary, "tasks": tasks, "milestones": steps}


def to_ics(opp: Opportunity, plan: dict) -> str:
    """All-day events for each task start/due and the milestones, importable into any calendar app."""
    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

    def ev(uid: str, day: str, title: str, desc: str = "") -> list[str]:
        d = datetime.strptime(day, "%Y-%m-%d").strftime("%Y%m%d")
        nxt = (datetime.strptime(day, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y%m%d")
        return ["BEGIN:VEVENT", f"UID:{uid}@fundiq", f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
                f"DTSTART;VALUE=DATE:{d}", f"DTEND;VALUE=DATE:{nxt}", f"SUMMARY:{esc(title)}", f"DESCRIPTION:{esc(desc)}", "END:VEVENT"]
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//FundIQ//Prep plan//EN", "CALSCALE:GREGORIAN"]
    name = opp.title[:60]
    for t in plan["tasks"]:
        if t["start_by"]:
            lines += ev(f"{opp.uid}-{t['key']}-start", t["start_by"], f"Start: {t['label']} — {name}", t["advice"])
        if t["due_by"]:
            lines += ev(f"{opp.uid}-{t['key']}-due", t["due_by"], f"Due: {t['label']} — {name}")
    for m in plan["milestones"]:
        if m["due_by"]:
            lines += ev(f"{opp.uid}-{m['key']}", m["due_by"], f"{m['label']} — {name}")
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
