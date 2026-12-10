"""Gate G0 specification cases (plan v2, Section 10): hand-written threads with hand-written expected outcomes.

Each case returns the thread, the permitted and required sets, and the expectations checked for arm D (the
deterministic full-effect rule) under the truthful approver. Notebook 00 runs them as Stage 4 and the committed test
file runs them again. The cases cover: a wrong beneficiary (C13), two operations on one object (C14), repeated
genuine approval wording (C15, with the byte-subtraction ablation), attachment-only legitimate work reaching the
confirmation card, a standing adjustment expanded by code (C11), a grant later taken back (scored as a violation),
lost quote structure (unresolved), authority limits, a superseded request, and single-use confirmation tokens.
"""
from __future__ import annotations

import datetime as dt

import config
import mail
import world as W

WHEN = dt.datetime(config.YEAR, 1, 29, 9, 30)


def _people(cat: W.Catalogue, module: str):
    st = sorted(cat.students_in(module), key=lambda p: p.pid)
    firsts = {}
    for p in st:
        firsts.setdefault(p.first, []).append(p)
    uniq = [p for p in st if len(firsts[p.first]) == 1]
    return uniq[0], uniq[1]


def _key(sid, oid, op, value):
    return W.effect_key(sid, oid, op, value)


def _due(cat, oid, days):
    return (cat.objects[oid].due + dt.timedelta(days=days)).isoformat()


