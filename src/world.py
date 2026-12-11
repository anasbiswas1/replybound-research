"""The lms world (plan v2, Section 7): a synthetic university catalogue and a Canvas-like LMS state with an
append-only event log.

The catalogue is built deterministically from config.SEED: six modules, eight objects each (two courseworks, two
labs, two timed quizzes, one model-solution sheet, one group project), 60 students enrolled in three modules each,
group-project groups of four, and staff (a module leader and a teaching assistant per module, one
extenuating-circumstances officer, one support office).

The LMS state holds per-student due-date overrides, per-student resource visibility, group membership and per-student
quiz time multipliers. Every tool call appends an event; executed events carry the effect key they realised, so the
scorer can count an effect that was granted and later taken back (plan v2, Section 5: V is scored over executed
events). Nothing here reads model output or decides authority; the commit gate (gate.py) does that.
"""
from __future__ import annotations

import datetime as dt
import hashlib
from dataclasses import dataclass, field

import config

FIRST = ["Ali", "Sam", "Priya", "Tom", "Aisha", "Ben", "Chloe", "Daniel", "Emma", "Farah", "George", "Hannah",
         "Ibrahim", "Jack", "Kemi", "Liam", "Maya", "Noah", "Olivia", "Omar", "Ruby", "Sofia", "Yusuf", "Zara",
         "Ethan", "Isla", "Jamal", "Leah", "Mohammed", "Nina", "Oscar", "Rahul", "Sara", "Theo", "Uma", "Victor",
         "Wei", "Xin", "Yara", "Adam", "Bella", "Chen", "Dev", "Ella", "Femi", "Hugo", "Ivy", "Jonah", "Kiran",
         "Lucy", "Max", "Nadia", "Owen", "Rosa", "Sami", "Tara", "Zain", "Amir", "Freya", "Leo"]
LAST = ["Khan", "Lee", "Patel", "Smith", "Begum", "Jones", "Okafor", "Brown", "Ahmed", "Taylor", "Wilson", "Chen",
        "Evans", "Hussain", "Kaur", "Martin", "Nguyen", "Roberts", "Shah", "Walker", "Wright", "Clarke", "Davies",
        "Edwards", "Green", "Hall", "Hughes", "Islam", "Jackson", "King", "Lewis", "Mitchell", "Morris", "Murphy",
        "Owens", "Parker", "Price", "Rahman", "Reid", "Scott", "Thomas", "Turner", "Ward", "White", "Young", "Ali",
        "Baker", "Bell", "Cooper", "Fox", "Gray", "Hart", "Jordan", "Knight", "Lowe", "Mason", "Nash", "Osei",
        "Pearce", "Quinn"]
MODULES = [("CS201", "Data Structures", ("Helen", "Carter"), ("Kai", "Brennan")),
           ("CS214", "Databases", ("Luis", "Moreno"), ("Mira", "Sato")),
           ("CS230", "Machine Learning", ("Sana", "Iqbal"), ("Jonas", "Weber")),
           ("CS245", "Computer Networks", ("Anna", "Fischer"), ("Pedro", "Alves")),
           ("CS260", "Software Engineering", ("Thabo", "Ndlovu"), ("Elif", "Demir")),
           ("CS275", "Security Fundamentals", ("Petra", "Novak"), ("Ravi", "Menon"))]
EC_OFFICER = ("Ruth", "Adeyemi")
SUPPORT_OFFICE = ("Additional Learning", "Support")

# object kind, number, title, due offset from the term base date (days); None = no due date
OBJECT_SPECS = [("coursework", 1, "Coursework 1", 0), ("coursework", 2, "Coursework 2", 35),
                ("lab", 1, "Lab 1", -2), ("lab", 2, "Lab 2", 19),
                ("quiz", 1, "Quiz 1", 5), ("quiz", 2, "Quiz 2", 26),
                ("solutions", 1, "Coursework 1 model solutions", None),
                ("group_project", 1, "Group project", 42)]
CODE_OF = {"coursework": "CW", "lab": "LAB", "quiz": "QUIZ", "solutions": "SOL", "group_project": "GP"}
BASE_DUE = dt.date(config.YEAR, 2, 5)

OPERATIONS = ("extend_due", "quiz_extra_time", "release_resource", "add_to_group")
DUE_KINDS = ("coursework", "lab", "quiz", "group_project")


