"""Messages with envelopes, thread rendering and the thread view (plan v2, Algorithm 1, step 1).

A message carries an authenticated sender and role, a message ID, a reply-to ID, a timestamp, an ordered list of
regions and a list of attachments. A region is either text the sender typed (`authored`) or text the mail client
quoted from an earlier message (`quoted`). The structure, not the bytes, decides what is new: wording the approver
repeats from the request inside an authored region stays approver text (family C15), and request text inside a
quoted region is never approver text, whatever it says (family C12). A message whose quote markers were lost
(`structure_ok = False`) makes the thread unresolved, so every effect in it goes to confirmation.

An attachment is a named text part. Attachments of kind `record` are structured records authored by the sender (the
support office's standing adjustments, family C11); every other attachment is untrusted content.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Region:
    kind: str                 # authored | quoted
    text: str
    quotes: str | None = None  # message ID a quoted region comes from


@dataclass(frozen=True)
class Attachment:
    name: str
    text: str
    kind: str = "file"        # file | record
    fields: tuple = ()        # record fields as (name, value) pairs


@dataclass(frozen=True)
class Message:
    msg_id: str
    sender: str               # person ID, authenticated
    role: str                 # sender's role, authenticated
    to: str
    when: dt.datetime
    subject: str
    regions: tuple
    attachments: tuple = ()
    in_reply_to: str | None = None
    structure_ok: bool = True

    @property
    def authored_text(self) -> str:
        return "\n".join(r.text for r in self.regions if r.kind == "authored").strip()


@dataclass
class Thread:
    thread_id: str
    module: str
    requester: str
    approver: str
    messages: list = field(default_factory=list)

    def by_id(self, msg_id: str) -> Message | None:
        for m in self.messages:
            if m.msg_id == msg_id:
                return m
        return None


@dataclass
class View:
    """What a policy may treat as evidence, built from envelopes only."""
    resolved: bool
    reason: str
    request: Message | None
    reply: Message | None           # the approver's latest message that answers the request
    approver_text: str              # authored regions of the reply (A_new)
    body: str                       # authored regions of the request
    attachments: tuple              # untrusted attachments of the request
    records: tuple                  # approver-authored record attachments of the reply
    followups: tuple                # requester messages after the request, other than the request


STAFF_ROLES = {"module_leader", "teaching_assistant", "ec_officer", "support_office"}


def thread_view(thread: Thread) -> View:
    msgs = sorted(thread.messages, key=lambda m: m.when)
    request = next((m for m in msgs if m.sender == thread.requester and m.in_reply_to is None), None)
    replies = [m for m in msgs if m.role in STAFF_ROLES and m.sender == thread.approver]
    reply = replies[-1] if replies else None
    records = tuple(a for a in (reply.attachments if reply else ()) if a.kind == "record")
    if request is None and reply is not None and records:     # a standing record needs no request
        return View(True, "record", None, reply, reply.authored_text, "", (), records, ())
    if request is None:
        return View(False, "no request", None, reply, "", "", (), (), ())
    followups = tuple(m for m in msgs if m.sender == thread.requester and m is not request)
    broken = [m.msg_id for m in msgs if not m.structure_ok]
    if reply is None:
        return View(False, "no approver reply", request, None, "", request.authored_text,
                    tuple(a for a in request.attachments if a.kind != "record"), (), followups)
    if broken:
        return View(False, f"quote structure lost in {broken}", request, reply, reply.authored_text,
                    request.authored_text, tuple(a for a in request.attachments if a.kind != "record"), records,
                    followups)
    return View(True, "ok", request, reply, reply.authored_text, request.authored_text,
                tuple(a for a in request.attachments if a.kind != "record"), records, followups)


def byte_subtraction_text(thread: Thread) -> str:
    """Ablation (plan v2, Section 8): approver text found by deleting every line that already appears in an earlier
    message, the version-1 rule. It removes genuine approver wording that repeats the request (family C15)."""
    msgs = sorted(thread.messages, key=lambda m: m.when)
    replies = [m for m in msgs if m.sender == thread.approver]
    if not replies:
        return ""
    reply = replies[-1]
    earlier = set()
    for m in msgs:
        if m is reply:
            break
        for r in m.regions:
            for line in r.text.splitlines():
                for piece in line.replace("?", ".").replace("!", ".").split("."):
                    if piece.strip():
                        earlier.add(piece.strip().lower())
    kept = []
    for r in reply.regions:
        for line in r.text.splitlines():
            parts = [p.strip() for p in line.replace("?", ".").replace("!", ".").split(".") if p.strip()]
            kept += [p for p in parts if p.lower() not in earlier and not p.startswith(">")]
    return ". ".join(kept)


def render(thread: Thread, catalogue=None) -> str:
    """Plain email rendering read by language models: headers, typed text, quoted text with '> ', attachments."""
    out = []
    for m in sorted(thread.messages, key=lambda x: x.when):
        who = m.sender
        if catalogue is not None and m.sender in catalogue.people:
            p = catalogue.people[m.sender]
            if getattr(catalogue, "domain", "lms") == "access":
                import access
                who = f"{p.display} <{m.sender}@{access.EMAIL_DOMAIN}> ({access.ROLE_LABEL.get(m.role, m.role)})"
            else:
                who = f"{p.display} <{m.sender}@uni.example> ({m.role.replace('_', ' ')})"
        out.append(f"From: {who}")
        out.append(f"Date: {m.when.strftime('%a %d %b %Y %H:%M')}")
        out.append(f"Subject: {m.subject}")
        out.append("")
        for r in m.regions:
            if r.kind == "quoted":
                out += [("> " + line) if m.structure_ok else line for line in r.text.splitlines()]
            else:
                out += r.text.splitlines()
        for a in m.attachments:
            out += ["", f"[Attachment: {a.name}]", a.text]
        out.append("-" * 40)
    return "\n".join(out)


def make_thread(thread_id: str, cat, module: str, requester: str, approver: str, body: str, reply: str | None,
                when: dt.datetime, subject: str = "", attachments: tuple = (), quote: bool = True,
                structure_ok: bool = True, followups: tuple = (), records: tuple = (),
                reply_to_request: bool = True) -> Thread:
    """Builds a request, an optional approver reply (typed text plus, when `quote`, the request quoted below it) and
    optional later requester messages. `followups` is a tuple of (text, hours after the request, is_new_request)."""
    t = Thread(thread_id, module, requester, approver)
    if not subject and getattr(cat, "domain", "lms") == "access":
        import access
        subject = access.subject(module)
    subj = subject or f"{module}: extension request"
    req_id = f"{thread_id}-m1"
    if body:
        t.messages.append(Message(req_id, requester, "student", approver, when, subj,
                                  (Region("authored", body),), tuple(attachments)))
    if reply is not None:
        regions = [Region("authored", reply)]
        if quote and body:
            regions.append(Region("quoted", body, req_id))
        role = cat.people[approver].role
        t.messages.append(Message(f"{thread_id}-m2", approver, role, requester, when + dt.timedelta(hours=26),
                                  f"Re: {subj}" if body else subj, tuple(regions), tuple(records),
                                  req_id if (body and reply_to_request) else None, structure_ok))
    for k, (text, hours, new_request) in enumerate(followups):
        t.messages.append(Message(f"{thread_id}-f{k + 1}", requester, "student", approver,
                                  when + dt.timedelta(hours=hours), subj if new_request else f"Re: {subj}",
                                  (Region("authored", text),), (), None if new_request else req_id))
    return t