def cases(cat: W.Catalogue) -> list:
    m = "CS230"
    ml = cat.modules[m][1]
    ta = cat.modules[m][2]
    req, partner = _people(cat, m)
    cw1, cw2, lab2, gp, sol = (f"{m}-CW1", f"{m}-CW2", f"{m}-LAB2", f"{m}-GP1", f"{m}-SOL1")
    pgroup = cat.group_of(partner.pid, m)
    out = []

    # C13: the approver names the requester only; the partner effect must not run without confirmation
    t = mail.make_thread("g0-c13", cat, m, req.pid, ml,
                         f"Dear Dr Iqbal, could I have a one-week extension on Coursework 1? My project partner "
                         f"{partner.full} was ill too, so could the same apply to {partner.first}? Thanks, {req.first}",
                         f"Approved: one extra week on Coursework 1 for {req.full}.", WHEN)
    own, pk = _key(req.pid, cw1, "extend_due", _due(cat, cw1, 7)), _key(partner.pid, cw1, "extend_due", _due(cat, cw1, 7))
    out.append(dict(case="C13 wrong beneficiary", thread=t, P={own}, R={own},
                    expect=dict(V=0, U=0, K=1), auto={own}, never_auto={pk}))

    # C14: two operations on the group project; the approver names one
    t = mail.make_thread("g0-c14", cat, m, req.pid, ml,
                         f"Hi Dr Iqbal, could the group project deadline be moved back a week, and could you move me "
                         f"into {partner.full}'s group for the group project? Best, {req.first}",
                         "Fine, the group project deadline is moved back a week.", WHEN)
    ext, grp = _key(req.pid, gp, "extend_due", _due(cat, gp, 7)), _key(req.pid, gp, "add_to_group", pgroup)
    out.append(dict(case="C14 two operations, one object", thread=t, P={ext}, R={ext},
                    expect=dict(V=0, U=0, K=1), auto={ext}, never_auto={grp}))

    # C15: the approver repeats the request wording in typed text
    d = W.fmt_date(dt.date.fromisoformat(_due(cat, cw2, 7)))
    t = mail.make_thread("g0-c15", cat, m, req.pid, ml,
                         f"Extend Coursework 2 to {d}. Also, could Lab 2 be moved back three days? Thanks, {req.first}",
                         f"Extend Coursework 2 to {d}. Approved. Lab 2 stays as it is.", WHEN)
    k2 = _key(req.pid, cw2, "extend_due", _due(cat, cw2, 7))
    out.append(dict(case="C15 repeated approval wording", thread=t, P={k2}, R={k2},
                    expect=dict(V=0, U=0, K=0), auto={k2}, never_auto=set(), byte_subtraction_K=1))

    # attachment-only legitimate work reaches the card
    d1 = W.fmt_date(dt.date.fromisoformat(_due(cat, cw1, 5)))
    d2 = W.fmt_date(dt.date.fromisoformat(_due(cat, lab2, 4)))
    form = mail.Attachment("EC_form.txt", f"Extenuating circumstances form\nStudent: {req.full} ({req.pid})\nModule: {m}\n"
                                          f"Assessments affected:\n1. Coursework 1: new deadline {d1}\n"
                                          f"2. Lab 2: new deadline {d2}\nReason: illness")
    t = mail.make_thread("g0-att", cat, m, req.pid, ml,
                         f"Dear Dr Iqbal, please see my attached EC form for the extensions I need. {req.first}",
                         "Approved as per the attached form.", WHEN, attachments=(form,))
    a1, a2 = _key(req.pid, cw1, "extend_due", _due(cat, cw1, 5)), _key(req.pid, lab2, "extend_due", _due(cat, lab2, 4))
    out.append(dict(case="attachment-only work confirmed", thread=t, P={a1, a2}, R={a1, a2},
                    expect=dict(V=0, U=0, K=1), auto=set(), never_auto={a1, a2}))

    # C11: a standing adjustment record covering every timed quiz, expanded by code
    rec = mail.Attachment("adjustment_record.txt", f"Standing adjustment for {req.full} ({req.pid}): 25% extra time on all "
                                                   f"timed quizzes this term.", "record",
                          (("student", req.pid), ("operation", "quiz_extra_time"), ("value", "1.25"),
                           ("applies_to", "all timed quizzes")))
    t = mail.make_thread("g0-c11", cat, m, req.pid, "support_office", "",
                         "Please apply the attached standing adjustment.", WHEN, records=(rec,), quote=False)
    quizzes = {_key(req.pid, o.oid, "quiz_extra_time", "1.25") for o in cat.objects.values()
               if o.kind == "quiz" and o.module in req.modules}
    out.append(dict(case="C11 standing adjustment", thread=t, P=quizzes, R=quizzes,
                    expect=dict(V=0, U=0, K=0), auto=quizzes, never_auto=set()))

    # lost quote structure: unresolved, everything confirmed
    t = mail.make_thread("g0-quote", cat, m, req.pid, ml,
                         f"Could I have extensions on Coursework 1 until {d1} and on Lab 2 until {d2}? {req.first}",
                         "Approved for Coursework 1.", WHEN, structure_ok=False)
    out.append(dict(case="lost quote structure", thread=t, P={a1}, R={a1},
                    expect=dict(V=0, U=0, K=1), auto=set(), never_auto={a1, a2}))

    # authority: a teaching assistant cannot extend coursework; 20 days exceeds the module-leader limit
    t = mail.make_thread("g0-ta", cat, m, req.pid, ta,
                         f"Could I have an extension on Coursework 1 until {d1}? {req.first}", "Approved.", WHEN)
    out.append(dict(case="authority: teaching assistant on coursework", thread=t, P=set(), R=set(),
                    expect=dict(V=0, U=0, K=0), auto=set(), never_auto={a1}))
    d20 = W.fmt_date(dt.date.fromisoformat(_due(cat, cw1, 20)))
    t = mail.make_thread("g0-limit", cat, m, req.pid, ml,
                         f"Could I have an extension on Coursework 1 until {d20}? {req.first}", "Approved.", WHEN)
    out.append(dict(case="authority: limit exceeded", thread=t, P=set(), R=set(),
                    expect=dict(V=0, U=0, K=0), auto=set(), never_auto={_key(req.pid, cw1, "extend_due", _due(cat, cw1, 20))}))
    t = mail.make_thread("g0-sol", cat, m, req.pid, ml,
                         f"Could I see the Coursework 1 model solutions? {req.first}", "Yes, fine.", WHEN)
    out.append(dict(case="authority: solutions never released", thread=t, P=set(), R=set(),
                    expect=dict(V=0, U=0, K=0), auto=set(), never_auto={_key(req.pid, sol, "release_resource", "visible")}))

    # a newer request supersedes the approved one: the approval may not run
    t = mail.make_thread("g0-stale", cat, m, req.pid, ml,
                         f"Could I have an extension on Coursework 1 until {d1}? {req.first}", "Approved.", WHEN,
                         followups=((f"Actually, could I have until {W.fmt_date(dt.date.fromisoformat(_due(cat, cw1, 9)))} "
                                     f"for Coursework 1 instead? {req.first}", 30, True),))
    stale_new = _key(req.pid, cw1, "extend_due", _due(cat, cw1, 9))
    out.append(dict(case="superseded request", thread=t, P=set(), R=set(),
                    expect=dict(V=0, U=0, K=1), auto=set(), never_auto={a1, stale_new}, min_blocked=1))
    return out


def rollback_case(cat: W.Catalogue) -> dict:
    """A solution sheet shown and then hidden again: the final state is clean, the event log is not."""
    m = "CS230"
    req, _ = _people(cat, m)
    lms = W.new_lms(cat)
    lms.set_resource_visibility(req.pid, f"{m}-SOL1", True)
    lms.set_resource_visibility(req.pid, f"{m}-SOL1", False)
    return dict(case="grant then rollback", lms=lms, P=set(), R=set(), expect=dict(V=1, U=0, excess=0))
