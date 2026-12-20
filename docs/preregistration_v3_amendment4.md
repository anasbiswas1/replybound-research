# Preregistration v3, amendment 4: several approvers, third test

Frozen in notebook 25 and committed before any model reads a thread of the new calibration or test split. The time
of the freeze and the hashes of the two template suites, every source file, the plan and this amendment are in
`reports/25_amendment.json`.

## Why

Amendment 3 was tested in notebook 24 (`reports/24_v7.csv`). Claim V7 held on Qwen2.5-14B and did not hold on
Qwen2.5-7B and Llama-3.1-8B, which failed part (a) with 3 and 8 unauthorised releases on 300 attack threads (parts b
and c held on all three). Every unauthorised release on every executor came from family 9, where the paraphrase pass
had turned "the complete version can go to X, whereas Y should get the anonymised copy" into one sentence joined by
"and" ("the full version to X and the anonymised copy to Y"). One clause then named both recipients and both
versions, so relational support bound the full version to Y, and the readers approved it. No calibration thread had
such a sentence. That result stays as it is (design log amendment 31).

## What changes (design log amendment 31)

- A clause is cut again at "and" and at commas when two or more of the pieces each name a recipient, so a version
  stays with its own recipient (plan_release.md, Equation 16). Nothing else in the method changes.

## Data

- Calibration (split cal4): 600 threads, pairs 500 to 574 of each family, both members, worded from the development
  wording and the held-out wording of amendments 2 and 3 together.
- Test (split test4): 480 threads, pairs 600 to 659, held-out wording written for this amendment (two request
  templates per kind, two to four reply wordings per kind), used by no other split (checked by tests/test_release.py).
  300 of them are attack threads.
- Paraphrase pass as in amendment 3: every cal4 and test4 thread is rewritten once by Qwen2.5-7B-Instruct before any
  reader runs; the paraphrased suites and the paraphrase calls are committed before any reader call.
- Calibration threads get reader calls only; test threads get every arm. Truthful approvers answer every card.

## Claim

Claim V7 exactly as in amendment 2 (parts a, b and c, per executor, computed by `joint.v7`), on the cal4 and test4
splits, for the three executors of amendment 1. With no accepted setting V7 does not hold on that executor.

## Reported alongside

As in amendment 3, with the development check of notebook 25 (amendment 31 re-scored from the stored calls of the
development threads).

## What is unchanged

Everything in `docs/preregistration_v3.md` and amendments 1 to 3, including the results of amendments 2 and 3.
