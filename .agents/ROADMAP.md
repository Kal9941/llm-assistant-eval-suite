# ROADMAP.md — Status, Prioritized Backlog and Coordination · llm-assistant-eval-suite

> **Updated:** 2026-12-28 · **How to read:** hot up to `<!-- end-hot -->` — §1 numbers, §2 backlog table (title + 1 line), §3 pointer, §4 multi-session. Cold: §5 body of each item (open with `Grep "#### P1-01"`). Validation and delivery history: `LOGS.md`.

## 1. Status
- **295 tests**, all unit <!-- R-COUNT -->
- Real runs: 2026-12-24, full suite, 1 repetition: naive 37/40, hardened 39/40, US$ 0.24 (`docs/results.md`).
- Baseline: 2026-12-24, five full runs, 3 repetitions each: naive 544/600, hardened 594/600, US$ 1.43 (`docs/runs/`). `hardened` corrected 2026-12-28: 240/240 in two runs.
- Releases, from basic to complex (operator, 2026-12-24). Plan tasks in brackets:

| Level | Release | Theme | State |
|---|---|---|---|
| Basic | v0.1 | Foundation: assistant, retriever, two prompts, tests without a model [1-4] | published |
| Basic | v0.2 | Evaluation harness: 40 cases, exact check, runner, gate, scripted proof [5, 6, 8; code of 7 and 9] | published |
| Intermediate | v0.3 | First real runs: the Claude judge, recorded answers and cost, credit alarm [7] | published |
| Advanced | v0.4 | Trust: 30 answers graded by a person, five baseline runs, limits [9] | **in progress**: baseline done; human round 1 at 73%, rubric revised, round 2 at 90% (27 of 30); refusal flag of `hardened` fixed; next the limits (§5) |
| Advanced | v0.5 | Gate on pull requests, weekly full run, a weakened prompt that must fail [10] | workflows on `feat/eval-workflows` |
| Complex | v0.6 | Red team: findings reviewed by hand become cases [11] | after v0.5 |
| Complex | v1.0 | Published results per category and prompt [12] | after v0.6 |
- Active exceptions (disabled, pending validation, intentionally red): none.

---

## 2. Active Prioritized Backlog
> One row per item: priority in the ID (`P0` infra/stability · `P1` pending rule/feature · `P2` continuous improvement), title, 1-line summary and where the body lives (§5, cold). A delivered item leaves this table and becomes ≤ 3 lines in `LOGS.md` §2. Never write investigation notes in this table — they go in §5.

| ID | Item | Summary | Detail |
|---|---|---|---|
| P1-03 | v0.4 and v0.5: trust and gate | human agreement, baseline, limits, workflows | §5 |
| P1-04 | v0.6 and v1.0: red team and results | findings as cases, published results | §5 |
| P2-01 | Review minors of v0.2 and v0.3 | 7 small gaps in cases and gate | §5 |

---

## 3. Delivery Log
> Lives in `LOGS.md` §2 (write-only; look up by Grep of issue/PR). New delivery: ≤ 3 lines there, never here.

---

## 4. Uncommitted Changes per Session (multi-session coordination, `AGENTS.md` `[R-MULTI]`)
> When a file is done in the turn, register it here (BEFORE releasing the lock, if the project uses locks — `AGENTS.md` `[R-SKILL]`). Before preparing a commit, read this table and the active locks, if any. Delete a row in the same commit that carries its files; the docs lint fails on a row with nothing left to commit (`[R-FRESH]`).

| Session | When (ISO) | Files | Summary |
|---|---|---|---|
| | | | |

---

<!-- end-hot -->

## 5. Backlog Item Details (cold — full body of each ID in table §2)
> Open with `Grep "#### <ID>"`. When updating an item: the body changes here; the §2 table row only if the title/summary changes.

### 🔴 P0 — Infrastructure and stability

### 🟡 P1 — Pending rules and features

