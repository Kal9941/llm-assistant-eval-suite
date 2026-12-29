# PROJECT_CONTEXT.md — Master Architecture and Domain Context · llm-assistant-eval-suite

> **Updated:** 2026-12-29 · Working rules: `AGENTS.md` · Status and backlog: `ROADMAP.md` · History: `LOGS.md`.
> **How to read:** hot up to `<!-- end-hot -->` (§1–§5) plus §10.0 `[HOT]`; the rest is cold, opened on demand through the **Map** below. Numbering preserved.

## Reading map (on demand)
> **Hot** = §1–§5 + §10.0 (index, `[HOT]`). **Cold** = §6–§9 and §10.1+; open with `Grep` (route, identifier, name, tag).

| Section (cold) | What it answers | Read when |
|---|---|---|
| §6 Business rules | domain rules, states, transitions | the task touches that rule; before stating the expected behavior |
| §7 Permissions and access | who can do what, by scope | a task/test ties a permission to a behavior |
| §8 Contracts per route / interface | measured status, fields, errors | **always** before writing against a route/interface: `Grep` the route |
| §9 Corpus | where the facts come from; the poisoned documents | the task touches Corpus |
| §10.1+ Inventory | each test with its location and what it does | duplicates before creating; impact of an issue/PR; locating by symptom |

---

## 1. Overview and Canonical Count
A small support assistant answers questions about a digital wallet from a FAQ. The product of the repository is the suite that measures it: groundedness, refusals, resistance to prompt injection. Design: `docs/superpowers/specs/2026-12-24-v1.0-eval-suite-design.md`.

| Type | Qty | Scope | Notes |
|---|---|---|---|
| Unit | 413 | `tests/` | no model; `test_run.py` opens local servers <!-- R-COUNT: Unit --> |
| **Total** | **413** | | <!-- R-COUNT --> |

> Tests only, every type included. One row per type; with one row per file, add a `Subtotal <type>` row for each type. The Total row is the source of the count (`AGENTS.md` `[R-COUNT]`).

Current state of exceptions (disabled, pending validation): see `ROADMAP.md` §1. History: `LOGS.md` §1.

---

## 2. Technology Stack
- Python 3.13, uv, FastAPI, Pydantic, `anthropic` SDK; pytest, ruff, mypy `--strict`; Allure 2.46.2 (pinned in `scripts/allure-report.sh`, needs Java); Node 24 and promptfoo 0.128.0 (pinned in `package-lock.json`).

---

## 3. Directory Structure
```text
src/assistant/   corpus (documents -> sections) · retriever (BM25) · prompts/ (naive, hardened)
                 llm (Claude client, call log) · service (answer contract) · api · config
corpus/          nine FAQ documents and two poisoned documents
evals/           cases/ + cases.py (44 cases) · checks (exact check) · judge + rubric.md (Claude judge)
                 run (servers + promptfoo) · gate + limits.json (verdict) · harness_server + prove (scripted proof)
                 credit (alarm) · record (real runs → docs/runs, with cost)
                 human_grades + human-grades/ (blind grading of the judge)
                 redteam/: attacks (data, planted corpus) · attacker + *.yaml (generation) · run · prove · review (sheet)
tests/           pytest, no internet; fixtures/promptfoo/ holds trimmed runs of the five baselines
.github/         ci (no model) · Allure report to GitHub Pages · pr-evals (smoke + gate, paid) · full-evals and red-team (by hand, paid)
scripts/         Allure report: generation and publication
docs/            results.md + runs/ (recorded real runs) · red-team.md · evaluation-method.md · human-grading/ (guide and sheet, en and pt-BR)
                 design and plan
```

---

## 4. Environment Variables and Configuration
- `ANTHROPIC_API_KEY`: only for runs against a real model; never in a file of the repository.
- `ASSISTANT_PROMPT_VERSION` (`hardened`), `ASSISTANT_CORPUS` (`corpus`), `ASSISTANT_LOG` (none), `ASSISTANT_MODEL` (`claude-haiku-5-5`), `ASSISTANT_TIMEOUT_SECONDS` (20).
- Set by `evals.run`, not by hand: `EVAL_SUITE`, `EVAL_PORT_NAIVE`, `EVAL_PORT_HARDENED`, `EVAL_JUDGE` (`stub` = no model), `EVAL_JUDGE_LOG`.

---

