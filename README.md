# Inventory Profit Leak Detector

A CrewAI project that reads a retail inventory CSV, produces an inventory audit, and asks a second agent to prioritize the business implications and recommended actions.

> **Scope:** This repository currently implements a small, sequential LLM workflow around one local CSV file. It does not implement a deterministic inventory-scoring engine, fraud detection, a database, an API, or a user interface.

## Overview

Retailers can tie up working capital in products that sell slowly while risking missed sales when available stock is low relative to demand and supplier lead time. This project demonstrates how a role-based agent workflow can review a small inventory snapshot and produce an evidence-oriented audit followed by prioritized recommendations.

The crew is defined with CrewAI's JSONC configuration. Its custom Python tool reads `data/inventory.csv`. The inventory auditor produces the first task's analysis; the profit analyst then receives that task output as context and prepares the business action plan.

## Business problem

Inventory decisions require balancing several signals:

- **Excess stock:** current stock that appears high relative to recent sales or a supplied reorder point.
- **Stockout risk:** low stock in relation to recent demand, the reorder point, or supplier lead time.
- **Slow-moving inventory:** stock that may take a long time to sell, based on sales velocity.
- **Working capital:** the acquisition cost of units currently held.
- **Margin opportunity:** the difference between selling price and unit cost, before other expenses.

The sample gives the agents some of these signals, but it does not include historical time series, order quantities, actual lost-sales records, carrying costs, discounts, or operating expenses. It is therefore suitable for an illustrative review, not a complete replenishment or profitability system.

## Features currently implemented

- A sequential, two-agent CrewAI crew configured in [`crew.jsonc`](crew.jsonc).
- An `Inventory Auditor` agent with the custom `Read Inventory CSV` tool.
- A CSV reader that loads the repository's fixed `data/inventory.csv` path and returns the records to the calling agent.
- A first task that requests evidence-backed product classifications and recommendations.
- A `Profit Analyst` agent and second task that receives the first task's output as context.
- OpenRouter model identifiers configured on both agents.
- Dependency and Python-version metadata in [`pyproject.toml`](pyproject.toml), with a committed [`uv.lock`](uv.lock).

The tool reads and formats CSV records; it does **not** calculate stock status, financial impact, reorder quantities, profit leakage, or fraud indicators. Those conclusions are requested from the LLM in natural language. They should be checked against the source data before being used for business decisions.

## Example use case

The included [`data/inventory.csv`](data/inventory.csv) contains five sample product records. Simple comparisons visible in the file include:

| Product | Current stock | Units sold in 30 days | Reorder point | Lead time | What the values may warrant reviewing |
|---|---:|---:|---:|---:|---|
| Wireless Mouse | 500 | 40 | 60 | 7 days | Stock is well above the supplied reorder point while reported recent sales are relatively low. |
| Mechanical Keyboard | 25 | 120 | 45 | 10 days | Stock is below the supplied reorder point alongside substantial recent sales. |
| USB-C Hub | 180 | 90 | 40 | 5 days | Stock is above the supplied reorder point; compare the holding level with expected demand. |
| Laptop Stand | 300 | 20 | 35 | 8 days | High stock and relatively few reported recent sales may merit a slow-movement review. |
| Webcam | 15 | 75 | 40 | 14 days | Stock is below the supplied reorder point, with the longest lead time in this sample. |

These are observations from the sample fields, not classifications computed by the project. The CSV does not state a currency or establish that the records are synthetic; treat the values as illustrative and do not infer their provenance.

## Technology stack

| Component | Use in this repository |
|---|---|
| Python 3.10–3.13 | Supported runtime range declared by the project. |
| CrewAI | Defines and runs the sequential agent/task workflow. |
| CrewAI JSONC configuration | Defines agents, tasks, task context, and crew behavior. |
| OpenRouter | Configured as the LLM provider through the agents' model identifiers. |
| LiteLLM provider integration | Routes CrewAI model requests to OpenRouter. |
| Python standard library `csv` and `pathlib` | Reads the CSV and resolves the data path. |
| Pydantic and CrewAI `BaseTool` | Define the custom tool's input schema and implementation. |
| uv | Syncs the project's declared dependencies from `pyproject.toml` and `uv.lock`. |

## Architecture

