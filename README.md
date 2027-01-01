# WayfareOS - Multi-Agent AI Travel Planner

An open-source AI travel planner built phase by phase with **Python 3.12**, **`uv`**, **LangGraph**, **MCP**, **Gemini / Groq**, and **Streamlit**. Turn a natural-language trip request into a structured, reviewable travel briefing covering flights, hotels, weather, budget feasibility, and a day-by-day itinerary with persistent thread memory.

All three versions are available in one evolving codebase (and tagged in Git as `v1.0.0`, `v2.0.0`, and `v3.0.0`) and can be switched live from the sidebar:

- **V1 (`v1.0.0`):** Direct AviationStack REST + Tavily SDK linear multi-agent planner
- **V2 (`v2.0.0`):** Isolated MCP tool servers (`tavily`, `uvx aviationstack-mcp`, custom OpenWeather FastMCP stdio server) + `weather_agent` + MCP health diagnostics
- **V3 (`v3.0.0`):** Input guardrail, dynamic supervisor routing, budget analyst, resilient double-fallbacks, and Human-in-the-Loop (`interrupt()` / `Command(resume=...)`) draft approval and revision

---

## Architecture (V3)

```mermaid
flowchart TD
    U[Streamlit UI<br/>Dark Glass + White Brochure Card] --> S[supervisor<br/>Guardrail + Dynamic Router]
    S -->|blocked| B[guardrail_blocked]
    S -->|selected agents| F[flight_agent<br/>AviationStack MCP + REST fallback]
    F --> H[hotel_agent<br/>Tavily MCP + SDK fallback]
    H --> W[weather_agent<br/>Local OpenWeather FastMCP stdio]
    W --> BA[budget_agent<br/>Feasibility Analyst]
    BA --> I[itinerary_agent<br/>Structured Markdown Draft]
    I --> HA[human_approval<br/>LangGraph interrupt]
    HA -->|Command resume| R[final_agent<br/>Brochure Plan]
    R --> E[END]
    B --> E
    S -.-> DB[(SQLite default /<br/>Optional PostgreSQL)]
    HA -.-> DB
```

`src/wayfareos/core/` and `src/wayfareos/mcp_servers/` contain **zero** UI imports (`streamlit`).

---

## Key Features

- **Three selectable versions in one app:** Switch between **V3 (Supervisor, Guardrails, HITL)**, **V2 (MCP and weather)**, and **V1 (Direct APIs)** from the sidebar.
- **Multi-provider lazy LLM layer:** Supports **Google Gemini** (`gemini-3.5-flash-lite` verified, including Gemini 3.x content block-list normalization) and **Groq** (`LLM_PROVIDER=gemini|groq`), with positive-int max-token overrides and rate-limit detection.
- **Input guardrail and allowlisted routing:** Travel-domain/safety filter (fail-open on transient format glitches), strict JSON parsing, allowlisted specialist selection, and extracted `trip_constraints`.
- **Isolated MCP integration (`mcp>=1.28,<2`):**
  - `tavily`: remote `streamable_http` MCP + SDK fallback (never logs URLs containing API keys)
  - `aviationstack`: local `uvx aviationstack-mcp` stdio server + REST fallback
  - `weather`: hardened custom OpenWeather `FastMCP` stdio server (`get_current_weather`, `get_forecast`, `timeout=20`, key-safe error handling)
  - Sidebar **Check connections** panel probes each server independently
- **Human-in-the-Loop review:** Pauses at the structured Markdown draft (`# Title`, `## Sections`, `### Day N:`, bold bullet lists), validates non-empty feedback on revision requests, and resumes via `Command(resume=...)`.
- **Clean dark-glass UI without symbol clutter:** Frosted glass cards, white brochure report sheet, tabs (`Itinerary`, `Flights`, `Hotels`, `Weather`, `Budget`, `Working notes`), copy-friendly Markdown expander, and sanitized `.md` export.

---

## Engineering Trade-Offs

