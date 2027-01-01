# WayfareOS — Multi-Agent AI Travel Planner

An open-source AI travel planner built phase by phase with **Python 3.12**, **`uv`**, **LangGraph**, **MCP**, and **Streamlit**. Turn a natural-language trip request into live flight insights, hotel suggestions, weather forecasts, and a polished day-by-day itinerary with persistent thread memory.

> **Current milestone:** **`v2.0.0`** (Phases 0–9 complete). See [development_phases.md](development_phases.md) for the upcoming **V3 (Supervisor, Guardrails, Budget & HITL)** roadmap.

---

## Architecture (V2)

```mermaid
flowchart LR
    U[Streamlit UI<br/>TripMate Dark Glass + Brochure Card] --> G[LangGraph V2 Workflow<br/>v2_graph.py]
    G --> F[flight_agent<br/>uvx aviationstack-mcp + REST fallback]
    F --> H[hotel_agent<br/>Tavily HTTP MCP + SDK fallback]
    H --> W[weather_agent<br/>Local OpenWeather FastMCP stdio]
    W --> I[itinerary_agent<br/>Groq LLM]
    I --> R[final_agent<br/>Groq LLM - 7 sections]
    G -.-> DB[(SQLite default /<br/>Optional PostgreSQL)]
```

`src/wayfareos/core/` and `src/wayfareos/mcp_servers/` have **zero** UI imports (`streamlit`).

---

## Features (V1 + V2)

- **Workflow mode switcher (sidebar):** Toggle between **`V2 (MCP + Weather)`** (default) and **`V1 (Direct REST/SDK)`**
- **Isolated MCP architecture (`mcp>=1.28,<2`):**
  - **Tavily:** remote `streamable_http` MCP (never logs URLs containing API keys) + SDK fallback
  - **AviationStack:** local `uvx aviationstack-mcp` stdio server + REST fallback (supports both `AVIATIONSTACK_API_KEY` and `AVIATION_STACK_API_KEY`)
  - **Weather:** custom local OpenWeather `FastMCP` stdio server (`get_current_weather`, `get_forecast`) with `timeout=20` and redacted error messages
- **Thread-safe sync bridge:** `run_async[T]()` handles running vs idle event loops cleanly without global `nest_asyncio` patches
- **MCP Health Diagnostics:** Sidebar `Check MCP Connections` button probes each server independently and lists tool names / sanitized errors only
- **TripMate-inspired UI:** Midnight dark-glass layout, hero pill badge, quick-prompt presets, crisp white brochure-style result card, `Travel Plan` / `Flights` / `Hotels` / `Weather` / `Draft Notes` tabs, copy-friendly Markdown, and sanitized `.md` export
- **Persistent threads:** Local **SQLite** (`data/wayfareos.db`) by default; optional **PostgreSQL** via `DATABASE_URL`

---

## Setup & Configuration

### Prerequisites

- Python `3.12` (managed by `uv`)
- [`uv`](https://docs.astral.sh/uv/) (provides `uvx` for `aviationstack-mcp`)
- API keys for **Groq**, **AviationStack**, **Tavily**, and **OpenWeather**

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

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b
GROQ_MAX_TOKENS=900

AVIATIONSTACK_API_KEY=your_aviationstack_api_key
TAVILY_API_KEY=your_tavily_api_key
OPENWEATHER_API_KEY=your_openweather_api_key

DEFAULT_ORIGIN_IATA=DEL
DATABASE_URL=
```

> **Note:** On Groq accounts where classification models like `meta-llama/llama-prompt-guard-2-22m` appear alongside chat models, pick a chat-capable model such as `openai/gpt-oss-120b`.

---

## Run the App

```bash
uv run streamlit run main.py
```

Open `http://localhost:8501`. Open the sidebar to check API key flags, run **Check MCP Connections**, switch V1/V2 mode, or reset your trip thread.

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

## Roadmap

- **V1 (`v1.0.0`, Phases 0–5):** ✅ Core multi-agent travel planner (REST flights + Tavily hotels + SQLite/Postgres + Streamlit)
- **V2 (`v2.0.0`, Phases 6–9):** ✅ MCP integration (`weather` FastMCP server, `uvx aviationstack-mcp`, remote Tavily MCP, health panel)
- **V3 (`v3.0.0`, Phases 10–14):** ⏳ Input guardrail, dynamic supervisor routing, budget agent, and Human-in-the-Loop approval UI

---

## License

See [LICENSE](LICENSE).
