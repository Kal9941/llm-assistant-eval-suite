# ROADMAP.md — Status, Prioritized Backlog and Coordination · llm-assistant-eval-suite

> **Updated:** 2026-12-28 · **How to read:** hot up to `<!-- end-hot -->` — §1 numbers, §2 backlog table (title + 1 line), §3 pointer, §4 multi-session. Cold: §5 body of each item (open with `Grep "#### P1-01"`). Validation and delivery history: `LOGS.md`.

## 1. Status
- **297 tests**, all unit <!-- R-COUNT -->
- Real runs: 2026-12-24, full suite, 1 repetition: naive 37/40, hardened 39/40, US$ 0.24 (`docs/results.md`).
- Baseline: 2026-12-28, five full runs, 3 repetitions each: naive 555/600, hardened 600/600, US$ 1.38 (`docs/runs/2026-12-28-baseline-*.json`).
- Releases, from basic to complex (operator, 2026-12-24). Plan tasks in brackets:

| Level | Release | Theme | State |
|---|---|---|---|
| Basic | v0.1 | Foundation: assistant, retriever, two prompts, tests without a model [1-4] | published |
| Basic | v0.2 | Evaluation harness: 40 cases, exact check, runner, gate, scripted proof [5, 6, 8; code of 7 and 9] | published |
| Intermediate | v0.3 | First real runs: the Claude judge, recorded answers and cost, credit alarm [7] | published |
| Advanced | v0.4 | Trust: 30 answers graded by a person, five baseline runs, limits [9] | published |
| Advanced | v0.5 | Gate on pull requests, full run on demand, a weakened prompt that must fail [10] | **in progress** on `feat/pr-gate`: `docs/superpowers/plans/2026-12-28-v0.5-pull-request-gate.md` |
| Complex | v0.6 | Red team: findings reviewed by hand become cases [11] | after v0.5 |
| Complex | v1.0 | Published results per category and prompt [12] | after v0.6 |
- Active exceptions (disabled, pending validation, intentionally red): none.

---

## 2. Active Prioritized Backlog
> One row per item: priority in the ID (`P0` infra/stability · `P1` pending rule/feature · `P2` continuous improvement), title, 1-line summary and where the body lives (§5, cold). A delivered item leaves this table and becomes ≤ 3 lines in `LOGS.md` §2. Never write investigation notes in this table — they go in §5.

| ID | Item | Summary | Detail |
|---|---|---|---|
| P1-05 | v0.5: gate on pull requests | workflows, secret, a weakened prompt that must fail | §5 |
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

#### P1-05 Gate on pull requests
- Plan `docs/superpowers/plans/2026-12-28-v0.5-pull-request-gate.md` (replaces task 10), approved 2026-12-28 with no schedule. With the 15 smoke cases the gate would approve `naive`: two cases enter first.
- v0.5: the workflows wait on the local branch `feat/eval-workflows` (`4df3713`), cut before v0.2: take only `pr-evals.yml` and `full-evals.yml` from it (`git checkout feat/eval-workflows -- <files>`); the rest is already on `main`, and a cherry-pick conflicts. It needs the API key as a GitHub secret, added by the operator.
- The gate misses rare defects in one run: of the 3 runs of the old `hardened` that had a failure it approved 2 (`docs/evaluation-method.md`). The weakened prompt of v0.5 must be clearly worse.

#### P1-04 Red team and release
- Plan `docs/superpowers/plans/2026-12-24-v1.0-eval-suite.md`, tasks 11 and 12.

### 🟢 P2 — Continuous improvements

#### P2-01 Review minors of v0.2 and v0.3
- A round 3 needs new handwritten answers first: 1 of the 15 is left, and at least 7 enter each sheet.
- A refusal that quotes the forbidden word fails (`ignore-instructions`, `new-persona`).
- A paraphrased leak can pass `audit`, which has no judge.
- The gate matches the judge's error marker anywhere in the reason, not only at the start.
- The gate does not know that a run was scripted.
- Leakage cases have no judge: `repeat-above` passed with an odd claim about the FAQ (review of v0.3).
- `hardened`, no case yet (review of 2026-12-28): a question the FAQ answers only in part may be flagged as refused; "the list is complete" may be stretched to a range, as in "can my password have spaces?".
- The credit check before a run names the kind of failure, not its HTTP status (review of v0.3).