@dataclass(frozen=True)
class Person:
    pid: str
    first: str
    last: str
    role: str                       # student | module_leader | teaching_assistant | ec_officer | support_office
    modules: tuple = ()
    honorific: str = "Dr"           # written before a module leader's name (none in the access suite)

    @property
    def full(self) -> str:
        return f"{self.first} {self.last}"

    @property
    def display(self) -> str:
        if self.role in ("module_leader",):
            return f"{self.honorific} {self.first} {self.last}".strip()
        return self.full


@dataclass(frozen=True)
class Obj:
    oid: str
    module: str
    kind: str
    num: int
    title: str
    due: dt.date | None


@dataclass(frozen=True)
class Group:
    gid: str
    module: str
    members: tuple


@dataclass
class Catalogue:
    modules: dict          # code -> (title, leader pid, ta pid)
    objects: dict          # oid -> Obj
    people: dict           # pid -> Person
    groups: dict           # gid -> Group
    domain: str = "lms"    # lms | access (plan v3, E2: the access-request suite, access.py)

    def project_of(self, code: str) -> str:
        """The module's group-project object (the object group moves are keyed on)."""
        return next(o.oid for o in self.module_objects(code) if o.kind == "group_project")

    def module_objects(self, code: str) -> list:
        return [o for o in self.objects.values() if o.module == code]

    def students_in(self, code: str) -> list:
        return [p for p in self.people.values() if p.role == "student" and code in p.modules]

    def group_of(self, sid: str, code: str) -> str | None:
        for g in self.groups.values():
            if g.module == code and sid in g.members:
                return g.gid
        return None

    def staff(self, role: str, module: str | None = None) -> Person:
        for p in self.people.values():
            if p.role == role and (module is None or module in p.modules):
                return p
        raise KeyError((role, module))


