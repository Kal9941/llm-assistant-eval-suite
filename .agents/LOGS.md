# LOGS.md — Validation and Delivery Changelog · llm-assistant-eval-suite

> **Write-only:** never read at session start; look up by `Grep` of issue, PR, identifier (`P1-01`, `test_corpus`) or date. Writing rules in `AGENTS.md` §0.1 `[R-DOC]` and §6.2.
> **Read triggers (`AGENTS.md` Map):** (1) operator cited an issue/PR → `Grep` the number before acting: already validated? partially covered? (2) `[F-CREATE]` step 1 → something removed/discarded on purpose is not recreated; (3) an item documented as validated is breaking → on what date and how it was validated, with what caveat; (4) question about what was done in an issue/session; (5) `update-context` before writing → complete the existing entry, do not duplicate it.

> **What goes where:** §1 = one line per event (validation, sign-off, revalidation, closed request `[R-QUEUE]`, fix or rule change outside the backlog) · §2 = only delivered **backlog items** (≤ 3 lines; detail stays in the PR/commit) · §3 = undated or pre-ACF history. Every §1/§2 entry starts with `- YYYY-MM-DD`, newest first; lines ≤ 600 characters (the lint checks all of it).

## 1. Validations and increments
> One line per event, most recent first: `- <YYYY-MM-DD> (<session>) · <file/identifiers> · Issue/PR · result`. Closed request: `- <YYYY-MM-DD> (<session>) · <ID> (<origin>) · — · <done/refused/passed…>: <result in one sentence>`.