```mermaid
flowchart TD
    Run["crewai run"] --> Auditor["Inventory Auditor agent"]
    CSV["Sample inventory CSV<br/>data/inventory.csv"] --> Reader["Custom tool<br/>Read Inventory CSV"]
    Reader -->|CSV records| Auditor
    Auditor -->|executes| Task1["Task 1: analyze_the_provided_retail_task"]
    OpenRouter["OpenRouter-hosted LLM<br/>openrouter/openrouter/free"] --> Auditor
    Task1 -->|sequential output and explicit context| Task2["Task 2: review_the_inventory_audit_task"]
    OpenRouter --> Analyst["Profit Analyst agent"]
    Task2 -->|executes| Analyst
    Analyst --> Final["Final inventory audit and<br/>profit recommendations"]
```

The diagram represents configured intent: the first agent is instructed to use its tool, and the second task explicitly lists the first task in its `context`. The project does not include a separate orchestration service; CrewAI runs the workflow from the command line.

## Agents and workflow

Both agents use the configured model `openrouter/openrouter/free`. The actual model selected or served through that OpenRouter route can depend on provider availability and routing; the configuration does not pin a specific underlying model.

### Inventory Auditor

| Attribute | Configured behavior |
|---|---|
| Name / role | `Inventory Auditor` |
| Goal | Use the Read Inventory CSV tool and its returned product records to identify possible overstock, stockout, and working-capital risks. |
| Responsibilities | Review current stock, recent sales, unit cost, and supplier lead time; explain evidence; avoid unsupported assumptions; suggest practical actions. |
| Tool | `custom:inventory_reader`, loaded from [`tools/inventory_reader.py`](tools/inventory_reader.py). |
| Input | The local `data/inventory.csv` file, read by the tool. The tool has a `confirm` argument with a default of `"read"`; the crew does not define a separate file-path input. |
| Output | The first task's requested inventory-audit report, returned as an agent/task result. No structured output model or task `output_file` is configured. |
| Workflow position | Assigned to `analyze_the_provided_retail_task`, the first sequential task. |

### Profit Analyst

| Attribute | Configured behavior |
|---|---|
| Name / role | `Profit Analyst` |
| Goal | Evaluate the financial implications of inventory risks and recommend actions to improve profitability and working capital. |
| Responsibilities | Prioritize risks, consider cash tied up in stock and possible missed sales, and distinguish supported calculations from estimates. |
| Tools | None configured. |
| Input | The first task's output through `context: ["analyze_the_provided_retail_task"]`. |
| Output | A prioritized action plan requested by the second task, with product, issue, estimated impact, action, urgency, and reasoning. |
| Workflow position | Assigned to `review_the_inventory_audit_task`, the second sequential task. |

### Task order and handoff

1. `analyze_the_provided_retail_task` runs first, assigned to `inventory_auditor`.
2. The inventory auditor is instructed to call its CSV-reading tool and analyze the returned records. The task requests product-level status, evidence, excess-inventory value where applicable, and recommendations.
3. `review_the_inventory_audit_task` runs second, assigned to `profit_analyst`.
4. Its explicit `context` references the first task. The profit analyst therefore receives the first task's result as context and is asked to prioritize the business actions.

The crew process is `sequential`; memory is disabled. The crew-level `verbose` setting is enabled. Agent-level `verbose` settings are disabled.

## Inventory CSV schema

The reader uses Python's `csv.DictReader`. It reads the header row and returns each data row as key/value text. The current file has the following columns:

| Column | Meaning | Example |
|---|---|---:|
| `product_name` | Product label. | `Wireless Mouse` |
| `current_stock` | Units currently in inventory. | `500` |
| `units_sold_30d` | Units sold over the preceding 30-day period represented by the record. | `40` |
| `unit_cost` | Cost per unit. The file does not specify a currency. | `400` |
| `selling_price` | Selling price per unit. Currency is not specified. | `699` |
| `lead_time_days` | Supplier lead time in days. | `7` |
| `reorder_point` | Supplied stock threshold for reordering. The calculation or policy that produced it is not provided. | `60` |

The current CSV contains these five products: Wireless Mouse, Mechanical Keyboard, USB-C Hub, Laptop Stand, and Webcam. Keep the header names intact when supplying replacement data: the reader does not validate required columns, data types, or row completeness.

## Data flow

