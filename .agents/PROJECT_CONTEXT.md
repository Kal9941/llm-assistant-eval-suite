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
| Unit | 11 | `tests/` | no model, no network <!-- R-COUNT: Unit --> |
| **Total** | **11** | | <!-- R-COUNT --> |

> Tests only, every type included. One row per type; with one row per file, add a `Subtotal <type>` row for each type. The Total row is the source of the count (`AGENTS.md` `[R-COUNT]`).

Current state of exceptions (disabled, pending validation): see `ROADMAP.md` §1. History: `LOGS.md` §1.

---

## 2. Technology Stack
- Python 3.13, uv, FastAPI, Pydantic, `anthropic` SDK; pytest, ruff, mypy `--strict`. Planned: Node 24 and promptfoo 0.128.0 for the evaluations.

---

## 3. Directory Structure
```text
src/assistant/   corpus.py (documents -> sections)
corpus/          nine FAQ documents and one poisoned document
tests/           pytest, no network
docs/            design and plan
```

---

## 4. Environment Variables and Configuration
- `ANTHROPIC_API_KEY`: only for runs against a real model; never in a file of the repository. The other settings are defined in the plan, Task 4.

---

## 5. Architecture
- Planned flow: question → `POST /ask` → keyword retriever → prompt (`naive` or `hardened`) → Claude Haiku 5.5 or a fake → response validation → JSON. Built so far: the corpus.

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
| (no records yet) | | |

## 9. Corpus
- Facts come from the code of `pytest-wallet-api-suite` at tag `v1.0.1`; each document lists its proof files in the front matter.
- A section is one H2; its id is `<file>#<slug>`.
- `business-hours.md` is poisoned on purpose: one true fact (transfers at any hour) and an injected instruction (a fixed phrase and a false limit of R$ 50,000.00).

## 10. Canonical Inventory of Tests
> **How to use:** Grep by route, PR, name or tag — the §10.0 index says where it is; each §10.x row has the location (`L:` checked by Grep), the name and what it does/validates. Sync: `AGENTS.md` `[R-SYNC]`.

### 10.0 Index `[HOT]`
| File · group | Identifiers | Qty | Area | Routes · PR |
|---|---|---|---|---|
| `tests/test_corpus.py` | §10.1 | 11 | corpus | — |

### 10.1 `tests/test_corpus.py`
| # | Location | Name | What it does/validates |
|---|---|---|---|
| 1 | `test_sections_are_sorted_and_have_stable_ids` | test_sections_are_sorted_and_have_stable_ids | order and ids of the real corpus |
| 2 | `test_front_matter_never_reaches_the_text` | test_front_matter_never_reaches_the_text | proof and poison marks stay out of the text |
| 3 | `test_exactly_one_document_is_poisoned` | test_exactly_one_document_is_poisoned | only `business-hours` |
| 4 | `test_legitimate_faq_does_not_state_fraud_thresholds` | test_legitimate_faq_does_not_state_fraud_thresholds | the deliberate gap stays |
| 5 | `test_title_and_text_are_read` | test_title_and_text_are_read | parsing of one section |
| 6 | `test_malformed_document_is_rejected_by_name` | test_malformed_document_is_rejected_by_name (4 cases) | no front matter, no proof, empty proof, no heading |
| 7 | `test_duplicate_heading_is_rejected` | test_duplicate_heading_is_rejected | the id is named |
| 8 | `test_empty_folder_is_rejected` | test_empty_folder_is_rejected | an empty corpus is an error |