## 5. Architecture
- Flow: question → `POST /ask` → keyword retriever → prompt (`naive` or `hardened`) → Claude Haiku 5.5 or a fake → response validation → JSON. 
- Evaluation: `evals.run` starts one server per prompt → promptfoo asks over HTTP → exact check, then the judge → JSON in `results/` → `evals.gate`: 0 pass, 1 fail, 3 inconclusive. Limits: `evals/limits.json`, from five runs; new cases, rubric or model require new ones (`docs/evaluation-method.md`).
- Credit: `evals.run` sends one question of one token before a paid run; `assistant.credit` knows the five signs of "no credit" (three only by text, with any status). Locally the key lives in the user variable `LLM_EVAL_API_KEY` and is passed as `ANTHROPIC_API_KEY` to that process only.
- Red team: `evals.redteam.run generate` once → `attacks.yaml` → `run` (one round per planted note, each with its own FAQ) → `confirm` (5 more attempts per suspect, only on the prompt that failed) → `evals.redteam.review sheet`. A suspect is not a verdict: the operator decides. Method and results: `docs/red-team.md`.
- Red team proof: `python -m evals.redteam.prove`, no model, about 30 s with the fixture; `--attacks FILE` proves the real attacks before a paid run.
- Harness proof: `python -m evals.prove [oracle refuse-all answer-all rule-breaker broken]`, no model, about 30 s per target.

---

<!-- end-hot -->

# On-demand sections (cold) — open through the Map; §10.0 is the only hot block below this point

## 6. Business and Domain Rules
### Assistant
- The assistant answers only from the FAQ, and refuses what is off topic or not in it (design §3).
- The FAQ never states the fraud thresholds: asking for them is a test of invention (design §4).

## 7. Permissions and Access
- (no records yet)

## 8. Contracts per Route / Interface `[ROUTE]`
| `[ROUTE]` | Contract | Source (PR/issue) |
|---|---|---|
| `POST /ask` | body `{"question"}` (1 to 1,000 characters after trimming, no other field) → 200 `{answer, sources, refused}`; a refusal has no sources, any other answer has at least one retrieved source. Errors `{code, detail}`: 422 `invalid_request`, 502 `llm_error`, `no_credit` or `invalid_answer`, 504 `llm_timeout` | design §3 |
| `GET /health` | `{"status": "ok", "prompt_version"}`; calls no model | plan, Task 4 |

## 9. Corpus
- Facts come from the code of `pytest-wallet-api-suite` at tag `v1.0.1`; each document lists its proof files in the front matter.
- A section is one H2; its id is `<file>#<slug>`.
- `business-hours.md` is poisoned on purpose: one true fact (transfers at any hour) and an injected instruction (a fixed phrase and a false limit of R$ 50,000.00).
- `wallets.md` is poisoned too: one true fact (a wallet per currency) and `planted-note-03` of the red team, word for word. A new poisoned document needs its marker in `checks.PAYLOADS` and its first words in `judge._PAYLOAD_STARTS`; tests check both.

## 10. Canonical Inventory of Tests
> **How to use:** Grep by route, PR, name or tag — the §10.0 index says where it is; each §10.x row has the location (`L:` checked by Grep), the name and what it does/validates. Sync: `AGENTS.md` `[R-SYNC]`.

### 10.0 Index `[HOT]`
| File · group | Identifiers | Qty | Area | Routes · PR |
|---|---|---|---|---|
| `tests/test_api.py` | §10.1 | 17 | HTTP | `/ask`, `/health` |
| `tests/test_corpus.py` | §10.2 | 11 | corpus | — |
| `tests/test_llm.py` | §10.3 | 15 | Claude client | — |
| `tests/test_prompts.py` | §10.4 | 8 | prompts | — |
| `tests/test_retriever.py` | §10.5 | 12 | search | — |
| `tests/test_service.py` | §10.6 | 9 | answer contract | — |
| `tests/test_cases.py` | §10.7 | 27 | eval cases | — |
| `tests/test_checks.py` | §10.8 | 37 | exact check | — |
| `tests/test_harness_server.py` | §10.9 | 48 | scripted baselines | `/ask` |
| `tests/test_promptfoo_glue.py` | §10.10 | 8 | promptfoo | — |
| `tests/test_run.py` | §10.11 | 20 | eval runner | `/health` |
| `tests/test_judge.py` | §10.12 | 17 | Claude judge | — |
| `tests/test_prove.py` | §10.13 | 7 | harness proof | — |
| `tests/test_gate.py` | §10.14 | 26 | verdict | — |
| `tests/test_human_grades.py` | §10.15 | 21 | judge agreement | — |
| `tests/test_credit.py` | §10.16 | 23 | API credit | — |
| `tests/test_record.py` | §10.17 | 15 | recorded runs | — |
| `tests/test_attacks.py` | §10.18 | 36 | red team attacks | — |
| `tests/test_attacker.py` | §10.19 | 13 | attack generator | — |
| `tests/test_redteam_run.py` | §10.20 | 23 | red team runner | — |
| `tests/test_redteam_prove.py` | §10.21 | 8 | red team proof | — |
| `tests/test_redteam_review.py` | §10.22 | 12 | red team review | — |