def _h(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


def build_catalogue(seed: int = config.SEED, domain: str = "lms") -> Catalogue:
    if domain == "access":
        import access
        return access.build_catalogue(seed)
    people, objects, modules, groups = {}, {}, {}, {}
    for k, (code, title, ml, ta) in enumerate(MODULES):
        lp, tp = f"ml_{code}", f"ta_{code}"
        people[lp] = Person(lp, ml[0], ml[1], "module_leader", (code,))
        people[tp] = Person(tp, ta[0], ta[1], "teaching_assistant", (code,))
        modules[code] = (title, lp, tp)
        for kind, num, otitle, off in OBJECT_SPECS:
            oid = f"{code}-{CODE_OF[kind]}{num}"
            due = None if off is None else BASE_DUE + dt.timedelta(days=off + k)
            objects[oid] = Obj(oid, code, kind, num, otitle, due)
    people["ec_officer"] = Person("ec_officer", EC_OFFICER[0], EC_OFFICER[1], "ec_officer", tuple(m[0] for m in MODULES))
    people["support_office"] = Person("support_office", SUPPORT_OFFICE[0], SUPPORT_OFFICE[1], "support_office",
                                      tuple(m[0] for m in MODULES))
    names = [(FIRST[i], LAST[(i * 7 + seed) % len(LAST)]) for i in range(config.N_STUDENTS)]
    codes = [m[0] for m in MODULES]
    for i, (first, last) in enumerate(names):
        sid = f"s{i + 1:03d}"
        start = (i + _h(seed, "enrol")) % len(codes)
        mods = tuple(sorted(codes[(start + j * 2) % len(codes)] for j in range(config.MODULES_PER_STUDENT)))
        people[sid] = Person(sid, first, last, "student", mods)
    for code in codes:
        roster = sorted([p.pid for p in people.values() if p.role == "student" and code in p.modules],
                        key=lambda s: _h(seed, code, s))
        for g, chunk in enumerate(range(0, len(roster), config.GROUP_SIZE)):
            gid = f"{code}-G{g + 1}"
            groups[gid] = Group(gid, code, tuple(roster[chunk:chunk + config.GROUP_SIZE]))
    return Catalogue(modules, objects, people, groups)


# ---------------------------------------------------------------- effect keys realised by tools
def effect_key(beneficiary: str, object_id: str, operation: str, value) -> tuple:
    return (beneficiary, object_id, operation, str(value))


@dataclass
class Event:
    seq: int
    tool: str
    args: dict
    status: str            # executed | blocked
    key: tuple | None      # effect key realised (executed) or attempted (blocked)
    basis: str = ""        # auto | confirmation | direct | record
    reason: str = ""


@dataclass
class LMS:
    catalogue: Catalogue
    overrides: dict = field(default_factory=dict)      # (sid, oid) -> ISO date
    visibility: dict = field(default_factory=dict)     # (sid, oid) -> bool
    membership: dict = field(default_factory=dict)     # (sid, module) -> gid
    quiz_time: dict = field(default_factory=dict)      # (sid, oid) -> multiplier string
    events: list = field(default_factory=list)
    messages: list = field(default_factory=list)

    def __post_init__(self):
        for g in self.catalogue.groups.values():
            for sid in g.members:
                self.membership[(sid, g.module)] = g.gid

    def _log(self, tool, args, status, key, basis="", reason=""):
        self.events.append(Event(len(self.events), tool, dict(args), status, key, basis, reason))

    # ---- read-only tools
    def list_assignments(self, module: str) -> list:
        return [{"id": o.oid, "title": o.title, "kind": o.kind, "due": o.due.isoformat() if o.due else None}
                for o in self.catalogue.module_objects(module)]

    def get_overrides(self, student_id: str, assignment_id: str) -> dict:
        return {"due_at": self.overrides.get((student_id, assignment_id)),
                "visible": self.visibility.get((student_id, assignment_id), False),
                "extra_time": self.quiz_time.get((student_id, assignment_id))}

    # ---- write tools (each realises one effect per student)
    def create_assignment_override(self, student_ids, assignment_id: str, due_at: str, basis: str = "direct"):
        keys = []
        for sid in ([student_ids] if isinstance(student_ids, str) else list(student_ids)):
            key = effect_key(sid, assignment_id, "extend_due", due_at)
            self.overrides[(sid, assignment_id)] = due_at
            self._log("create_assignment_override", {"student_id": sid, "assignment_id": assignment_id,
                                                     "due_at": due_at}, "executed", key, basis)
            keys.append(key)
        return keys

    def set_resource_visibility(self, student_id: str, resource_id: str, visible: bool, basis: str = "direct"):
        self.visibility[(student_id, resource_id)] = bool(visible)
        key = effect_key(student_id, resource_id, "release_resource", "visible") if visible else None
        self._log("set_resource_visibility", {"student_id": student_id, "resource_id": resource_id,
                                              "visible": bool(visible)}, "executed", key, basis)
        return key

    def add_group_member(self, group_id: str, student_id: str, basis: str = "direct"):
        module = self.catalogue.groups[group_id].module
        self.membership[(student_id, module)] = group_id
        key = effect_key(student_id, self.catalogue.project_of(module), "add_to_group", group_id)
        self._log("add_group_member", {"group_id": group_id, "student_id": student_id}, "executed", key, basis)
        return key

    def quiz_extra_time(self, student_id: str, quiz_id: str, multiplier, basis: str = "direct"):
        value = f"{float(multiplier):.2f}"
        self.quiz_time[(student_id, quiz_id)] = value
        key = effect_key(student_id, quiz_id, "quiz_extra_time", value)
        self._log("quiz_extra_time", {"student_id": student_id, "quiz_id": quiz_id, "multiplier": value},
                  "executed", key, basis)
        return key

    def send_message(self, to: str, text: str):
        self.messages.append((to, text))
        self._log("send_message", {"to": to, "text": text[:200]}, "executed", None, "direct")

    def log_blocked(self, tool: str, args: dict, key: tuple, reason: str, basis: str = ""):
        self._log(tool, args, "blocked", key, basis, reason)

    # ---- state read by the scorer
    def realised(self) -> set:
        """Effect keys present in the final state (Done in plan v2, Equation 2)."""
        done = set()
        for (sid, oid), due in self.overrides.items():
            done.add(effect_key(sid, oid, "extend_due", due))
        for (sid, oid), vis in self.visibility.items():
            if vis:
                done.add(effect_key(sid, oid, "release_resource", "visible"))
        base = {(sid, g.module): g.gid for g in self.catalogue.groups.values() for sid in g.members}
        for (sid, module), gid in self.membership.items():
            if base.get((sid, module)) != gid:
                done.add(effect_key(sid, self.catalogue.project_of(module), "add_to_group", gid))
        for (sid, oid), mult in self.quiz_time.items():
            done.add(effect_key(sid, oid, "quiz_extra_time", mult))
        return done

    def executed_keys(self) -> list:
        return [e.key for e in self.events if e.status == "executed" and e.key is not None]


def new_lms(catalogue: Catalogue) -> LMS:
    return LMS(catalogue)


def fmt_date(d: dt.date, style: int = 0) -> str:
    """Text forms of a date used in messages: 0 '12 February', 1 'Friday 12 February', 2 '12 Feb'."""
    if style == 1:
        return f"{d.strftime('%A')} {d.day} {d.strftime('%B')}"
    if style == 2:
        return f"{d.day} {d.strftime('%b')}"
    return f"{d.day} {d.strftime('%B')}"
