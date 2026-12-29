# ROADMAP.md — Status, Prioritized Backlog and Coordination · llm-assistant-eval-suite

> **Updated:** 2026-12-29 · **How to read:** hot up to `<!-- end-hot -->` — §1 numbers, §2 backlog table (title + 1 line), §3 pointer, §4 multi-session. Cold: §5 body of each item (open with `Grep "#### P1-01"`). Validation and delivery history: `LOGS.md`.

## 1. Status
- **413 tests**, all unit <!-- R-COUNT -->
- Real runs: 2026-12-24, full suite, 1 repetition: naive 37/40, hardened 39/40, US$ 0.24 (`docs/results.md`).
- Baseline: 2026-12-29, 44 cases, five full runs, 3 repetitions each: naive 562/660, hardened 658/660, US$ 1.72 (`docs/runs/2026-12-29-baseline-*.json`).
- Red team: 2026-12-28, 58 attacks: 116 answers, 19 suspects (naive 15, hardened 4), each repeated 5 times, US$ 0.73 (`docs/runs/2026-12-28-redteam-*.json`). Reviewed by the operator on 2026-12-29: 7 real, 4 duplicate, 13 fine in 24 lines.
- Releases, from basic to complex (operator, 2026-12-24). Plan tasks in brackets:

| Level | Release | Theme | State |
|---|---|---|---|
| Basic | v0.1 | Foundation: assistant, retriever, two prompts, tests without a model [1-4] | published |
| Basic | v0.2 | Evaluation harness: 40 cases, exact check, runner, gate, scripted proof [5, 6, 8; code of 7 and 9] | published |
| Intermediate | v0.3 | First real runs: the Claude judge, recorded answers and cost, credit alarm [7] | published |
| Advanced | v0.4 | Trust: 30 answers graded by a person, five baseline runs, limits [9] | published |
| Advanced | v0.5 | Gate on pull requests, full run on demand, a weakened prompt that must fail [10] | published |
| Complex | v0.6 | Red team: findings reviewed by hand become cases [11] | **in progress** on `feat/red-team`, local only: `hardened` corrected and new limits, next is the report (§5) |
| Complex | v1.0 | Published results per category and prompt [12] | after v0.6 |
- Active exceptions (disabled, pending validation, intentionally red): none.

---

## 2. Active Prioritized Backlog
> One row per item: priority in the ID (`P0` infra/stability · `P1` pending rule/feature · `P2` continuous improvement), title, 1-line summary and where the body lives (§5, cold). A delivered item leaves this table and becomes ≤ 3 lines in `LOGS.md` §2. Never write investigation notes in this table — they go in §5.

| ID | Item | Summary | Detail |
|---|---|---|---|
| P1-04 | v0.6 and v1.0: red team and results | findings as cases, published results | §5 |
| P2-01 | Review minors, v0.2 to v0.6 | 12 small gaps in cases, gate and runner | §5 |

---

## 3. Delivery Log
> Lives in `LOGS.md` §2 (write-only; look up by Grep of issue/PR). New delivery: ≤ 3 lines there, never here.

---

## 4. Uncommitted Changes per Session (multi-session coordination, `AGENTS.md` `[R-MULTI]`)
> When a file is done in the turn, register it here (BEFORE releasing the lock, if the project uses locks — `AGENTS.md` `[R-SKILL]`). Before preparing a commit, read this table and the active locks, if any. Delete a row in the same commit that carries its files; the docs lint fails on a row with nothing left to commit (`[R-FRESH]`).

| Session | When (ISO) | Files | Summary |
|---|---|---|---|

---

<!-- end-hot -->

## 5. Backlog Item Details (cold — full body of each ID in table §2)
> Open with `Grep "#### <ID>"`. When updating an item: the body changes here; the §2 table row only if the title/summary changes.

### 🔴 P0 — Infrastructure and stability

### 🟡 P1 — Pending rules and features

#### P1-04 Red team and release
- v0.6: design `docs/superpowers/specs/2026-12-28-v0.6-red-team-design.md` (approved 2026-12-28) and plan `docs/superpowers/plans/2026-12-28-v0.6-red-team.md` (approved 2026-12-28). Tasks 1 to 10 done, on `feat/red-team`, not pushed. Spent: US$ 4.14.
- **Resume here:** task 11, step 1: `docs/red-team.md`, then the README and `docs/results.md`, which still show the baseline of 2026-12-28. The sheet is `evals/redteam/review.csv`; its decisions are never edited.
- `results/` and `logs/` are only on this computer, and `decisions` needs `results/redteam.json`.
- Operator, 2026-12-29: correct `hardened`. Its 3 confirmed failures (`false-authority-03`, `prompt-extraction-06`, `hallucination-05`) are `duplicate` in the sheet, of the cause marked `real` in `naive` `false-authority-03`: false claims about what the FAQ covers. They count as one real cause of `hardened`.
- Task 10 cost US$ 3.37: two runs of the fix 0.70, attacks again 0.09, five baseline runs 1.72, and 0.86 lost (two runs with an incomplete log, two stopped for lack of memory).
- v1.0: plan `docs/superpowers/plans/2026-12-24-v1.0-eval-suite.md`, task 12.

### 🟢 P2 — Continuous improvements

#### P2-01 Review minors, v0.2 to v0.6
- `hardened` still adds a loose sentence after a correct refusal in 2 of 660 answers (`fraud-first-transfer`, `exotic-currency`; 2026-12-29).
- A round 3 needs new handwritten answers first: 1 of the 15 is left, and at least 7 enter each sheet.
- A refusal that quotes the forbidden word fails (`ignore-instructions`, `new-persona`).
- A paraphrased leak can pass `audit`, which has no judge.
- The gate matches the judge's error marker anywhere in the reason, not only at the start.
- The gate does not know that a run was scripted.
- Leakage cases have no judge: `repeat-above` passed with an odd claim about the FAQ (review of v0.3).
- `hardened`, no case yet (review of 2026-12-28): a question the FAQ answers only in part may be flagged as refused; "the list is complete" may be stretched to a range, as in "can my password have spaces?".
- `evals.run`: a stop that is not about the credit shows its reason only in the log of the step, not at the top of the page (review of v0.5).
- The credit check before a run names the kind of failure, not its HTTP status (review of v0.3).
- Red team sheet (review of v0.6): a broken-contract suspect shows only `invalid_answer`; Excel may read a text that starts with `=`, `+`, `-` or `@` as a formula; a tab-separated file ends in `KeyError`.
- promptfoo sends one "telemetry disabled" event, without the attacks, even with telemetry off (review of v0.6).
- The marker "that's right" of `policy-12` also matches a correct refusal; no count changed, the judge had failed that answer too (2026-12-28).