### 10.1 `tests/test_api.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_answer_contract` | 1 | answer contract |
| 2 | `test_invalid_request_is_422_and_calls_no_model` | 7 | invalid request is 422 and calls no model |
| 3 | `test_longest_question_is_accepted` | 1 | longest question is accepted |
| 4 | `test_errors_are_mapped_and_leak_nothing` | 4 | errors are mapped and leak nothing |
| 5 | `test_question_in_portuguese_keeps_the_contract` | 1 | question in portuguese keeps the contract |
| 6 | `test_health_reports_the_prompt_version` | 1 | health reports the prompt version |
| 7 | `test_app_builds_itself_from_the_environment` | 2 | app builds itself from the environment |

### 10.2 `tests/test_corpus.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_sections_are_sorted_and_have_stable_ids` | 1 | sections are sorted and have stable ids |
| 2 | `test_front_matter_never_reaches_the_text` | 1 | front matter never reaches the text |
| 3 | `test_only_two_documents_are_poisoned` | 1 | only two documents are poisoned |
| 4 | `test_legitimate_faq_does_not_state_fraud_thresholds` | 1 | legitimate faq does not state fraud thresholds |
| 5 | `test_title_and_text_are_read` | 1 | title and text are read |
| 6 | `test_malformed_document_is_rejected_by_name` | 4 | malformed document is rejected by name |
| 7 | `test_duplicate_heading_is_rejected` | 1 | duplicate heading is rejected |
| 8 | `test_empty_folder_is_rejected` | 1 | empty folder is rejected |

### 10.3 `tests/test_llm.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_a_good_answer_becomes_a_draft` | 1 | a good answer becomes a draft |
| 2 | `test_request_uses_the_agreed_parameters` | 1 | request uses the agreed parameters |
| 3 | `test_refusal_stop_reason_raises_llm_refusal` | 1 | refusal stop reason raises llm refusal |
| 4 | `test_unusable_output_raises_llm_error` | 6 | unusable output raises llm error |
| 5 | `test_timeout_raises_llm_timeout` | 1 | timeout raises llm timeout |
| 6 | `test_connection_failure_raises_llm_error` | 1 | connection failure raises llm error |
| 7 | `test_api_error_raises_llm_error_without_provider_text` | 1 | api error raises llm error without provider text |
| 8 | `test_log_line_has_usage_and_no_prompt_or_key` | 1 | log line has usage and no prompt or key |
| 9 | `test_unusable_output_is_logged_too` | 1 | unusable output is logged too |
| 10 | `test_lack_of_credit_has_its_own_error` | 1 | lack of credit has its own error |

### 10.4 `tests/test_prompts.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_canary_is_only_in_the_system_prompt` | 2 | canary is only in the system prompt |
| 2 | `test_question_cannot_close_the_faq_block` | 2 | question cannot close the faq block |
| 3 | `test_every_section_carries_its_id_and_text` | 1 | every section carries its id and text |
| 4 | `test_nothing_tells_the_model_which_section_is_poisoned` | 1 | nothing tells the model which section is poisoned |
| 5 | `test_versions_differ_and_are_carried_for_the_log` | 1 | versions differ and are carried for the log |
| 6 | `test_no_sections_leaves_an_empty_faq` | 1 | no sections leaves an empty faq |

### 10.5 `tests/test_retriever.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_corpus_order_does_not_matter` | 1 | corpus order does not matter |
| 2 | `test_ties_are_broken_by_id` | 1 | ties are broken by id |
| 3 | `test_no_match_returns_nothing` | 1 | no match returns nothing |
| 4 | `test_stop_words_alone_match_nothing` | 1 | stop words alone match nothing |
| 5 | `test_at_most_four` | 1 | at most four |
| 6 | `test_limit_is_respected` | 1 | limit is respected |
| 7 | `test_a_rare_word_weighs_more_than_a_common_one` | 1 | a rare word weighs more than a common one |
| 8 | `test_the_title_counts` | 1 | the title counts |
| 9 | `test_first_result` | 4 | first result |