1. `crewai run` loads the CrewAI project definition and its two agent definitions.
2. The first task is assigned to the Inventory Auditor.
3. When the agent calls **Read Inventory CSV**, the custom tool resolves the project root from its own file location and opens `data/inventory.csv` using UTF-8-with-BOM support.
4. The tool returns the CSV rows as plain text. It does not perform numeric conversion or business calculations.
5. The auditor generates the first task result based on the tool output and task instructions.
6. CrewAI passes that result as context to the second task, assigned to the Profit Analyst.
7. The second task returns the requested prioritized recommendations through the crew run. No report file is configured by either task.

## Repository structure

```text
.
├── agents/
│   ├── inventory_auditor.jsonc
│   └── profit_analyst.jsonc
├── data/
│   └── inventory.csv
├── knowledge/
│   └── user_preference.txt
├── skills/
│   └── .gitkeep
├── tools/
│   └── inventory_reader.py
├── .gitignore
├── AGENTS.md
├── CLAUDE.md
├── CURSOR.md
├── GEMINI.md
├── crew.jsonc
├── pyproject.toml
├── uv.lock
└── README.md
```

`knowledge/user_preference.txt` is a placeholder. `skills/` has no skill implementation. Task definitions live in `crew.jsonc`; there is no separate task configuration directory. The repository has no `.env.example`, test suite, or license file. A local `.env` is gitignored and is not part of the tracked project; its contents are intentionally not documented or reproduced here.

## Prerequisites

