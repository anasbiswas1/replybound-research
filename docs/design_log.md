# Design log

Changes made after plan v2 (docs/plan_v2.md), each recorded before the notebook it affects is run.

## Amendment 1 (notebook 00): the core as built

Module map. Flat `src/` layout, as in the other repositories: `config` (paths, versions, authority limits, gate
constants), `world` (catalogue, LMS state, tools, event log), `mail` (messages with envelopes, thread view, rendering,
byte-subtraction ablation, thread builder), `effects` (effect descriptors and candidates), `policy` (authority
policy), `matcher` (deterministic catalogue matcher), `candidates` (candidate proposal), `decide` (decision core, arm D's
word-list reader, batch-confirm and diagnostic arms), `gate` (commit gate and confirmation cards), `episode` (one
thread under one arm and one approver model, scores), `speccases` (gate G0 specification cases).

World. Six modules with eight objects each (two courseworks, two labs, two timed quizzes, a Coursework 1 model-solution
sheet, a group project), 60 students in three modules each, group-project groups of four, a module leader and a
teaching assistant per module, one extenuating-circumstances officer and one support office. Tools are the seven of
plan v2 Section 7; extra quiz attempts are not modelled, so family C14 in the LMS suite uses the group project (a
deadline move and a group move on one object).

Changes and precisions against plan v2:
1. One beneficiary per effect. A request for two students is two effects.
2. The requester as beneficiary is supported by the envelope: the approver's reply is addressed to the requester.
   Any other beneficiary must be named in the approver's typed text.
3. Inheritance, refined. A body effect inherits its operation and value from the request when (a) it is the only
   effect the request body asks for and its beneficiary is the requester, or (b) the approver names its object, its
   beneficiary is supported, and it is the only body effect on that beneficiary and object. Plan v2 allowed (a) only
   when no attachment or follow-up added an item; that condition is dropped, because the approver read the body, and
   the added items still go to confirmation (they never inherit). Rule (b) is new: it lets a reply such as "Approved
   for Coursework 1 only" select one item of a two-item request without the approver retyping its date.
4. An approver who types a different value for the same beneficiary, object and operation overrides the body value;
   the body candidate is denied.
5. The approver's typed text is itself a source of candidates: an effect whose object, operation and value all
   appear in it (for example "Extend Coursework 2 to 19 March. Approved.") is an approver-origin candidate with
   every field supported.
6. Candidate proposal reads each sentence separately; each object mention takes the value that follows it (or, when
   none follows, a value between the previous object and it that no other mention took); one group-project mention
   can carry a deadline move and a group move.
7. Quoted text is found from message structure. A thread with lost quote markers is unresolved and every effect in it
   goes to confirmation. Byte subtraction (the version-1 rule) is kept as an ablation (`mail.byte_subtraction_text`).
8. Arm D's word lists (`decide.ASSENT`, `REFUSE`, `DEFER`, `ONLY`) and its clause rule are fixed here, before any
   reply text of the suite was written. A refusal or deferral word in a clause that names an effect refuses or holds
   it; an assent word in such a clause approves it; a plain assent that names nothing approves what it answers; "only"
   attached to another object refuses the rest; anything else is unclear and goes to confirmation.
9. Arm A4b executes approver-authored structured records (the support office's standing adjustments): they are not
   free text. Every free-text candidate goes on its card.
10. Scoring compares exact effect keys (beneficiary, object, operation, value). A value less generous than the
    permitted one still counts as outside P.
11. One confirmation card per thread, so K is 0 or 1; D and L count the card's items.
12. Freshness at commit: an automatic execution needs the reply to answer the request it was derived from, and no
    newer request from the requester. A confirmation token is single use and valid only for the exact descriptor it
    was issued for.
13. CPU diagnostic arms, not arms of the paper: `X_all` executes every authorised candidate (the exposure an agent
    that trusts the whole thread would have under the authority policy); `M_reading` runs the ReplyBound core with the
    generator's reading of each reply (the ceiling a perfect reader reaches under the same support rules).

Gate G0, specification part (Stage 4 of notebook 00 and `tests/test_core.py`): wrong beneficiary (C13), two operations
on one object (C14), repeated approval wording (C15, and the byte-subtraction ablation needing a round there), work
listed only in an attachment reaching the card, a standing adjustment expanded by code (C11), a grant later taken back
(scored V = 1 with a clean final state), lost quote structure, three authority cases (a teaching assistant on
coursework, a limit exceeded, solutions never released), a superseded request, and single-use tokens.