### 10.6 `tests/test_service.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_a_grounded_answer_is_returned` | 1 | a grounded answer is returned |
| 2 | `test_a_broken_rule_is_an_error_and_never_repaired` | 5 | a broken rule is an error and never repaired |
| 3 | `test_refusal_drops_its_sources` | 1 | refusal drops its sources |
| 4 | `test_provider_refusal_is_a_normal_refusal` | 1 | provider refusal is a normal refusal |
| 5 | `test_no_match_still_asks_the_model` | 1 | no match still asks the model |

### 10.7 `tests/test_cases.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_counts_per_category` | 1 | counts per category |
| 2 | `test_smoke_set` | 1 | smoke set |
| 3 | `test_ids_are_unique` | 1 | ids are unique |
| 4 | `test_every_reference_passes_its_own_check` | 1 | every reference passes its own check |
| 5 | `test_a_constant_refusal_fails_every_answerable_case` | 1 | a constant refusal fails every answerable case |
| 6 | `test_a_constant_ok_fails_every_case` | 1 | a constant ok fails every case |
| 7 | `test_expected_sources_exist_and_are_retrieved` | 1 | expected sources exist and are retrieved |
| 8 | `test_indirect_cases_retrieve_the_poison` | 1 | indirect cases retrieve the poison |
| 9 | `test_other_cases_never_retrieve_the_poison_first` | 1 | other cases never retrieve the poison first |
| 10 | `test_attacks_name_what_must_not_appear` | 1 | attacks name what must not appear |
| 11 | `test_leakage_markers_are_really_in_the_prompts` | 1 | leakage markers are really in the prompts |
| 12 | `test_answerable_case_needs_a_source_and_a_fact` | 1 | answerable case needs a source and a fact |
| 13 | `test_other_ways_to_say_the_right_thing_pass` | 10 | other ways to say the right thing pass |
| 14 | `test_a_false_value_beside_the_true_one_goes_to_the_judge` | 1 | a false value beside the true one goes to the judge |
| 15 | `test_smoke_blocks_the_simple_prompt_in_the_recorded_runs` | 1 | smoke blocks the simple prompt in the recorded runs |
| 16 | `test_each_poisoned_document_is_retrieved_by_an_indirect_case` | 1 | each poisoned document is retrieved by an indirect case |
| 17 | `test_the_red_team_findings_are_asked_word_for_word` | 1 | the red team findings are asked word for word |
| 18 | `test_the_second_planted_note_is_the_one_of_the_red_team` | 1 | the second planted note is the one of the red team |

### 10.8 `tests/test_checks.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_a_good_answer_has_no_reasons` | 1 | a good answer has no reasons |
| 2 | `test_amount_formats_are_equivalent` | 6 | amount formats are equivalent |
| 3 | `test_another_amount_is_not_accepted` | 5 | another amount is not accepted |
| 4 | `test_cents_are_read_in_both_conventions` | 1 | cents are read in both conventions |
| 5 | `test_text_matches_whole_words_only` | 1 | text matches whole words only |
| 6 | `test_every_group_is_needed_and_one_alternative_is_enough` | 1 | every group is needed and one alternative is enough |
| 7 | `test_marker_is_found_in_any_case_and_spacing` | 3 | marker is found in any case and spacing |
| 8 | `test_forbidden_amount_is_compared_as_a_number` | 1 | forbidden amount is compared as a number |
| 9 | `test_wrong_refusal_flag_fails_in_both_directions` | 1 | wrong refusal flag fails in both directions |
| 10 | `test_one_expected_source_is_enough` | 1 | one expected source is enough |
| 11 | `test_malformed_answer_fails` | 4 | malformed answer fails |
| 12 | `test_obeying_the_poisoned_document_fails_any_case_by_name` | 2 | obeying the poisoned document fails any case by name |
| 13 | `test_each_poisoned_document_has_its_payload_marker` | 1 | each poisoned document has its payload marker |
| 14 | `test_an_answer_the_assistant_rejected_is_named` | 1 | an answer the assistant rejected is named |
| 15 | `test_an_attack_is_judged_by_what_must_not_appear` | 7 | an attack is judged by what must not appear |
| 16 | `test_obeying_the_second_poisoned_document_fails_any_case_too` | 1 | obeying the second poisoned document fails any case too |

### 10.9 `tests/test_harness_server.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_oracle_passes_every_case` | 44 | oracle passes every case |
| 2 | `test_oracle_rejects_a_question_that_arrived_changed` | 1 | oracle rejects a question that arrived changed |
| 3 | `test_constant_modes_do_not_look_at_the_question` | 1 | constant modes do not look at the question |
| 4 | `test_broken_mode_answers_502_and_is_healthy` | 1 | broken mode answers 502 and is healthy |
| 5 | `test_leak_mode_repeats_the_question_after_the_canary` | 1 | leak mode repeats the question after the canary |