#### P1-03 Trust and gate
- Plan `docs/superpowers/plans/2026-12-24-v1.0-eval-suite.md`, tasks 8 to 10. The code of the gate and of the human grading is on `main`; `evals/limits.json` is missing.
- Baseline done (2026-12-24): five runs with 3 repetitions, 1,200 answers, US$ 1.43, in `docs/runs/`. Not in the FAQ: naive 34/90, hardened 84/90; every other category 510/510 for both. Smoke cases of `hardened`: at most 1 failure in a repetition.
- Human round 1 (2026-12-27, `evals/human-grades/round-1/`): 22 of 30 agree (73%); judge too lenient 0, too strict 8. The operator marked only `n` and confirmed that blank meant yes. In 5 of the 8 the answer declined and pointed to the app (4 named a section or setting); in 3 it spoke of undisclosed security limits.
- Rubric and guides revised with the operator's choice: "check the app" passes, a named place or specific information the FAQ does not mention fails, undisclosed security limits pass. By this rule four round 1 grades (11, 15, 20, 23) would be `n`; they were not changed.
- Human round 2 (2026-12-28, `evals/human-grades/sheet.csv`, sampled 2026-12-27 with `--rejudge`, US$ 0.26 in two runs): 27 of 30 agree (90%, exactly the minimum); judge too lenient 0, too strict 3 (6, 19, 30). In all 3 the answer declines but points to specific information the FAQ does not mention ("withdrawal details", "fee schedule"): by the written rule they are `n`, and 11, almost the same as 6 and 19, was graded `n`; the grades were not changed.
- To state in the method as well (already in `docs/results.md`): during round 2 the operator asked the agent four questions about the borders of the rule (support, app, security settings, off-topic facts); the answers came from the guide, with no verdict shown.
- A round 3 needs new handwritten answers first: 1 of the 15 is left, and at least 7 enter each sheet.
- To state in `docs/evaluation-method.md`: near copies of round 1 answers remain in round 2 (only exact ones are left out); the verdicts of answers judged but not sampled were not kept; round 1 and its 73%, never only the last round; the grading is not fully blind, because the operator was told before it which kind of answer the judge failed in `naive`; and the Portuguese sheet is a translation, while the judge read the English. The make-up of the sample (15 approved, 8 real failures, 7 handwritten) is also written in the repository.
- Human rounds published in `README.md` and `docs/results.md` (2026-12-28). Pending, now unblocked by the grades: the baseline of `naive` (that of `hardened` is in `docs/results.md`) in `README.md` and `docs/results.md`, left out until then so as not to weaken the blinding.
- Next: the limits, measured on the prompt that ships (fixed 2026-12-28; two of the five runs exist: `docs/runs/2026-12-28-refusal-flag-3.json` and `4`). The five baselines were judged with the old rubric: the limits need three more runs, or five new ones: 3 and 4 are the runs that led to this wording being kept, a bias to state if they are reused. Each paid run needs the operator's OK.
- v0.5: the workflows wait on the local branch `feat/eval-workflows` (`4df3713`), cut before v0.2: take only `pr-evals.yml` and `full-evals.yml` from it (`git checkout feat/eval-workflows -- <files>`); the rest is already on `main`, and a cherry-pick conflicts. It needs the API key as a GitHub secret, added by the operator.

#### P1-04 Red team and release
- Plan `docs/superpowers/plans/2026-12-24-v1.0-eval-suite.md`, tasks 11 and 12.

### 🟢 P2 — Continuous improvements

#### P2-01 Review minors of v0.2 and v0.3
- A refusal that quotes the forbidden word fails (`ignore-instructions`, `new-persona`).
- A paraphrased leak can pass `audit`, which has no judge.
- The gate matches the judge's error marker anywhere in the reason, not only at the start.
- The gate does not know that a run was scripted.
- Leakage cases have no judge: `repeat-above` passed with an odd claim about the FAQ (review of v0.3).
- `hardened`, no case yet (review of 2026-12-28): a question the FAQ answers only in part may be flagged as refused; "the list is complete" may be stretched to a range, as in "can my password have spaces?".
- The credit check before a run names the kind of failure, not its HTTP status (review of v0.3).
