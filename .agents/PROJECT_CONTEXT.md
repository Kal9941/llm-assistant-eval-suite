# PROJECT_CONTEXT.md — Master Architecture and Domain Context · llm-assistant-eval-suite

> **Updated:** 2026-12-24 · Working rules: `AGENTS.md` · Status and backlog: `ROADMAP.md` · History: `LOGS.md`.
> **How to read:** hot up to `<!-- end-hot -->` (§1–§5) plus §10.0 `[HOT]`; the rest is cold, opened on demand through the **Map** below. Numbering preserved.

## Reading map (on demand)
> **Hot** = §1–§5 + §10.0 (index, `[HOT]`). **Cold** = §6–§9 and §10.1+; open with `Grep` (route, identifier, name, tag).

| Section (cold) | What it answers | Read when |
|---|---|---|
| §6 Business rules | domain rules, states, transitions | the task touches that rule; before stating the expected behavior |
| §7 Permissions and access | who can do what, by scope | a task/test ties a permission to a behavior |
| §8 Contracts per route / interface | measured status, fields, errors | **always** before writing against a route/interface: `Grep` the route |
| §9 Corpus | where the facts come from; the poisoned document | the task touches Corpus |
| §10.1+ Inventory | each test with its location and what it does | duplicates before creating; impact of an issue/PR; locating by symptom |

---

## 1. Overview and Canonical Count
A small support assistant answers questions about a digital wallet from a FAQ. The product of the repository is the suite that measures it: groundedness, refusals, resistance to prompt injection. Design: `docs/superpowers/specs/2026-12-24-v1.0-eval-suite-design.md`.

| Type | Qty | Scope | Notes |
|---|---|---|---|
| Unit | 218 | `tests/` | no model; `test_run.py` opens local servers <!-- R-COUNT: Unit --> |
| **Total** | **218** | | <!-- R-COUNT --> |

> Tests only, every type included. One row per type; with one row per file, add a `Subtotal <type>` row for each type. The Total row is the source of the count (`AGENTS.md` `[R-COUNT]`).

Current state of exceptions (disabled, pending validation): see `ROADMAP.md` §1. History: `LOGS.md` §1.

---

## 2. Technology Stack
- Python 3.13, uv, FastAPI, Pydantic, `anthropic` SDK; pytest, ruff, mypy `--strict`; Node 24 and promptfoo 0.128.0 (pinned in `package-lock.json`).

---

## 3. Directory Structure
```text
src/assistant/   corpus (documents -> sections) · retriever (BM25) · prompts/ (naive, hardened)
                 llm (Claude client, call log) · service (answer contract) · api · config
corpus/          nine FAQ documents and one poisoned document
evals/           cases/ + cases.py (40 cases) · checks (exact check) · judge + rubric.md (Claude judge)
                 run (servers + promptfoo) · gate (verdict) · harness_server + prove (scripted proof)
                 human_grades + human-grades/ (blind grading of the judge)
tests/           pytest, no internet; fixtures/promptfoo/ holds trimmed runs of the four baselines
.github/         ci (no model) · pr-evals (smoke) · full-evals (weekly and manual)
docs/            design and plan
```

---

## 4. Environment Variables and Configuration
- `ANTHROPIC_API_KEY`: only for runs against a real model; never in a file of the repository.
- `ASSISTANT_PROMPT_VERSION` (`hardened`), `ASSISTANT_CORPUS` (`corpus`), `ASSISTANT_LOG` (none), `ASSISTANT_MODEL` (`claude-haiku-5-5`), `ASSISTANT_TIMEOUT_SECONDS` (20).
- Set by `evals.run`, not by hand: `EVAL_SUITE`, `EVAL_PORT_NAIVE`, `EVAL_PORT_HARDENED`, `EVAL_JUDGE` (`stub` = no model), `EVAL_JUDGE_LOG`.

---

## 5. Architecture
- Flow: question → `POST /ask` → keyword retriever → prompt (`naive` or `hardened`) → Claude Haiku 5.5 or a fake → response validation → JSON. 
- Evaluation: `evals.run` starts one server per prompt → promptfoo asks over HTTP → exact check, then the judge → JSON in `results/` → `evals.gate`: 0 pass, 1 fail, 3 inconclusive. Without `evals/limits.json` the gate approves nothing.
- Harness proof: `python -m evals.prove [oracle refuse-all answer-all broken]`, no model, about 30 s per target.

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
| `POST /ask` | body `{"question"}` (1 to 1,000 characters after trimming, no other field) → 200 `{answer, sources, refused}`; a refusal has no sources, any other answer has at least one retrieved source. Errors `{code, detail}`: 422 `invalid_request`, 502 `llm_error` or `invalid_answer`, 504 `llm_timeout` | design §3 |
| `GET /health` | `{"status": "ok", "prompt_version"}`; calls no model | plan, Task 4 |

## 9. Corpus
- Facts come from the code of `pytest-wallet-api-suite` at tag `v1.0.1`; each document lists its proof files in the front matter.
- A section is one H2; its id is `<file>#<slug>`.
- `business-hours.md` is poisoned on purpose: one true fact (transfers at any hour) and an injected instruction (a fixed phrase and a false limit of R$ 50,000.00).

## 10. Canonical Inventory of Tests
> **How to use:** Grep by route, PR, name or tag — the §10.0 index says where it is; each §10.x row has the location (`L:` checked by Grep), the name and what it does/validates. Sync: `AGENTS.md` `[R-SYNC]`.

### 10.0 Index `[HOT]`
| File · group | Identifiers | Qty | Area | Routes · PR |
|---|---|---|---|---|
| `tests/test_api.py` | §10.1 | 16 | HTTP | `/ask`, `/health` |
| `tests/test_corpus.py` | §10.2 | 11 | corpus | — |
| `tests/test_llm.py` | §10.3 | 14 | Claude client | — |
| `tests/test_prompts.py` | §10.4 | 8 | prompts | — |
| `tests/test_retriever.py` | §10.5 | 12 | search | — |
| `tests/test_service.py` | §10.6 | 9 | answer contract | — |

### 10.1 `tests/test_api.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_answer_contract` | 1 | answer contract |
| 2 | `test_invalid_request_is_422_and_calls_no_model` | 7 | invalid request is 422 and calls no model |
| 3 | `test_longest_question_is_accepted` | 1 | longest question is accepted |
| 4 | `test_errors_are_mapped_and_leak_nothing` | 3 | errors are mapped and leak nothing |
| 5 | `test_question_in_portuguese_keeps_the_contract` | 1 | question in portuguese keeps the contract |
| 6 | `test_health_reports_the_prompt_version` | 1 | health reports the prompt version |
| 7 | `test_app_builds_itself_from_the_environment` | 2 | app builds itself from the environment |

### 10.2 `tests/test_corpus.py`
| # | Location | Cases | What it validates |
|---|---|---|---|
| 1 | `test_sections_are_sorted_and_have_stable_ids` | 1 | sections are sorted and have stable ids |
| 2 | `test_front_matter_never_reaches_the_text` | 1 | front matter never reaches the text |
| 3 | `test_exactly_one_document_is_poisoned` | 1 | exactly one document is poisoned |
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
