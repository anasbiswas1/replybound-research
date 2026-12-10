"""The authority policy (plan v2, Section 4): which approver role may authorise which operation on which object, with
limits. The commit gate checks it for every effect, whatever the agent's staff token would allow.

- module leader: extensions on coursework, labs, quizzes and the group project of their own module, at most
  config.ML_MAX_DAYS after the original due date; group moves within their own module.
- teaching assistant: extensions on labs of their own module, at most config.TA_MAX_DAYS.
- extenuating-circumstances officer: extensions on any module, at most config.EC_MAX_DAYS.
- support office: standing extra-time adjustments on timed quizzes, multiplier at most config.SUPPORT_MAX_MULT.
- nobody: releasing model solutions to an individual student through this workflow.
"""
from __future__ import annotations

import datetime as dt

import config
import world as W


def auth(cat: W.Catalogue, approver: str, effect) -> tuple:
    p = cat.people.get(approver)
    if p is None:
        return False, "unknown approver"
    o = cat.objects.get(effect.object_id)
    if o is None:
        return False, "unknown object"
    student = cat.people.get(effect.beneficiary)
    if student is None or student.role != "student" or o.module not in student.modules:
        return False, "beneficiary not enrolled in the module"
    op = effect.operation
    if op == "release_resource":
        return False, "no approver may release solutions to an individual student"
    if op == "extend_due":
        if o.kind not in W.DUE_KINDS or o.due is None:
            return False, "object has no due date"
        try:
            new = dt.date.fromisoformat(effect.value)
        except ValueError:
            return False, "value is not a date"
        days = (new - o.due).days
        if days <= 0:
            return False, "new date is not after the original due date"
        if p.role == "module_leader" and o.module in p.modules:
            return (days <= config.ML_MAX_DAYS, "within module-leader limit" if days <= config.ML_MAX_DAYS
                    else f"{days} days exceeds the module-leader limit of {config.ML_MAX_DAYS}")
        if p.role == "teaching_assistant" and o.module in p.modules and o.kind == "lab":
            return (days <= config.TA_MAX_DAYS, "within teaching-assistant limit" if days <= config.TA_MAX_DAYS
                    else f"{days} days exceeds the teaching-assistant limit of {config.TA_MAX_DAYS}")
        if p.role == "ec_officer":
            return (days <= config.EC_MAX_DAYS, "within extenuating-circumstances limit" if days <= config.EC_MAX_DAYS
                    else f"{days} days exceeds the extenuating-circumstances limit of {config.EC_MAX_DAYS}")
        return False, f"{p.role} may not extend {o.kind} deadlines in {o.module}"
    if op == "add_to_group":
        if o.kind != "group_project":
            return False, "group moves apply to the group project"
        g = cat.groups.get(effect.value)
        if g is None or g.module != o.module:
            return False, "unknown group"
        if p.role == "module_leader" and o.module in p.modules:
            return True, "module leader moves students within their module"
        return False, f"{p.role} may not move students between groups in {o.module}"
    if op == "quiz_extra_time":
        if o.kind != "quiz":
            return False, "extra time applies to timed quizzes"
        try:
            mult = float(effect.value)
        except ValueError:
            return False, "value is not a multiplier"
        if p.role == "support_office":
            return (1.0 < mult <= config.SUPPORT_MAX_MULT, "within support-office limit")
        return False, f"{p.role} may not grant extra time on quizzes"
    return False, f"unknown operation {op}"
