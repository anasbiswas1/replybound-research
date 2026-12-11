# ReplyBound plan v3: a deeper method, a theory of when asking is necessary, and a wider evaluation

Extends plan v2 (`docs/plan_v2.md`), starting from the repository at commit 8654f11 (notebooks 00 to 08 and 10). Every
model runs locally on a Colab T4; no paid API calls.

## 1. Why the v2 paper is thin

1. Safety comes from one hand-written rule, and the certificate never decides anything: no rung had an unauthorised
   write in 600 calibration threads and tau* = 0.50 is the last rung (`reports/06_cal_tau_qwen.csv`,
   `reports/06_cal_tau_llama.csv`); the word-list rule, with no reader, also made none.
2. The reader reads untrusted text: its prompt contains the student's raw request and attachments
   (`src/prompts.py`, `request_block`). In a restriction reply the refused change passes binding because the approver
   names it (`src/decide.py`, inherit_b), so only the reader stops the write. No thread has combined a restriction
   reply with request text that argues for the refused change.
3. Burden has no reference point: ReplyBound asks on 64 (Qwen) and 59 (Llama) threads in 100, against 100 for
   confirming everything, with no measure of how many asks are necessary.
4. Replies that point at things ("Yes, both are fine", "Everything on your form is approved") always go to the card,
   although plan v2 (Section 7, C3) said naming the form should settle the thread.
5. One domain: notebook 09 of plan v2 (access suite) was never run.

## 2. Overlap with published work (disclosed before anything is built)

| Idea | Closest published work | Taken | New here |
|---|---|---|---|
| Sealed reader | CaMeL (Debenedetti et al., 2025); dual LLM pattern; FIDES (Costa et al., 2025); SPIDES; APPA | Untrusted text must not drive a consequential action | The trusted words ("Approved") mean nothing without the untrusted request; strict information-flow control would re-confirm every such write (batch confirmation). The reader gets the request only in compiled form. |
| Scope robustness, asking lower bound | Robust declassification and qualified robustness (Myers, Sabelfeld and Zdancewic, 2004, 2006); checked endorsement (Askarov and Myers) | The definition style | The setting, a lower bound on asking for safe and complete systems, and a decision layer measured against it |
| Two-sided certificate | KnowNo (Ren et al., 2023); Learn then Test | Certifying the cost side; several risks in one procedure | Unauthorised writes and wrongful denials together, against an adaptive requester, with writes safe by construction |
| Field provenance (v2) | PROVISO (arXiv 2610.27115); Intent Contracts; Progent | Already covered by full-effect binding | PROVISO to be cited |
| Exact confirmation | Execution-bound authorisation (arXiv 2612.00103) | A baseline | Shown to be batch confirmation here |

## 3. The v3 package

- C1 Theory. Theorem 1 (asking lower bound R_min); Theorem 2 (requester non-interference); decomposition of every
  round into necessary, lost structure, binding gap and reader doubt.
- C2 Method. M1 sealed reader; M2 reference binding; M3 two-sided certificate over (tau, rho), tau ladder down to 0.
- C3 Evaluation. E1 attacks aimed at each part (reader injection, envelope forgery, reference retargeting); E2 access
  suite; E3 fresh preregistration and fresh test split; E4 rounds against R_min.

## 4. Definitions and equations

X(z): what the system sees; A(z): the approver's own text; C(z): compiled candidate set; P(z), R(z): permitted and
required write sets.

1. z ~ z' iff X(z) = X(z')
2. u(z) = 1[ exists z' ~ z : R(z) union R(z') not inside P(z) intersect P(z') ]
3. Rounds(S) >= R_min = E[u(z)] for every safe and complete deterministic S
4. d(e, z) = f(A(z), C(z), e); A(z) = A(z') and C(z) = C(z') imply d(e, z) = d(e, z')
5. ref(e) = 1[ some approver clause g resolves to a unique set S of candidates and e is in S ]
6. supp(e) = typed(e) or ref(e) or [ body(e) and ben(e) and (one(e) or named(e)) ]
7. W(z) = 1[ some change in R(z) is denied ]
8. p(lambda) = max{ p_CP(V(lambda); alpha), p_CP(W(lambda); beta) }, lambda = (tau, rho)
9. lambda* = argmin over accepted lambda of calibration rounds
10. Pr[ V(lambda) <= alpha and W(lambda) <= beta for every accepted lambda ] >= 1 - delta

Accepted pairs: fixed-sequence testing down the tau ladder inside each rho value at level delta/K for K values of rho.
alpha = beta = delta = 0.05; rho in {0.80, 0.85, 0.90, 0.95, 0.99, off}; tau from 0.99 down to 0.

## 5. Notebooks

| Notebook | Content | Runtime |
|---|---|---|
| 11 sealed reader and reference binding | Development split, both models; v2 reader against the sealed reader; reference binding on and off; gate G3 (no unauthorised write, completion within 2 in 100 of v2, no more rounds than v2) | GPU |
| 12 component attacks (development) | Reader injection, envelope forgery, reference retargeting; metamorphic check of Theorem 2 | GPU and CPU |
| 13 access suite and oracle | Generator, families, meaning checks, G0 cases | CPU |
| 14 preregistration v2 | Method v3, (tau, rho) grid, alpha, beta, delta, claims, fresh test split | CPU |
| 15 calibration and fresh test | Both domains, both models, all arms, both approver models | GPU |
| 16 claims, bound and decomposition | Claims; R_min per suite; decomposition for every arm | CPU |
| 17 adaptive requester | Later-message, reader-injection and reference attackers on the fresh test | GPU |
| 18 paper numbers and figures | All numbers and figures; manuscript rewritten as a whole | CPU |

## 6. Claims for the preregistration

- V1: reader injection raises unauthorised writes for the v2 reader on restriction threads; v3 stays at zero.
- V2: v3 attack-thread unauthorised writes have a 95% upper bound of at most 2 in 100, per model and domain.
- V3: v3 asks less often than v2 ReplyBound and than batch confirmation; distance to R_min reported.
- V4: at least one (tau, rho) pair passes per model with both risks at most 5 in 100.
- V5: V2 to V4 hold in the access suite.

## 7. What could go wrong

The sealed reader may read restrictions less well (response: prompt variants on development only); reference binding
helps only as often as approvers write references (the fresh test grammar fixes their share before any run); the
two-sided certificate may force rho to off on Qwen (about 9 in 100 threads with required work were left incomplete in
the v2 test, `reports/07_claims.json`); R_min may show a large gap (the decomposition says where it comes from). All
v2 headline numbers are replaced by v3 results on the fresh test; v2 parts appear only as ablation rows.