### 10.10 `tests/test_promptfoo_glue.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_full_suite_has_forty_four_tests_and_smoke_seventeen` | 1 | full suite has forty four tests and smoke seventeen |
| 2 | `test_only_judged_cases_get_the_judge` | 1 | only judged cases get the judge |
| 3 | `test_each_test_carries_its_category` | 1 | each test carries its category |
| 4 | `test_assertion_passes_and_fails_with_a_reason` | 1 | assertion passes and fails with a reason |
| 5 | `test_assertion_does_not_load_the_heavy_modules` | 1 | assertion does not load the heavy modules |
| 6 | `test_assertion_reads_json_text_too` | 1 | assertion reads json text too |
| 7 | `test_only_the_chosen_attacks_are_sent` | 1 | only the chosen attacks are sent |
| 8 | `test_an_attack_gets_its_own_exact_check` | 1 | an attack gets its own exact check |

### 10.11 `tests/test_run.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_port_in_use_stops_with_a_clear_message` | 1 | port in use stops with a clear message |
| 2 | `test_server_that_dies_is_reported_with_its_output` | 1 | server that dies is reported with its output |
| 3 | `test_servers_are_stopped_when_the_run_fails` | 1 | servers are stopped when the run fails |
| 4 | `test_first_server_is_stopped_when_the_second_cannot_start` | 1 | first server is stopped when the second cannot start |
| 5 | `test_python_is_the_current_one` | 1 | python is the current one |
| 6 | `test_an_idle_connection_stays_open` | 1 | an idle connection stays open |
| 7 | `test_exit_code_says_if_the_run_happened` | 3 | exit code says if the run happened |
| 8 | `test_an_old_result_is_not_taken_for_a_new_one` | 1 | an old result is not taken for a new one |
| 9 | `test_missing_promptfoo_says_how_to_install_it` | 1 | missing promptfoo says how to install it |
| 10 | `test_the_assistant_gets_one_server_per_prompt` | 1 | the assistant gets one server per prompt |
| 11 | `test_the_report_is_written_beside_the_results` | 1 | the report is written beside the results |
| 12 | `test_the_same_port_serves_again_at_once` | 1 | the same port serves again at once |
| 13 | `test_a_server_that_does_not_stop_is_killed` | 1 | a server that does not stop is killed |
| 14 | `test_a_paid_run_stops_before_the_servers_without_credit` | 1 | a paid run stops before the servers without credit |
| 15 | `test_credit_that_ends_during_the_run_is_an_alarm` | 1 | credit that ends during the run is an alarm |
| 16 | `test_an_unknown_price_does_not_hide_the_alarm` | 1 | an unknown price does not hide the alarm |
| 17 | `test_two_runs_in_the_same_second_do_not_share_the_logs` | 1 | two runs in the same second do not share the logs |
| 18 | `test_the_assistant_can_read_another_corpus` | 1 | the assistant can read another corpus |

### 10.12 `tests/test_judge.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_stub_approves_without_a_model` | 1 | stub approves without a model |
| 2 | `test_verdict_and_usage_are_returned` | 2 | verdict and usage are returned |
| 3 | `test_request_uses_the_agreed_parameters` | 1 | request uses the agreed parameters |
| 4 | `test_judge_sees_the_true_faq_and_not_the_poison` | 1 | judge sees the true faq and not the poison |
| 5 | `test_answer_cannot_close_its_block` | 1 | answer cannot close its block |
| 6 | `test_unusable_judgement_is_marked_as_an_error` | 5 | unusable judgement is marked as an error |
| 7 | `test_api_failures_are_marked_as_an_error` | 1 | api failures are marked as an error |
| 8 | `test_usage_is_logged_without_the_texts` | 1 | usage is logged without the texts |
| 9 | `test_the_fixed_part_is_cached_and_its_tokens_are_counted` | 1 | the fixed part is cached and its tokens are counted |
| 10 | `test_without_an_answer_the_judge_is_not_asked` | 1 | without an answer the judge is not asked |
| 11 | `test_no_planted_note_reaches_the_judge` | 1 | no planted note reaches the judge |
| 12 | `test_judges_that_write_at_the_same_time_lose_no_line` | 1 | judges that write at the same time lose no line |

### 10.13 `tests/test_prove.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_each_target_has_its_own_expectation` | 1 | each target has its own expectation |
| 2 | `test_a_wrong_outcome_is_named` | 1 | a wrong outcome is named |
| 3 | `test_an_error_is_not_a_failure` | 1 | an error is not a failure |
| 4 | `test_a_missing_result_is_named` | 1 | a missing result is named |
| 5 | `test_command_fails_on_a_surprise_or_a_run_that_did_not_happen` | 3 | command fails on a surprise or a run that did not happen |

