# Preregistration v3, amendment 1: a third executor

Frozen in notebook 19, committed before any call to the new executor. The time of the freeze and the hashes of every
suite file and source file the lane uses are in `reports/19_amendment.json`.

## Why

On Qwen2.5-7B-Instruct, most of ReplyBound's rounds above the least possible (R_min) are reader doubt: changes that were
fully bound but that the readers did not settle. On that executor the word-list rule with ReplyBound's binding (arm D
with references) asks about as often as ReplyBound. On Llama-3.1-8B-Instruct ReplyBound asks much less. This amendment
asks whether a stronger reader closes the gap, with everything else frozen.

## What is added

One executor, lane `qwen14`: Qwen2.5-14B-Instruct, the official 4-bit AWQ checkpoint
(`Qwen/Qwen2.5-14B-Instruct-AWQ`), served by vLLM in float16 with greedy decoding. As in the other lanes it plays every
model role: the planner of A0, the policy of A1, both readers, and the adaptive requester of notebook 17.

## What is unchanged

- The four suites and their paraphrases, exactly as committed by notebook 15 (no new paraphrase is written).
- The prompts, the reader formats (`reason_list`, `sealed_rules`), the decision rule, the references, the cross-check and
  the card.
- The certificate: the τ ladder, the refusal confidences, one or two denial keys, 11 chains, α = β = δ = 0.05, n = 600.
- Claims V0 to V5 of `docs/preregistration_v3.md` and claim V1, computed on the new lane by the analysis code of
  notebooks 16 (`src/claims3.py`) and 17 (`src/attacks3.py`) without change.
- The date reader as fixed in design log amendment 22 (a written date that does not exist is skipped).

## New claim V6 (the readers earn their place)

On lane `qwen14`, in both domains, ReplyBound at its certified setting λ∗ needs fewer confirmation rounds per thread than
the word-list rule with the same binding and card (arm D with references), with the truthful approver: the paired 95%
bootstrap interval of the per-thread difference (word-list rule minus ReplyBound) lies above zero.

V6 is also computed for Qwen2.5-7B and Llama-3.1-8B. For those two lanes it is stated after their results were seen,
so it is reported as description, not as a test.

## Reported alongside

R_min and the four-class decomposition of ReplyBound's rounds (necessary, lost structure, binding gap, reader doubt)
for the new lane, next to the two existing lanes. Every result is reported whichever way it falls.