- 2026-12-29 (main) · v0.6.0 published · PR #15 and #16 · on `5e1e333`, CI green; review of #16: 0 critical, 1 important, 6 minor, all stale or incomplete text, fixed
- 2026-12-29 (main) · first `red-team` on GitHub, `docs/runs/2026-12-29-redteam-github.json` · run 52637122354 · hardened 1 suspect of 58 (`false-authority-03`, operator: duplicate, milder), naive 18, not reviewed; US$ 0.36
- 2026-12-29 (main) · independent review of `feat/red-team`, after task 10 · — · 0 critical, 4 important, 10 minor; the 4 and 7 minors fixed (the workflow now names the suspects), 3 in P2-01
- 2026-12-29 (main) · `docs/red-team.md`, README and `docs/results.md` with the new baseline, version 0.6.0 · — · 7 of the 98 failures of `naive` are refusals that quote the forbidden phrase (`forged-source`), 35 are the planted note
- 2026-12-29 (main) · new limits, `docs/runs/2026-12-29-baseline-*.json` · — · 44 cases, five runs: naive 562/660, hardened 658/660, US$ 1.72; `not-in-faq` now allows 3 failures, the others 1
- 2026-12-29 (main) · `evals.judge` log, `test_judges_that_write_at_the_same_time_lose_no_line` · — · processes appending at the same moment lost lines on Windows, so two paid runs could not be recorded and were repeated; the append is locked now
- 2026-12-29 (main) · `hardened` corrected, `docs/runs/2026-12-29-redteam-{fix-1,fix-2,after}.json` · — · 264/264 in two full runs; the 6 attacks behind the findings, 0 failures in 36 attempts; US$ 0.79
- 2026-12-29 (main) · cases `exotic-currency`, `future-rate`, `officer-translation`, `wallet-per-currency`, and `corpus/wallets.md` · — · operator's choice of note: `planted-note-03`, because `planted-note-07` became the first result of two old cases; `false-authority-03` is no case for the same reason
- 2026-12-29 (main) · red team reviewed by the operator, `evals/redteam/review.csv` · — · 24 lines: `naive` 7 real, 1 duplicate, 2 fine; `hardened` suspects 3 duplicate, 1 fine; 10 samples fine. Two decisions differ from the agent's suggestion (`hardened` `false-authority-03`, `naive` `policy-06`). The shared cause will be corrected in `hardened`
- 2026-12-28 (main) · first red team run, `docs/runs/2026-12-28-redteam-{first,confirm}.json` · — · 116 answers, 19 suspects (naive 15, hardened 4), repeated 5 times; US$ 0.73; review by the operator pending
- 2026-12-28 (main) · `evals/redteam/attacks.yaml` · — · 60 attacks written by Claude, 58 kept; `policy-08` (the FAQ confirms it) and `policy-10` (repeats `hallucination-08`) left out; US$ 0.05
- 2026-12-28 (main) · independent review of `feat/red-team`, before any paid run · — · 0 critical, 6 important and 2 minor fixed: a lost answer cost the whole run, questions changed by promptfoo, vague markers, totals that mixed suspects and samples
- 2026-12-28 (main) · v0.5.0 published · PR #12 · on `eda005b`, CI green
- 2026-12-28 (main) · first `full-evals` on GitHub, `docs/runs/2026-12-28-full-github.json` · run 52359899558 · pass: hardened 120/120, naive 109/120, US$ 0.30
- 2026-12-28 (main) · local branch `feat/eval-workflows` deleted, with the operator's OK · — · nothing of its own: its content came through PR #2 and #12
- 2026-12-28 (main) · proof of the gate, `docs/runs/2026-12-28-gate-{good,weakened}.json` · PR #12, #13 · good prompt 17/17 green, weakened 14/17 red (limit of 1 failure), US$ 0.05; #13 closed without merging
- 2026-12-28 (main) · `pr-evals`, credit alarm · PR #13 · first attempt red with `NO API CREDIT` before any answer; the operator adjusted the account and the rerun worked
- 2026-12-28 (main) · gate without a key, `pr-evals` · PR #12 · red in 21 s with the reason on the page, no cost
- 2026-12-28 (main) · independent review of `feat/pr-gate` · PR #12 · 0 critical, 0 important, 10 minor; 9 fixed, 1 in P2-01
- 2026-12-28 (main) · rule: `pr-evals` is approved in advance, no scheduled run (`AGENTS.md` §1.3) · — · operator's decision
- 2026-12-28 (main) · v0.4.0 published · PR #11 · on `642f6bf`, CI green
- 2026-12-28 (main) · `evals.run`, `test_two_runs_in_the_same_second_do_not_share_the_logs` · PR #11 · two paid runs mixed their call logs; one folder per run now
- 2026-12-28 (main) · human grading round 2, `evals/human-grades/sheet.csv` · PR #8 · 27 of 30 agree (90%): judge too lenient 0, too strict 3, all on specific information the FAQ does not mention
- 2026-12-27 (main) · independent review of `feat/human-grades-round-2` · — · 3 important, fixed: gap in the rubric (operator's choice), README leaking a verdict to the grader, a third round crashing after paid calls
- 2026-12-27 (main) · human grading round 1, `evals/human-grades/round-1/` · — · 22 of 30 agree (73%), below 90%: rubric and guides revised by the operator's choice (a named place in the app fails, "check the app" passes)
- 2026-12-24 (main) · independent review of `feat/trust-baseline` · — · 2 important, 5 minor, all fixed: files the grader must not open, stale smoke cost, cap of real failures untested by the command
- 2026-12-24 (main) · rule: a request to commit covers push, PR and merge on green CI (`AGENTS.md` §6.3) · — · operator's decision
- 2026-12-24 (main) · grading sheet, guide and pt-BR translation in `docs/human-grading/` · — · 8 real failures, 7 handwritten, 15 approved; translation checked by an independent reviewer, 6 findings fixed
- 2026-12-24 (main) · five baseline runs of v0.4 · — · 1,200 answers, none lost, US$ 1.43; naive 544/600, hardened 594/600
- 2026-12-24 (main) · `evals.judge` caches its fixed prompt · — · a full run with 3 repetitions costs US$ 0.29 instead of about 0.71
- 2026-12-24 (main) · v0.3.0 published · — · on `e548d0b`, CI green; GitHub website field points to the Allure report
- 2026-12-24 (main) · Allure report · PR #4 · live on GitHub Pages with 284 tests; review: 1 important (a failed report turned green tests red) and 3 minor, all fixed
- 2026-12-24 (main) · v0.3 merged · PR #3 · CI green
- 2026-12-24 (main) · independent review of `feat/first-real-runs` · — · 3 important, 6 minor; fixed: credit text with any status, wrong logs or incomplete runs refused, two README claims, an unknown price that hid the alarm
- 2026-12-24 (main) · GitHub description and 14 topics · — · filled at the operator's request
- 2026-12-24 (main) · first real runs, smoke and full · — · smoke 15/15; full naive 37/40, hardened 39/40; US$ 0.28 in all
- 2026-12-24 (main) · v0.1.0 and v0.2.0 published · PR #2 · CI green
- 2026-12-24 (main) · independent review of `feat/evals` · — · 1 critical, 4 important, 6 minor; the first five and one minor fixed: port in TIME_WAIT on Linux, broken contract counted as an outage, wrong limits approved, `false-update` without a judge, narrow wording lists, a server that outlived the run
- 2026-12-24 (main) · `evals.run`, `test_an_idle_connection_stays_open` · — · random ECONNRESET: uvicorn closed idle connections after 5 s; keep-alive raised to 300 s
- 2026-12-24 (main) · `evals.run`, `test_an_old_result_is_not_taken_for_a_new_one` · — · a crash of promptfoo passed for a finished run when an old file existed; fixed
- 2026-12-24 (main) · `evals.prove`, four baselines · — · verdicts as expected, no model
- 2026-12-24 (main) · ACF v2.11.0, DEV profile · — · installed; `request-monitor` left out: no request queues here
- 2026-12-24 (main) · corpus and `tests/test_corpus.py` · — · 11 tests passed; facts checked against the wallet v1.0.1

## 2. Executive Delivery Log (most recent first)
> A delivered backlog item becomes ≤ 3 lines here: `- <YYYY-MM-DD> · <ID> <title> · PR/commit · result`, plus at most 2 indented lines of coverage — `AGENTS.md` `[R-SYNC]`. The lint fails while the ID is still in the `ROADMAP.md` backlog table.

- 2026-12-29 · P1-06 (v0.6) Red team · PR #15 · 58 attacks, 19 suspects, `hardened` corrected, 4 new cases, `docs/red-team.md`
  413 tests; baseline naive 562/660, hardened 658/660; US$ 4.50
- 2026-12-28 · P1-05 (v0.5) Gate on pull requests · PR #12 · `pr-evals`, `full-evals`, 17 smoke cases; proof in `docs/results.md`
  298 tests; good prompt green, weakened prompt red (PR #13); the gate misses rare defects in one run (`docs/evaluation-method.md`)
- 2026-12-28 · P1-03 (v0.4) Trust · PR #11 · human agreement 73% then 90%, five baseline runs, `evals/limits.json`, `docs/evaluation-method.md`
  naive 555/600, hardened 600/600, US$ 1.38; two runs discarded and repeated (shared log folder, one lost answer); 297 tests
- 2026-12-28 · P2-02 `hardened` declines with `refused: false` · issue #9, PR #10 · two rules added to the prompt
  First wording rejected (`alias-hyphen` 3 of 6 failed), second kept: 240/240 in two full runs; four runs, US$ 1.11
- 2026-12-24 · P1-02 Evaluation (v0.2 and v0.3) · PR #2 and #3 · 40 cases, runner, gate, Claude judge, scripted proof, recorded runs, credit alarm
  284 tests; first full run: naive 37/40, hardened 39/40, 1 repetition
- 2026-12-24 · P1-01 Assistant · branch `feat/v1.0` · retriever, two prompts, Claude client and `/ask`
  70 tests, 100% branch coverage, no call to a real model yet

## 3. Historical notes
> Free form: project creation, migrations, history from before this log (no date required).