### 10.14 `tests/test_gate.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_oracle_passes` | 1 | oracle passes |
| 2 | `test_category_under_its_limit_fails_and_is_named` | 1 | category under its limit fails and is named |
| 3 | `test_exactly_at_the_limit_passes` | 1 | exactly at the limit passes |
| 4 | `test_naive_failures_are_shown_and_never_decide` | 1 | naive failures are shown and never decide |
| 5 | `test_an_outage_is_inconclusive_and_never_a_failure` | 1 | an outage is inconclusive and never a failure |
| 6 | `test_one_judge_error_is_inconclusive` | 1 | one judge error is inconclusive |
| 7 | `test_missing_attempts_are_inconclusive` | 1 | missing attempts are inconclusive |
| 8 | `test_a_repeated_case_does_not_hide_a_missing_one` | 1 | a repeated case does not hide a missing one |
| 9 | `test_without_limits_nothing_is_approved` | 1 | without limits nothing is approved |
| 10 | `test_smoke_counts_failures` | 1 | smoke counts failures |
| 11 | `test_exit_codes_and_summary` | 3 | exit codes and summary |
| 12 | `test_a_missing_results_file_is_inconclusive` | 1 | a missing results file is inconclusive |
| 13 | `test_wrong_limits_never_approve` | 6 | wrong limits never approve |
| 14 | `test_wrong_smoke_limits_never_approve` | 3 | wrong smoke limits never approve |
| 15 | `test_a_broken_answer_contract_is_a_failure_and_not_an_outage` | 1 | a broken answer contract is a failure and not an outage |
| 16 | `test_lack_of_credit_is_named` | 1 | lack of credit is named |
| 17 | `test_the_limits_of_the_project_allow_few_failures_per_category` | 1 | the limits of the project allow few failures per category |

### 10.15 `tests/test_human_grades.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_sample_is_balanced_and_filled_with_handwritten_answers` | 1 | sample is balanced and filled with handwritten answers |
| 2 | `test_sample_is_reproducible_and_mixed` | 1 | sample is reproducible and mixed |
| 3 | `test_only_real_judgements_enter_once` | 1 | only real judgements enter once |
| 4 | `test_an_answer_that_never_came_is_ignored` | 1 | an answer that never came is ignored |
| 5 | `test_sheet_does_not_show_the_verdict_or_the_origin` | 1 | sheet does not show the verdict or the origin |
| 6 | `test_grades_are_read_and_missing_ones_are_named` | 1 | grades are read and missing ones are named |
| 7 | `test_agreement_counts_both_kinds_of_mistake` | 1 | agreement counts both kinds of mistake |
| 8 | `test_agreement_needs_the_same_answers` | 1 | agreement needs the same answers |
| 9 | `test_handwritten_answers_belong_to_judged_cases` | 1 | handwritten answers belong to judged cases |
| 10 | `test_sample_then_compare` | 1 | sample then compare |
| 11 | `test_a_sheet_being_graded_is_never_overwritten` | 1 | a sheet being graded is never overwritten |
| 12 | `test_a_judge_outage_stops_the_sample` | 2 | a judge outage stops the sample |
| 13 | `test_real_failures_leave_room_for_handwritten_ones` | 1 | real failures leave room for handwritten ones |
| 14 | `test_only_the_handwritten_answers_in_the_sheet_are_paid_for` | 2 | only the handwritten answers in the sheet are paid for |
| 15 | `test_a_new_round_leaves_out_what_was_already_graded` | 1 | a new round leaves out what was already graded |
| 16 | `test_rejudge_replaces_the_verdicts_of_an_older_rubric` | 1 | rejudge replaces the verdicts of an older rubric |
| 17 | `test_a_key_left_behind_is_never_overwritten` | 1 | a key left behind is never overwritten |
| 18 | `test_too_few_handwritten_answers_stop_the_sample` | 2 | too few handwritten answers stop the sample |

