# WayfareOS — Multi-Agent AI Travel Planner

An open-source AI travel planner built phase by phase with **Python 3.12**, **`uv`**, **LangGraph**, and **Streamlit**. Turn a natural-language trip request into live flight insights, hotel suggestions, and a day-by-day itinerary with persistent thread memory.

> **Current milestone:** **`v1.0.0`** (Phases 0–5 complete). See [development_phases.md](development_phases.md) for the upcoming **V2 (MCP)** and **V3 (Supervisor, Guardrails, Budget & HITL)** roadmap.

---

## Architecture (V1)

```mermaid
flowchart LR
    U[Streamlit UI<br/>main.py + app.py] --> G[LangGraph V1 Workflow<br/>v1_graph.py]
    G --> F[flight_agent<br/>AviationStack REST + IATA parser]
    F --> H[hotel_agent<br/>Tavily Search SDK]
    H --> I[itinerary_agent<br/>Groq LLM]
    I --> R[final_agent<br/>Groq LLM - 6 sections]
    G -.-> DB[(SQLite default /<br/>Optional PostgreSQL)]
```

`src/wayfareos/core/` has **zero** UI imports (`streamlit`), so the entire backend can be tested offline or reused behind another API/UI.

---

## Features (V1)

- **Natural-language flight lookup:** AviationStack REST API + `airportsdata`/`pycountry` route parser (`DEL`, `NRT`, city/country names, global queries, alias collision protection for codes like `USA`)
- **Hotel research:** Lazy Tavily SDK search with 300-char word-boundary snippets
- **Sequential LangGraph workflow:** `flight_agent → hotel_agent → itinerary_agent → final_agent`
- **Persistent threads:** Local **SQLite** checkpointer (`data/wayfareos.db`) by default, optional **PostgreSQL** via `DATABASE_URL`
- **Streamlit UI:** Quick-prompt presets (`Japan Trip`, `Dubai Trip`, `Thailand Trip`, `Global Flights`), multi-tab results (`Travel Plan`, `Flights`, `Hotels`, `Draft Itinerary`), copy-friendly Markdown expander, sanitized `.md` export, boolean-only key readiness sidebar, and `Start New Trip` reset
- **Rate-limit resilience:** Configurable `GROQ_MODEL` + optional `GROQ_MAX_TOKENS` override and friendly HTTP 429 error guidance

---

## Engineering Trade-Offs

| Decision | Choice | Why |
| :--- | :--- | :--- |
| Dependency & env manager | `uv` + `src/` layout | Fast reproducible lockfile (`uv.lock`) and clean import boundaries |
| Default checkpointer | SQLite (`data/wayfareos.db`) + optional Postgres | Zero external DB required to run locally or test; `uv sync --extra postgres` enables PostgreSQL |
| Client & DB lifecycle | Lazy getters keyed on env config | No import-time side effects; safe `pytest` isolation with `monkeypatch` |
| Error handling | Sanitized UI messages + server-side logging | Prevents leaking API keys in request URLs or stack traces |
| `llm_calls` tracking | Incremented only on actual LLM calls | Avoids inflating counts on non-LLM tool nodes (`flight_agent`, `hotel_agent`) |
| Test strategy | Offline mocked `pytest` + Streamlit `AppTest` | Zero live API spend and deterministic CI checks |

---

## Project Structure

```text
WayfareOS/
├── main.py                      # Thin Streamlit entry point
├── src/wayfareos/
│   ├── app.py                   # Thin Streamlit orchestrator
│   ├── config.py                # Paths, env status booleans, SSL & logging helpers
│   ├── components/              # Sidebar, planner input, results view
│   └── core/                    # Pure backend (ZERO streamlit imports)
│       ├── llm.py               # Lazy ChatGroq factory + rate-limit helper
│       ├── state.py             # TravelState TypedDict & StateNodeFn Protocol
│       ├── checkpointer.py      # Lazy SQLite / optional PostgreSQL checkpointer
│       ├── tools/               # flight_tool.py, hotel_tool.py
│       ├── agents/              # flight, hotel, itinerary, final nodes
│       └── graphs/              # v1_graph.py
├── test/                        # Offline unit tests + AppTest smoke tests
├── .env.example                 # Safe configuration template
├── development_phases.md        # Living V1 -> V2 -> V3 roadmap
├── pyproject.toml
└── uv.lock
```

---

## Setup & Configuration

### Prerequisites

- Python `3.12` (managed automatically by `uv`)
- [`uv`](https://docs.astral.sh/uv/)
- API keys for **Groq**, **AviationStack**, and **Tavily** *(OpenWeather is used starting in V2)*

### Install Dependencies

```bash
uv sync

# Optional: enable PostgreSQL checkpointing
uv sync --extra postgres
```

### Environment Variables

```bash
cp .env.example .env
```

Fill in `.env`:

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b
GROQ_MAX_TOKENS=800

AVIATIONSTACK_API_KEY=your_aviationstack_api_key
TAVILY_API_KEY=your_tavily_api_key
OPENWEATHER_API_KEY=your_openweather_api_key

DEFAULT_ORIGIN_IATA=DEL
DATABASE_URL=
```

> **Groq free-tier tip:** Models with tight output-tokens-per-minute (OTPM) limits (such as `qwen/qwen3.8-27b` at 1,000 OTPM) can hit HTTP 429 on back-to-back calls if `GROQ_MAX_TOKENS` is unset. Set `GROQ_MAX_TOKENS=700` or use a model with lower token overhead (for example `openai/gpt-oss-120b` or `openai/gpt-oss-20b` if enabled on your account).

---

## Run the App

```bash
uv run streamlit run main.py
```

Open `http://localhost:8501` in your browser.

---

## Quality Gates

```bash
grep -rn "streamlit" src/wayfareos/core/ || echo "CLEAN"
uv run ruff format --check .
uv run ruff check .
uv run ty check
uv run pytest -v
```

---

## Roadmap

- **V1 (`v1.0.0`, Phases 0–5):** ✅ Core multi-agent travel planner (REST flights + Tavily hotels + SQLite/Postgres + Streamlit)
- **V2 (`v2.0.0`, Phases 6–9):** ⏳ MCP integration (`weather` FastMCP server, `uvx aviationstack-mcp`, remote Tavily MCP, health panel)
- **V3 (`v3.0.0`, Phases 10–14):** ⏳ Input guardrail, dynamic supervisor routing, budget agent, and Human-in-the-Loop approval UI

---

## License

See [LICENSE](LICENSE).