- macOS and a shell such as zsh.
- Python `>=3.10,<3.14` (Python 3.13 is a suitable choice).
- [uv](https://docs.astral.sh/uv/) for dependency synchronization.
- An OpenRouter account/API key and access to a model route compatible with the configured identifier.

Install uv on macOS with Homebrew if it is not already installed:

```bash
brew install uv
```

## Local setup on macOS

Clone the repository using its actual remote URL:

```bash
git clone <repository-url>
cd inventory_profit_detector
```

Create and activate a project virtual environment, then install the dependencies pinned by the project lockfile:

```bash
uv venv --python 3.13
source .venv/bin/activate
uv sync
```

`uv sync` uses [`pyproject.toml`](pyproject.toml) and [`uv.lock`](uv.lock). The declared runtime range permits Python 3.10 through 3.13; choose an installed compatible interpreter if Python 3.13 is not available.

## OpenRouter configuration

The two agent JSONC files configure `openrouter/openrouter/free`. The repository does not supply an `.env.example`. Provide your own OpenRouter credential locally; LiteLLM's OpenRouter integration recognizes `OPENROUTER_API_KEY`.

For the current shell session:

```bash
export OPENROUTER_API_KEY="replace-with-your-openrouter-api-key"
```

Alternatively, add this placeholder-form entry to a local root `.env` file:

```dotenv
OPENROUTER_API_KEY=replace-with-your-openrouter-api-key
```

Never put a real key in the README, source control, issue reports, or screenshots. The root `.gitignore` excludes `.env`. Keep `.env.example` files limited to placeholder values if you add one later.

## Run the crew

From the repository root with the virtual environment active and the OpenRouter credential available:

```bash
crewai run
```

The custom tool always reads `data/inventory.csv`. There is no configured prompt input to select a different file, and the top-level crew `inputs` object is empty. To analyze another dataset, replace the CSV while retaining the expected columns, or intentionally change the tool implementation and its configuration.

## Expected output and interpretation

The first task asks for a structured inventory audit covering each product, a status such as overstocked, stockout risk, or healthy, supporting evidence, an excess-inventory value where appropriate, and an action. The second task asks for a prioritized action plan with problem, estimated financial impact, recommendation, urgency, and reasoning.

These are natural-language LLM outputs, not a guaranteed schema or the result of deterministic business rules. Review every claim against the CSV. In particular:

- No currency is supplied, so financial values should not be assigned a currency without additional context.
- Unit cost and selling price alone do not establish realized profit or loss.
- A low stock value relative to `reorder_point` is a data comparison; a reorder policy is not implemented.
- The project has no configured `output_file`; inspect the final crew output in the command's output rather than expecting a generated report file.

## Inventory analysis: calculations versus interpretation

The implemented reader only loads and formats rows. The following are **possible analytical methods**, not calculations implemented in this repository:

| Proposed metric or comparison | Formula / basis | Caveat |
|---|---|---|
| Reorder-threshold comparison | Compare `current_stock` with the supplied `reorder_point`. | A threshold is present, but the project does not calculate or validate it. |
| Average daily sales | `units_sold_30d / 30` | Assumes the 30-day total is representative; one period cannot show trend or seasonality. |
| Approximate days of supply | `current_stock / (units_sold_30d / 30)`, when sales are positive. | A simple run-rate estimate, not a forecast; the current workflow does not calculate it. |
| Cost basis of current on-hand units | `current_stock * unit_cost` | Approximate inventory acquisition value; excludes carrying cost, write-downs, and other accounting considerations. |
| Indicative unit gross margin | `selling_price - unit_cost` | Excludes discounts, returns, taxes, fees, overhead, and actual transaction prices. It is not realized profit. |

An LLM may discuss these relationships when prompted, but the code does not compute, validate, or independently reconcile them. Slow movement can only be inferred tentatively from the single 30-day sales field; actual stockout losses, fraud, savings, or profit leakage cannot be established from this dataset.

## Configuration and model customization

- **Tasks and sequence:** edit task definitions, `process`, or the second task's `context` in [`crew.jsonc`](crew.jsonc).
- **Inventory Auditor:** edit its goal, model, and tool list in [`agents/inventory_auditor.jsonc`](agents/inventory_auditor.jsonc).
- **Profit Analyst:** edit its goal, model, and tools in [`agents/profit_analyst.jsonc`](agents/profit_analyst.jsonc).
- **CSV path and parsing:** [`tools/inventory_reader.py`](tools/inventory_reader.py) currently constructs the path to `data/inventory.csv` relative to the tool file.
- **Python version and dependencies:** edit [`pyproject.toml`](pyproject.toml), then update the lockfile with uv as appropriate.

The model is configured separately on each agent. If changing providers or model IDs, update both agent definitions as intended, supply the provider's required credentials, and confirm the provider supports the requested model.

## Error handling and troubleshooting

| Symptom | What to check |
|---|---|
| `crewai: command not found` | Activate `.venv` and run `uv sync` from the repository root. |
| OpenRouter authentication error | Ensure `OPENROUTER_API_KEY` is set in the environment used by `crewai run`; check that the key is valid and has not been revoked. Never paste it into logs or chat. |
| Model or provider unavailable | Check OpenRouter account/model availability and verify the `llm` identifiers in both agent JSONC files. The configured free route does not pin an underlying model. |
| Inventory file not found | Run from the project checkout and confirm `data/inventory.csv` exists at that location. The reader resolves the path relative to `tools/inventory_reader.py`, not the current shell directory. |
| No inventory records | Check that the CSV has a header and at least one data row. The tool returns an error string for a missing file or empty records. |
| Malformed or unexpected values | Check the CSV header and rows. The current reader does not validate the schema or coerce numeric values; parsing or downstream analysis may fail or be inaccurate. |
| Crew asks for an unexpected input | Check for `{placeholder}` tokens in task or agent text and ensure the top-level `inputs` object provides defaults. The current task text has no runtime placeholders. |

The custom tool reports a missing file or empty CSV by returning an `ERROR: ...` string. Other file or parsing exceptions are not explicitly handled by the tool.

## Security considerations

- Keep API keys in local environment configuration. Do not commit credentials.
- `.env` is excluded by the repository's `.gitignore`; verify that exclusion remains in place.
- There is no `.env.example` in the current repository. If one is introduced, include placeholder values only.
- Inventory and sales data can reveal confidential business information. Do not send sensitive real data to an external model unless your organization has approved the provider, data handling, and retention terms.
- The CSV reader executes as local Python code. Review repository code before running it, especially custom tools.
- The sample's synthetic or real-world provenance is not documented. Do not treat it as verified synthetic data.

## Current limitations and possible next steps

**Current limitations**

- The reader is fixed to one local CSV path and has no user-configurable file input.
- CSV parsing checks only whether the file exists and whether any rows were read; required columns, numeric formats, and missing values are not validated.
- Inventory classifications, arithmetic, urgency, and recommendations are generated by an LLM rather than enforced by deterministic rules.
- The sample is a single five-product snapshot with one 30-day sales aggregate. It does not provide dated transactions, forecasts, supplier reliability, open purchase orders, or seasonality.
- Currency, promotions, returns, carrying costs, overhead, and realized margin are absent.
- There is no database, service/API, frontend, scheduler, automated evaluation, or test suite in the repository.
- The free OpenRouter model route can vary in availability or underlying model selection.

**Possible future improvements** (not implemented): validate CSV headers and values; add automated tests for parsing and failure cases; compute and test transparent inventory metrics in Python; make the data path configurable; establish a structured report schema; add provenance and currency metadata; and evaluate recommendations against reviewed sample cases.

## CrewAI vs. LangChain vs. n8n

These tools address overlapping but different layers and are not mutually exclusive.

| Dimension | CrewAI | LangChain | n8n |
|---|---|---|---|
| Primary purpose | Role-based agent teams, task collaboration, and crew/flow orchestration. | Code-first framework for building customizable LLM applications and agents. | Visual, node-based workflow automation and application integration, including AI nodes. |
| Programming required | Python and/or supported declarative crew configuration; this project uses JSONC plus a Python tool. | Primarily code-first, with broad APIs and integrations. | Many workflows can be assembled visually; custom code or external services may still be needed. |
| Agent orchestration | First-class agent roles, tasks, sequential/hierarchical crews, and flows. | Agents and orchestration can be composed in code, offering more direct control over application architecture. | AI agents are nodes inside larger workflows; routing and integration are modeled as workflow nodes. |
| Tool integrations | CrewAI tools and custom Python tools; provider and integration options depend on installed packages and configuration. | Broad integration ecosystem for models, tools, retrievers, and other application components. | Large catalog of application/workflow nodes and integrations; availability depends on n8n and node versions. |
| Workflow and conditional logic | Crew/task sequencing plus flow constructs for more complex agent workflows. | Implemented through code and composition; exact workflow abstraction depends on chosen LangChain components. | Visual branching, triggers, and application-to-application workflow logic. |
| Customization and control | Convenient role/task abstractions; custom behavior can be implemented in Python. | High code-level flexibility and a broad set of building blocks, with more architecture choices to make. | Strong visual operations and integration control; complex custom logic may be less natural than a dedicated code service. |
| Typical use cases | Multi-agent analysis, role-specific task pipelines, and agentic workflows. | Custom LLM applications, agents, retrieval-augmented generation, and model/tool orchestration. | Business process automation, event-triggered integrations, notifications, and visual AI workflows. |
| Main trade-off | Abstractions make role-based collaboration straightforward, but output quality still depends on prompts, models, and validation. | Flexibility supports bespoke applications, but the developer must design and maintain more of the orchestration. | Visual integration and operations are accessible, but Python-specific analysis logic may belong in an external service. |
| Suitability for this project | **Current fit:** the project is already configured as two role-based agents with a sequential task handoff. | Could be a fit if the project needs lower-level orchestration control, richer retrieval, or a more custom Python application design. | Could be a fit around this Python crew for file arrival triggers, approvals, notifications, and other business-system integrations. |

**Why CrewAI is used here:** its role-and-task model matches the existing two-agent analysis: an inventory auditor creates a first result, then a profit analyst receives it as context. Switching frameworks might be justified by a need for different orchestration primitives, more control over application internals, or primarily visual business workflow integration. These approaches can also be combined: for example, n8n can orchestrate a business process around a Python agent service, while CrewAI or LangChain handles the agent application itself.

Official documentation:

- [CrewAI documentation](https://docs.crewai.com/)
- [LangChain documentation](https://docs.langchain.com/oss/python/langchain/overview)
- [n8n documentation](https://docs.n8n.io/)

## Learning outcomes and engineering decisions

This project demonstrates:

- Separating agent responsibilities by business role.
- Passing an earlier task result to a later task through explicit task context.
- Integrating a local Python CSV reader as a custom agent tool.
- Keeping the workflow declarative in JSONC while placing file handling in Python.
- Distinguishing a model-generated recommendation from deterministic, testable financial calculations.
- Treating provider credentials as local configuration rather than source code.

The small scope keeps the example easy to inspect, but it also makes validation and data quality especially important before extending it to operational use.

## Contributing

Contributions should keep the documentation and configuration aligned with the implementation:

1. Open an issue or describe the intended change before adding new workflow behavior.
2. Keep changes focused and avoid including API keys or confidential inventory data.
3. For changes to the reader, add tests for valid CSV input, missing files, empty files, and invalid or missing columns.
4. For prompt or task changes, verify agent names, task names, sequence, and context references in `crew.jsonc`.
5. Update this README when behavior, configuration, or setup instructions change.
6. Run the relevant local checks and describe what was and was not verified in the pull request.

No automated test suite or contribution-specific tooling is currently configured.
