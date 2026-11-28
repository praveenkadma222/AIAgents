# AI Agent — Code Reviewer for .NET + Angular

Interactive AI agent that reviews .NET (ASP.NET Core / C#) and Angular codebases.
Given a **component name, service name, controller, or route**, it produces:

| Output | Format | Command |
|---|---|---|
| Entire dependency trace (component → service → pipe → child component → lazy module; controller → service → repository → DbContext) | **Text** (indented tree with file paths) | `review` / `deps` |
| Business-logic conditions (`if/else`, `switch`, ternary, guards, LINQ, JS `filter`, `*ngIf`...) | **Plain text** with file + line numbers | `review` / `logic` |
| The same conditions as a **Mermaid flowchart** | **Graph** | `graph` / `logic` |
| Dependency graph as **Graphviz DOT** / **PlantUML** | Diagram source | `dot` / `puml` |
| **Consolidated summaries** — ONE `backend_summary.md` + ONE `frontend_summary.md`, each entity with its conditions and a condition flowchart | Markdown + graph | `summary` |
| Per-component Markdown report | `.md` file | `report <name>` |
| LLM-written review with severity-tagged findings | Markdown | `llm` |

This project is the **agent engine + CLI**. The MCP server lives in the sibling
project `../mcp_server` (for Claude Desktop / OpenCode / VS Code Copilot Chat).

Pure Python 3.8+ stdlib — no pip packages required.

---

## Structure

```text
ai_agent/
├── run_agent.py                  # CLI entry point
├── config/agent_config.json      # reports dir, trace depth, LLM settings
├── src/code_review_agent/
│   ├── core/
│   │   ├── codebase.py           # indexer: snippets, symbols, routes, lookup
│   │   ├── dep_tree.py           # recursive dependency tracer + text tree
│   │   ├── logic.py              # business-logic condition extraction
│   │   ├── diagrams.py           # Mermaid / Graphviz DOT / PlantUML
│   │   └── report.py             # orchestration: review, diagrams, reports, summaries
│   ├── llm/reviewer.py           # OpenAI-compatible reviewer + payload builder
│   ├── cli/app.py                # interactive agent loop
│   ├── config.py                 # config loader
│   └── utils/text.py             # shared helpers
├── samples/sample_app/           # demo repo (Angular order-list + lazy admin + ASP.NET Orders API)
├── tests/test_agent.py           # unit tests (unittest)
├── outputs/reports/              # default output for reports & summaries
└── pyproject.toml                # optional pip packaging
```

The **MCP server** project (for Copilot Chat / Claude Desktop / OpenCode):

```text
../mcp_server/
├── run_mcp_server.py
├── src/code_review_mcp/server.py
├── integrations/vscode-mcp.json
├── tests/test_mcp.py
└── README.md
```

---

## Quick start

```text
python run_agent.py
```

Chat commands:

```text
agent> root D:\source\MyApp          <- repo root (Angular + .NET or either)
agent> routes                        <- all discovered routes
agent> review /orders                <- review by Angular route
agent> review api/orders             <- review by Web API route
agent> review OrdersController       <- review by class name
agent> review /admin                 <- lazy-loaded route (loadChildren)
agent> summary                       <- ONE backend_summary.md + ONE frontend_summary.md
agent> summary backend               <- only the backend summary
agent> report OrderListComponent     <- per-component Markdown report
agent> deps IOrderRepository         <- dependency tree only
agent> logic OrderService            <- conditions (text + graph) only
agent> dot OrderListComponent        <- Graphviz DOT graph
agent> puml OrderListComponent       <- PlantUML diagram
agent> llm CustomerService           <- LLM review only
agent> exit
```

One-shot / CI, try it on the bundled sample:

```text
python run_agent.py --root samples\sample_app --query "/orders" --no-llm
python run_agent.py --root samples\sample_app --query OrdersController --out D:\reports
```

Tests: `python -m unittest discover -s tests`

> Reports and summaries are written to `outputs/reports` **inside this agent
> project** (never inside the codebase being reviewed). Pass `--out` to override.

---

## Sample output (`summary`)

`backend_summary.md` — one section per class, conditions + flowchart:

```markdown
### OrdersController  `Backend/Controllers/OrdersController.cs`
*kind:* cs-controller | *conditions:* 5

Conditions:
- line 38 **[if]** order.Status == "SHIPPED" || order.Amount > 50000
  - then: return BadRequest("Order cannot be cancelled");

```mermaid
flowchart TD
    START([Start])
    C1{"if: customerId &lt;= 0"}
    START -->|OrdersController line 21| C1
    ...
```

---

## LLM review setup (optional)

Copy `.env.example` → `.env`, or set env vars (works with OpenAI, Azure OpenAI,
Ollama, LM Studio, OpenRouter):

```bat
set OPENAI_API_KEY=sk-...
set OPENAI_MODEL=gpt-4o-mini
set OPENAI_BASE_URL=https://api.openai.com/v1   :: optional
```

Tuning lives in `config/agent_config.json`. Without a key, everything else
works fully offline.