| Decision | Choice | Trade-Off / Rationale |
| :--- | :--- | :--- |
| Repo layout | Single evolving `src/wayfareos/` + Git tags (`v1.0.0`, `v2.0.0`, `v3.0.0`) | Zero duplication across versions while keeping milestone snapshots cleanly browsable |
| Persistence | Local SQLite (`data/wayfareos.db`) default + optional PostgreSQL (`DATABASE_URL`) | Works offline with zero external infra; `uv sync --extra postgres` enables Postgres with safe SSL handling (remote hosts only) |
| Async MCP bridge | `run_async[T]()` with `ThreadPoolExecutor` fallback | Avoids global `nest_asyncio` monkey-patching inside Streamlit/event-loop contexts |
| MCP pinning | `mcp>=1.28,<2` (`1.30.0`) | Keeps compatibility with `langchain-mcp-adapters` (0.3.2), which requires `mcp<2` |
| LLM response parsing | `_extract_content_text()` normalizing strings and block lists | Prevents Gemini 3.x structured block dicts from leaking into itineraries or JSON parsing |
| Error & secret hygiene | Redacted errors, server-side logging, boolean-only key readiness UI | Prevents API keys in URLs or tracebacks from reaching the browser or logs |
| Test strategy | 69 offline mocked `pytest` tests + Streamlit `AppTest` | Free, deterministic, fast verification across config, tools, MCP client, graphs, and UI |

---

## Project Structure

```text
WayfareOS/
|-- main.py                           # Thin Streamlit entry point
|-- src/wayfareos/
|   |-- app.py                        # Thin UI orchestrator (V1 / V2 / V3 + HITL)
|   |-- config.py                     # Paths, env presence booleans, SSL, logging
|   |-- components/                   # Styles, sidebar, input, execution plan, results, approval
|   |-- mcp_servers/                  # Custom OpenWeather FastMCP stdio server
|   `-- core/                         # Pure backend (zero streamlit imports)
|       |-- llm.py                    # Lazy Gemini/Groq factory + text/JSON helpers
|       |-- state.py                  # TravelState TypedDict + StateNodeFn Protocol
|       |-- checkpointer.py           # Lazy SQLite / optional PostgreSQL saver
|       |-- mcp_client.py             # Isolated MultiServerMCPClient + sync bridge
|       |-- tools/                    # AviationStack REST parser + Tavily SDK tool
|       |-- agents/                   # supervisor, flight, hotel, weather, budget, itinerary, approval, final
|       `-- graphs/                   # v1_graph.py, v2_graph.py, v3_graph.py
|-- test/                             # Offline unit tests + AppTest smoke tests
|-- .env.example                      # Safe configuration template
|-- development_phases.md             # Completed Phases 0-14 roadmap
|-- pyproject.toml
`-- uv.lock
```

---

## Setup & Configuration

### Prerequisites

- Python `3.12` (managed by `uv`)
- [`uv`](https://docs.astral.sh/uv/) (also provides `uvx` for `aviationstack-mcp`)
- API keys for **Gemini** (or **Groq**), **AviationStack**, **Tavily**, and **OpenWeather**

### Install

```bash
uv sync

# Optional: enable PostgreSQL checkpointing
uv sync --extra postgres
```

### Environment Variables

```bash
cp .env.example .env
```

```env
LLM_PROVIDER=gemini

GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_MAX_TOKENS=

# Optional alternative provider
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b
GROQ_MAX_TOKENS=900

AVIATIONSTACK_API_KEY=your_aviationstack_api_key
TAVILY_API_KEY=your_tavily_api_key
OPENWEATHER_API_KEY=your_openweather_api_key

DEFAULT_ORIGIN_IATA=DEL
DATABASE_URL=
```

---

## Run the App

```bash
uv run streamlit run main.py
```

Open `http://localhost:8501`. Use the sidebar to switch versions (`V3`, `V2`, `V1`), check API key readiness, probe MCP servers with **Check connections**, or reset your session with **New trip**.

---

## Quality Gates

```bash
grep -rn "streamlit" src/wayfareos/core/ src/wayfareos/mcp_servers/ || echo "CLEAN"
uv run ruff format --check .
uv run ruff check .
uv run ty check
uv run pytest -v
```

---

## Version History

- **V1 (`v1.0.0`, Phases 0-5):** Core multi-agent travel planner (REST flights, Tavily hotels, SQLite/Postgres, Streamlit)
- **V2 (`v2.0.0`, Phases 6-9):** MCP integration (`weather` FastMCP server, `uvx aviationstack-mcp`, remote Tavily MCP, health panel)
- **V3 (`v3.0.0`, Phases 10-14):** Input guardrail, dynamic supervisor routing, budget analyst, HITL approval UI, Gemini + Groq multi-provider support

## Optional Next Steps

- GitHub Actions workflow running `ruff format --check`, `ruff check`, `ty check`, and `pytest`
- Demo screenshots or short GIF in `README.md`
- Automated guardrail and itinerary formatting eval suite

---

## License

See [LICENSE](LICENSE).