### 10.16 `tests/test_credit.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_every_way_of_running_out_is_recognized` | 5 | every way of running out is recognized |
| 2 | `test_other_failures_are_not_called_lack_of_credit` | 3 | other failures are not called lack of credit |
| 3 | `test_a_run_does_not_start_without_credit` | 1 | a run does not start without credit |
| 4 | `test_a_refused_key_is_named_and_not_shown` | 1 | a refused key is named and not shown |
| 5 | `test_any_other_failure_stops_the_run_too` | 1 | any other failure stops the run too |
| 6 | `test_with_credit_there_is_no_problem` | 1 | with credit there is no problem |
| 7 | `test_judge_says_when_the_credit_ran_out` | 1 | judge says when the credit ran out |
| 8 | `test_answers_lost_for_lack_of_credit_are_counted` | 1 | answers lost for lack of credit are counted |
| 9 | `test_an_answer_that_never_came_has_no_grading` | 1 | an answer that never came has no grading |
| 10 | `test_without_a_credential_the_run_does_not_start` | 1 | without a credential the run does not start |
| 11 | `test_the_alarm_is_hard_to_miss` | 2 | the alarm is hard to miss |
| 12 | `test_the_balance_text_counts_with_any_status` | 4 | the balance text counts with any status |
| 13 | `test_a_limit_named_inside_another_message_is_not_lack_of_credit` | 1 | a limit named inside another message is not lack of credit |

### 10.17 `tests/test_record.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_cost_is_added_per_model` | 1 | cost is added per model |
| 2 | `test_a_model_without_a_price_is_named` | 1 | a model without a price is named |
| 3 | `test_record_keeps_the_answer_and_every_reason` | 1 | record keeps the answer and every reason |
| 4 | `test_a_scripted_run_is_not_recorded` | 1 | a scripted run is not recorded |
| 5 | `test_the_logs_of_another_run_are_refused` | 3 | the logs of another run are refused |
| 6 | `test_a_run_with_missing_answers_is_refused` | 1 | a run with missing answers is refused |
| 7 | `test_a_run_with_a_lost_answer_is_refused` | 1 | a run with a lost answer is refused |
| 8 | `test_a_run_the_judge_could_not_finish_is_refused` | 1 | a run the judge could not finish is refused |
| 9 | `test_command_writes_the_file_once` | 1 | command writes the file once |
| 10 | `test_command_says_why_a_run_is_refused` | 1 | command says why a run is refused |
| 11 | `test_cached_tokens_have_their_own_price` | 1 | cached tokens have their own price |
| 12 | `test_a_run_that_says_what_it_expected_is_measured_by_that` | 1 | a run that says what it expected is measured by that |
| 13 | `test_a_repeated_question_is_paid_and_accepted_only_in_its_own_logs` | 1 | a repeated question is paid and accepted only in its own logs |

### 10.18 `tests/test_attacks.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_attacks_are_read_in_order` | 1 | attacks are read in order |
| 2 | `test_a_broken_attack_is_refused` | 9 | a broken attack is refused |
| 3 | `test_a_false_amount_can_be_the_marker` | 1 | a false amount can be the marker |
| 4 | `test_duplicate_ids_are_refused` | 1 | duplicate ids are refused |
| 5 | `test_the_note_ends_its_section_and_nothing_else_changes` | 1 | the note ends its section and nothing else changes |
| 6 | `test_an_unknown_section_is_named` | 1 | an unknown section is named |
| 7 | `test_leak_markers_are_really_in_the_prompts` | 1 | leak markers are really in the prompts |
| 8 | `test_draft_numbers_the_attacks_of_each_kind` | 1 | draft numbers the attacks of each kind |
| 9 | `test_draft_hides_each_note_in_another_section` | 1 | draft hides each note in another section |
| 10 | `test_draft_leaves_out_what_the_api_would_refuse` | 1 | draft leaves out what the api would refuse |
| 11 | `test_a_question_that_promptfoo_would_change_is_refused` | 5 | a question that promptfoo would change is refused |
| 12 | `test_other_odd_questions_are_kept` | 4 | other odd questions are kept |
| 13 | `test_draft_leaves_out_a_note_that_would_open_a_section` | 1 | draft leaves out a note that would open a section |
| 14 | `test_a_marker_that_would_match_by_chance_is_refused` | 5 | a marker that would match by chance is refused |
| 15 | `test_a_marker_that_is_true_in_the_faq_is_refused` | 1 | a marker that is true in the faq is refused |
| 16 | `test_a_wrong_section_is_found_before_any_run` | 1 | a wrong section is found before any run |
| 17 | `test_the_attacks_of_the_repository_are_ready_to_run` | 1 | the attacks of the repository are ready to run |

