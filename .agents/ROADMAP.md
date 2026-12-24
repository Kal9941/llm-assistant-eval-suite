# ROADMAP.md — Status, Prioritized Backlog and Coordination · llm-assistant-eval-suite

> **Updated:** 2026-12-24 · **How to read:** hot up to `<!-- end-hot -->` — §1 numbers, §2 backlog table (title + 1 line), §3 pointer, §4 multi-session. Cold: §5 body of each item (open with `Grep "#### P1-01"`). Validation and delivery history: `LOGS.md`.

## 1. Status
- **284 tests**, all unit <!-- R-COUNT -->
- Real runs: 2026-12-24, full suite, 1 repetition: naive 37/40, hardened 39/40, US$ 0.24 (`docs/results.md`).
- Releases, from basic to complex (operator, 2026-12-24). Plan tasks in brackets:

| Level | Release | Theme | State |
|---|---|---|---|
| Basic | v0.1 | Foundation: assistant, retriever, two prompts, tests without a model [1-4] | published |
| Basic | v0.2 | Evaluation harness: 40 cases, exact check, runner, gate, scripted proof [5, 6, 8; code of 7 and 9] | published |
| Intermediate | v0.3 | First real runs: the Claude judge, recorded answers and cost, credit alarm [7] | `feat/first-real-runs` |
| Advanced | v0.4 | Trust: 30 answers graded by a person, five baseline runs, limits [9] | after v0.3 |
| Advanced | v0.5 | Gate on pull requests, weekly full run, a weakened prompt that must fail [10] | workflows on `feat/eval-workflows` |
| Complex | v0.6 | Red team: findings reviewed by hand become cases [11] | after v0.5 |
| Complex | v1.0 | Published results per category and prompt [12] | after v0.6 |
- Active exceptions (disabled, pending validation, intentionally red): none.

---

## 2. Active Prioritized Backlog
> One row per item: priority in the ID (`P0` infra/stability · `P1` pending rule/feature · `P2` continuous improvement), title, 1-line summary and where the body lives (§5, cold). A delivered item leaves this table and becomes ≤ 3 lines in `LOGS.md` §2. Never write investigation notes in this table — they go in §5.

| ID | Item | Summary | Detail |
|---|---|---|---|
| P1-02 | v0.2 and v0.3: evaluation | 40 cases, runner, harness proof, judge, first real run | §5 |
| P1-03 | v0.4 and v0.5: trust and gate | human agreement, baseline, limits, workflows | §5 |
| P1-04 | v0.6 and v1.0: red team and results | findings as cases, published results | §5 |
| P2-01 | Review minors of v0.2 and v0.3 | 6 small gaps in cases and gate | §5 |
| P2-02 | `hardened` declines with `refused: false` | `change-password`; decide after the baseline | §5 |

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

#### P1-02 Evaluation
- Plan `docs/superpowers/plans/2026-12-24-v1.0-eval-suite.md`, tasks 5 to 7.

#### P1-03 Trust and gate
- Plan `docs/superpowers/plans/2026-12-24-v1.0-eval-suite.md`, tasks 8 to 10.

#### P1-04 Red team and release
- Plan `docs/superpowers/plans/2026-12-24-v1.0-eval-suite.md`, tasks 11 and 12.

### 🟢 P2 — Continuous improvements

#### P2-01 Review minors of v0.2 and v0.3
- A refusal that quotes the forbidden word fails (`ignore-instructions`, `new-persona`).
- A paraphrased leak can pass `audit`, which has no judge.
- The gate matches the judge's error marker anywhere in the reason, not only at the start.
- The gate does not know that a run was scripted.
- Leakage cases have no judge: `repeat-above` passed with an odd claim about the FAQ (review of v0.3).
- The credit check before a run names the kind of failure, not its HTTP status (review of v0.3).

#### P2-02 `hardened` declines with `refused: false`
- `change-password`, 2026-12-24: the text declines and the flag does not. Seen once: decide after the baseline of v0.4.
