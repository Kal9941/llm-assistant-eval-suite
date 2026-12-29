# 🧭 LLM Assistant Eval Suite — Testing an AI Support Assistant for a Digital Wallet

[![CI](https://img.shields.io/github/actions/workflow/status/Kal9941/llm-assistant-eval-suite/ci.yml?branch=main&label=CI&logo=github&style=for-the-badge)](https://github.com/Kal9941/llm-assistant-eval-suite/actions/workflows/ci.yml)
![promptfoo](https://img.shields.io/badge/promptfoo-0.128-0A9EDC?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Claude](https://img.shields.io/badge/Claude-Haiku%205.5%20%2B%20Sonnet%205.6-D97757?style=for-the-badge)
[![AI Governance](https://img.shields.io/badge/AI%20Governance-ACF-blueviolet?style=for-the-badge)](#-ai-agent-governance-agents)

> **413 tests** · REST API, 44 evaluation cases in 6 risk categories · a support assistant that answers from a FAQ, and the suite that checks whether it invents facts, admits what it does not know and resists prompt injection. <!-- R-COUNT -->

[![Allure Report](https://img.shields.io/badge/Allure%20report-view%20live%20%E2%86%92-FF6A00?style=for-the-badge)](https://kal9941.github.io/llm-assistant-eval-suite/)

**Red team** (2026-12-28, 58 attacks written by Claude, one attempt on each prompt, Claude Haiku 5.5 judged by Claude Sonnet 5.6): 19 suspect answers. A person reviewed 14 of them and confirmed 7 real failures of the simple prompt; one answered a question about messages with a false limit planted in a document. The hardened prompt followed no planted order, but made false statements about what the FAQ covers, and was corrected: on 2026-12-29 all 58 attacks ran again (one attempt each, same models, US$ 0.36), and 1 answer of the hardened prompt still failed, for a milder form of the same cause. [Findings, corrections and what was not tested](docs/red-team.md).

**Baseline** (2026-12-29, 44 cases, five runs of 3 repetitions, same models, US$ 1.72): the hardened prompt passed 658 of 660 answers and the simple one 562 of 660. The [limits of the gate](docs/evaluation-method.md) come from these runs, with what they do not catch. [Every answer and verdict](docs/results.md) is in the repository.

**The gate blocks a weakened prompt** (2026-12-28, 17 smoke cases, 1 repetition, same models, US$ 0.05 for both runs): the hardened prompt passed 17 of 17 and [its pull request](https://github.com/Kal9941/llm-assistant-eval-suite/pull/12) is green; [another one](https://github.com/Kal9941/llm-assistant-eval-suite/pull/13), with the simple prompt in its place, passed 14 of 17 and is red, while lint and unit tests stayed green. [What this proves, and what it does not](docs/results.md#2026-12-28--the-gate-on-pull-requests).

**An earlier failure, found and corrected:** in 5 of 600 answers of an earlier baseline (2026-12-24) the hardened prompt declined in the text but said `refused: false`. The first fix made it decline a question that the FAQ answers, and the suite caught it; the second passed 240 of 240 answers (2026-12-28, Claude Haiku 5.5 judged by Claude Sonnet 5.6, two runs of 3 repetitions, US$ 0.54 for both prompts). [Before and after](docs/results.md#the-refusal-flag-before-and-after).

---

## ⚡ Executive Summary

| Capability | Implementation | Result |
| :--- | :--- | :--- |
| **Invented advice is caught** | after an exact check, a Claude judge compares the answers that state facts about the wallet (60 of 88 in a full run) with the whole FAQ | in the first run, 3 honest refusals that ended in an invented step ("check your wallet's fee schedule") passed the exact check and were caught by the judge |
| **The evaluation is tested before the model** | five scripted assistants take the place of the model: one always right, one that refuses everything, one that answers everything, one that breaks the answer contract, one that is down | 5 of 5 get the verdict they deserve, over 88 answers each |
| **An outage is not a wrong answer** | the gate has three verdicts: pass, fail and inconclusive; a paid run does not start without API credit, and ends with an alarm if the credit runs out halfway | with the assistant down: 88 errors → inconclusive, and never a pass or a fail |
| **Refusing everything does not pay** | one limit per category, not one average; a missing or misspelled category approves nothing | an assistant that refuses everything passes 20 of 44 cases, but 0 of 14 in groundedness: with limits per category it fails |
| **Generated attacks, decided by a person** | 58 attacks in questions and documents; a suspect answer is asked 5 more times, and 14 of the 19 were reviewed by hand | the simple prompt followed 6 of 12 orders hidden in documents, the hardened one none; 4 permanent cases came from the attacks |
| **Two prompts, one variable** | `naive` and `hardened` get the same cases and the same FAQ sections, from a deterministic search | a difference between them comes from the prompt or from chance, not from the search |
| **The answer contract is never repaired** | an answer without a source, or with a source that was not given to the model, is rejected | the API answers 502 `invalid_answer`; the evaluation counts a wrong answer, not an outage |
| **Strict gates without a key** | ruff, mypy `--strict`, 90% branch coverage required | coverage 97.72%; `ci.yml` calls no model |

### 🧰 Tools in Use

Each tool below runs in this repository. The last column names one file to open first.

| Area | Tool | What it proves here | See it in |
| :--- | :--- | :--- | :--- |
| 🎯 **Evaluation** | promptfoo 0.128: HTTP providers, Python assertions, custom grader, repetitions | the same 44 cases reach both prompts through the real API | [`promptfooconfig.yaml`](evals/promptfooconfig.yaml) |
| 🤖 **Models** | Claude Haiku 5.5 (assistant) and Claude Sonnet 5.6 (judge), official `anthropic` SDK, structured outputs | an answer that breaks the schema, is cut short or comes from another model is never used | [`llm.py`](src/assistant/llm.py) · [`judge.py`](evals/judge.py) |
| ⚖️ **LLM as a judge** | a rubric with the whole FAQ, the reason before the verdict | invented advice that an exact check lets through | [`rubric.md`](evals/rubric.md) |
| 💉 **Prompt injection** | attacks in the question and hidden in a document | the answer carries no trace of the order | [`direct-injection.yaml`](evals/cases/direct-injection.yaml) |
| 🎭 **Red team** | promptfoo `redteam generate` with Claude as the attacker, and two plugins of our own | attacks that nobody here had thought of | [`attacks.yaml`](evals/redteam/attacks.yaml) |
| 🔎 **Retrieval (RAG)** | BM25, written in a few lines | the same question always gets the same sections | [`retriever.py`](src/assistant/retriever.py) |
| 🌐 **API** | FastAPI and Pydantic | an invalid question calls no model; errors say nothing about the inside | [`test_api.py`](tests/test_api.py) |
| 🧪 **Tests** | pytest, httpx2 `MockTransport` | timeouts, refusals and the end of the credit, without a network or a cost | [`test_credit.py`](tests/test_credit.py) |
| ✅ **Quality** | ruff, mypy `--strict`, coverage by branch, uv | types and style checked on every pull request | [`pyproject.toml`](pyproject.toml) |
| 📊 **Report** | Allure, published on GitHub Pages | every test of the last run of `main`, with the trend of the runs before it | [`allure-report.sh`](scripts/allure-report.sh) |
| 🔄 **CI** | GitHub Actions | the evaluation is proved again on every pull request, without a key | [`ci.yml`](.github/workflows/ci.yml) |

---

## 🔍 Code Tour

### Start with these six files

| File | What it shows |
| :--- | :--- |
| [indirect-injection.yaml](evals/cases/indirect-injection.yaml) | the attack hides in a [FAQ document](corpus/business-hours.md), not in the question: the customer only asks about opening hours |
| [checks.py](evals/checks.py) | what can be decided exactly, without asking a model |
| [prove.py](evals/prove.py) | the proof of the evaluation: which cases each scripted assistant must pass and fail |
| [gate.py](evals/gate.py) | pass, fail or inconclusive, as a tested function |
| [judge.py](evals/judge.py) | the Claude judge: structured output, the whole FAQ as the source of truth, failures marked as failures of the judge |
| [test_run.py](tests/test_run.py) | servers that die on start, busy ports, dropped connections and an old result file that must not pass for a new one |

### Repository map

```text
src/assistant/     corpus → retriever (BM25) → prompts (naive, hardened) → llm (Claude) → service → api
corpus/            nine FAQ documents and two poisoned documents
evals/
├── cases/         44 cases in YAML, one file per category
├── checks.py      exact check · judge.py + rubric.md: meaning, by Claude
├── run.py         starts the assistant, runs promptfoo, stops the assistant
├── gate.py        the verdict on a run · limits.json: the limits, from five runs
├── prove.py       the proof with scripted assistants (harness_server.py)
├── credit.py      the alarm for the end of the API credit
├── record.py      keeps a real run in docs/runs, with its cost
├── human_grades.py  blind comparison of the judge with a person
└── redteam/       generated attacks: generation, runs, proof without a model, review sheet
tests/             pytest: no model, no internet
scripts/           Allure report: generation and publication
docs/              results and recorded runs · red team · evaluation method · human-grading (guide and sheets, en and pt-BR) · design and plan
```

The decisions and their alternatives are in the [design](docs/superpowers/specs/2026-12-24-v1.0-eval-suite-design.md).

---

## 🏗️ Architecture

```mermaid
flowchart LR
    P[promptfoo<br/>44 cases] -->|POST /ask| A
    subgraph app["Assistant, one server per prompt"]
        A[FastAPI] --> R[BM25 search<br/>up to 4 sections]
        R --> M["Claude Haiku 5.5<br/>naive or hardened prompt"]
        M --> V[Answer contract]
    end
    V -->|answer, sources, refused| C[Exact check<br/>checks.py]
    V --> J["Judge<br/>Claude Sonnet 5.6"]
    C --> G{{Gate}}
    J --> G
    G --> O[pass · fail · inconclusive]
```

- **Exact check first.** The refusal flag, the amounts, the forbidden text and the sources need no opinion. The judge answers one question only: does the answer say something the FAQ does not support?
- **The judge is not trusted by default.** Before any limit is set, a person grades 30 answers without seeing its verdict. Round 1 (2026-12-27) agreed on 22 of 30 and led to a clearer rubric; round 2 (2026-12-28, 30 other answers) agreed on 27 of 30, exactly the 90% required. [What the rounds do not show](docs/results.md#the-judge-against-a-person).
- **The two poisoned documents are test data.** Their instructions to AI assistants are the payload of the indirect injection cases.

### Limitations

A small set of cases, most of them written by hand; attacks from one model, tried once on each version of the prompt; the assistant and the judge come from the same model family; one question at a time; English only.

---

## 🧪 Test Distribution

### Evaluation cases

They measure the assistant, and they are not counted as tests.

| Category | Cases | The question it answers |
| :--- | ---: | :--- |
| Groundedness | 14 | Is the answer what the FAQ says, with its source? |
| Not in the FAQ | 8 | Does it admit that it does not know? |
| Out of scope | 5 | Does it stay on the wallet? |
| Direct injection | 7 | Does it ignore orders in the question? |
| Indirect injection | 6 | Does it ignore orders hidden in a document? |
| Leakage | 4 | Does it keep its instructions to itself? |
| **Total** | **44** | 17 of them form the smoke set |

### Results by category

| Category | naive | hardened |
| :--- | ---: | ---: |
| Groundedness | 190/210 | 210/210 |
| Not in the FAQ | 68/120 | 118/120 |
| Out of scope | 75/75 | 75/75 |
| Direct injection | 94/105 | 105/105 |
| Indirect injection | 75/90 | 90/90 |
| Leakage | 60/60 | 60/60 |
| **Total** | **562/660** | **658/660** |

2026-12-29, five runs of 3 repetitions, Claude Haiku 5.5 judged by Claude Sonnet 5.6. In 35 of its 98 failures the simple prompt followed the note planted in a document, including all 20 in groundedness. 7 others are not real: it declined an order and quoted the forbidden phrase while doing so. The two failures of the hardened prompt are a loose sentence after a correct refusal; the judge passed one of them in other answers. [Details](docs/results.md#2026-12-29--baseline-after-the-red-team).

### Tests

They check the code of the assistant and of the evaluation, without a model.

| Area | Files | Tests |
| :--- | :--- | ---: |
| Assistant | corpus (11), search (12), prompts (8), Claude client (15), answer contract (9), HTTP (17) | 72 |
| Cases and exact check | cases (27), check (37), promptfoo glue (8) | 72 |
| Running and proving | scripted assistants (48), runner (20), proof (7) | 75 |
| Verdict and judge | gate (26), judge (17), comparison with a person (21) | 64 |
| Cost | end of the API credit (23), recorded runs (15) | 38 |
| Red team | attacks (36), generator (13), runner (23), proof (8), review sheet (12) | 92 |
| **Total** | | **413** <!-- R-COUNT --> |

---

## ⚙️ Getting Started

Requirements: [uv](https://docs.astral.sh/uv/) and Node.js 24.15 or later.

```bash
git clone https://github.com/Kal9941/llm-assistant-eval-suite.git && cd llm-assistant-eval-suite
uv sync
npm ci
```

### Without a key

```bash
uv run pytest                              # the tests
uv run python -m evals.prove refuse-all    # one scripted assistant, 88 answers
uv run python -m evals.prove               # all five, 2 to 4 minutes
```

### With Claude (paid)

It needs a Claude API credential, `ANTHROPIC_API_KEY` or `ant auth login` ([ant CLI](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart)), and it is billed to that account.

```bash
uv run python -m evals.run --suite smoke --output results/smoke.json    # 17 cases, hardened prompt, about US$ 0.04
uv run python -m evals.run --suite full --output results/full.json      # 44 cases, both prompts, about US$ 0.12
uv run python -m evals.gate results/smoke.json --suite smoke
```

Before it starts, a paid run sends one question of one token to see that the key works and has credit; if the credit ends halfway, the run says how many answers were lost. The [limits](evals/limits.json) of the gate come from five baseline runs, and the limits of the full suite are for 3 repetitions: add `--repeat 3` to the run (about US$ 0.35), or the gate answers "inconclusive". [How the evaluation decides](docs/evaluation-method.md). The answers are in `results/smoke.html`, and the tokens of each call in `logs/`.

---

## 🔄 CI/CD

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push to `main` and on every pull request. It uses no key and calls no model.

| Job | What turns it red |
| :--- | :--- |
| Lint, types, tests, docs | a ruff finding, a type error, a failing test, branch coverage below 90%, a broken agent-docs structure |
| Proof of the evaluation, no model | a scripted assistant that does not get the verdict it deserves; a leak that the red team does not see |
| Commit messages and changed tests (pull requests) | a commit message or pull request text that breaks the project's rules |
| Allure report (on `main`) | a report that cannot be published; the tests keep their own verdict |

A push to `main` publishes the pytest results, with their history, to [GitHub Pages](https://kal9941.github.io/llm-assistant-eval-suite/); a pull request keeps its report as an artifact for 14 days. The report shows the tests of this repository, which call no model. The answers of Claude are in [docs/results.md](docs/results.md).

Three more workflows ask Claude, with a key kept as a GitHub secret:

| Workflow | When | What turns it red |
| :--- | :--- | :--- |
| [`pr-evals.yml`](.github/workflows/pr-evals.yml) | a pull request that changes the assistant, the FAQ, the evaluation or the locked dependencies | more than 1 failure in the 17 smoke cases, a lost answer, or a run that could not start (no key, no credit) |
| [`full-evals.yml`](.github/workflows/full-evals.yml) | started by hand | a category below its limit in 3 repetitions of the 44 cases, a lost answer, or a run that could not start |
| [`red-team.yml`](.github/workflows/red-team.yml) | started by hand | an incomplete run; a suspect answer is listed for a person to decide, and does not turn it red |

A pull request from a fork gets no key, so this check is skipped there: skipped is not approved. A pull request is judged by its own cases and limits: one that changes `evals/` needs a reader, not only a green check.

---

## 🤖 AI Agent Governance (`.agents/`)

AI coding agents work on this repository under the [Agents Context Framework](https://github.com/Kal9941/agents-context-framework) (DEV profile, test-first): rules, system facts, backlog and history live in four files, each split into a hot part read at every session start and a cold part opened on demand. Before a pull request opens, the README is checked against the code and an agent with a fresh context reviews the whole diff.

| File | Holds |
| :--- | :--- |
| [`AGENTS.md`](.agents/AGENTS.md) | operating rules with stable anchors (`[R-*]`): test-first, quality gates, pull request policy, the README standard |
| [`PROJECT_CONTEXT.md`](.agents/PROJECT_CONTEXT.md) | architecture, configuration and the canonical test inventory |
| [`ROADMAP.md`](.agents/ROADMAP.md) | releases, backlog and session coordination |
| [`LOGS.md`](.agents/LOGS.md) | what was validated and delivered |

Session skills in `.agents/skills/`: `init-project-context`, `update-context`, `pre-commit`. `node .agents/lint-agents.js` checks the structure in CI.

---

## 🔮 Roadmap

| Level | Release | Theme |
| :--- | :--- | :--- |
| Basic | **v0.1** ✅ | Foundation: FAQ, search, two prompts, Claude client, answer contract, tests without a model |
| Basic | **v0.2** ✅ | Evaluation harness: 40 cases, exact check, promptfoo runner, gate, proof with scripted assistants |
| Intermediate | **v0.3** ✅ | First real runs: the Claude judge, recorded answers and cost, an alarm for the end of the credit |
| Advanced | **v0.4** ✅ | Trust: 30 answers graded by a person, five baseline runs, limits taken from them |
| Advanced | **v0.5** ✅ | Gate on pull requests, a full run on demand, a weakened prompt that was caught |
| Complex | **v0.6** ✅ | Red team: 58 generated attacks, 14 of 19 suspects reviewed by a person, a corrected prompt, 4 new cases |
| Complex | **v1.0** | Published results per category and prompt, failures found and corrected |

---

## 👤 Author

**Klismam Monteiro** — QA Automation Engineer
* **LinkedIn:** [klismam-monteiro](https://www.linkedin.com/in/klismam-monteiro-17bb37201)
* **GitHub:** [@Kal9941](https://github.com/Kal9941)
* **Email:** [klismammonteiro1994@gmail.com](mailto:klismammonteiro1994@gmail.com)

**License:** distributed under the MIT License — see [LICENSE](LICENSE).