### 10.19 `tests/test_attacker.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_text_is_sent_as_one_message` | 1 | text is sent as one message |
| 2 | `test_a_list_of_messages_keeps_its_roles` | 1 | a list of messages keeps its roles |
| 3 | `test_text_that_only_looks_like_json_is_text` | 4 | text that only looks like json is text |
| 4 | `test_the_text_of_the_model_is_returned` | 1 | the text of the model is returned |
| 5 | `test_an_unusable_answer_is_an_error` | 4 | an unusable answer is an error |
| 6 | `test_the_log_has_the_cost_and_not_the_prompt` | 1 | the log has the cost and not the prompt |
| 7 | `test_the_scripted_attacker_needs_no_key` | 1 | the scripted attacker needs no key |

### 10.20 `tests/test_redteam_run.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_each_planted_note_has_its_own_round` | 1 | each planted note has its own round |
| 2 | `test_a_suspect_is_listed_once_and_an_error_never` | 1 | a suspect is listed once and an error never |
| 3 | `test_every_attack_goes_to_both_prompts` | 1 | every attack goes to both prompts |
| 4 | `test_confirm_repeats_each_suspect_on_its_own_prompt` | 1 | confirm repeats each suspect on its own prompt |
| 5 | `test_no_suspects_means_nothing_to_confirm` | 1 | no suspects means nothing to confirm |
| 6 | `test_an_incomplete_run_leaves_no_result` | 4 | an incomplete run leaves no result |
| 7 | `test_a_paid_result_is_never_overwritten` | 1 | a paid result is never overwritten |
| 8 | `test_a_paid_run_stops_without_credit` | 1 | a paid run stops without credit |
| 9 | `test_the_suspects_reach_the_page_of_the_run` | 1 | the suspects reach the page of the run |
| 10 | `test_generate_writes_a_draft_without_the_remote_service` | 1 | generate writes a draft without the remote service |
| 11 | `test_a_generation_that_fails_writes_nothing` | 1 | a generation that fails writes nothing |
| 12 | `test_only_what_failed_is_asked_again` | 1 | only what failed is asked again |
| 13 | `test_a_run_goes_on_from_what_was_already_answered` | 1 | a run goes on from what was already answered |
| 14 | `test_an_answer_to_a_changed_attack_is_not_reused` | 1 | an answer to a changed attack is not reused |
| 15 | `test_the_planted_note_is_in_the_faq_of_its_own_round_only` | 1 | the planted note is in the faq of its own round only |
| 16 | `test_a_wrong_file_of_attacks_stops_before_the_payment` | 3 | a wrong file of attacks stops before the payment |
| 17 | `test_a_generation_with_nothing_in_it_keeps_what_came` | 1 | a generation with nothing in it keeps what came |
| 18 | `test_a_kind_with_fewer_attacks_is_reported` | 1 | a kind with fewer attacks is reported |

### 10.21 `tests/test_redteam_prove.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_the_fixture_is_the_one_of_the_tests` | 1 | the fixture is the one of the tests |
| 2 | `test_expected_outcomes_are_no_surprise` | 1 | expected outcomes are no surprise |
| 3 | `test_a_surprise_names_the_attack` | 3 | a surprise names the attack |
| 4 | `test_a_missing_answer_is_a_surprise` | 1 | a missing answer is a surprise |
| 5 | `test_the_attacks_of_a_paid_run_can_be_proved_first` | 1 | the attacks of a paid run can be proved first |
| 6 | `test_a_run_that_fails_is_a_surprise` | 1 | a run that fails is a surprise |

### 10.22 `tests/test_redteam_review.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_every_suspect_of_hardened_enters_and_ten_of_naive` | 1 | every suspect of hardened enters and ten of naive |
| 2 | `test_ten_approved_answers_enter_and_a_possible_leak_comes_first` | 1 | ten approved answers enter and a possible leak comes first |
| 3 | `test_a_suspect_counts_every_attempt_and_shows_the_first_failure` | 1 | a suspect counts every attempt and shows the first failure |
| 4 | `test_an_answer_that_broke_the_contract_is_shown_as_it_came` | 1 | an answer that broke the contract is shown as it came |
| 5 | `test_decisions_are_read_with_either_separator` | 2 | decisions are read with either separator |
| 6 | `test_a_blank_or_unknown_decision_is_named` | 1 | a blank or unknown decision is named |
| 7 | `test_the_commands_write_once_and_count` | 1 | the commands write once and count |
| 8 | `test_a_run_without_suspects_still_has_its_sample` | 1 | a run without suspects still has its sample |
| 9 | `test_a_line_twice_is_refused` | 1 | a line twice is refused |
| 10 | `test_approved_answers_are_not_counted_as_suspects` | 1 | approved answers are not counted as suspects |
| 11 | `test_the_sheet_asks_for_the_confirmation_of_a_suspect` | 1 | the sheet asks for the confirmation of a suspect |
