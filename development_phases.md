# WayfareOS — Phased Implementation Plan (v1 → v2 → v3)

> **Goal:** Reference project `/home/parmanand/Downloads/tripmate` ke teeno versions (**v1**, **v2**, **v3**) ka clean, modular, interview-explainable Streamlit + Python + `uv` implementation **WayfareOS** mein banana — **ek verified phase ek time par**.
>
> **Core Rule:** Phase N verify (format, lint, type check, pytest, `core/` UI-free check, `git status`) hone ke baad hi Phase N+1 start hoga.

---

## 1. Version Parity Matrix (TripMate → WayfareOS)

| Capability | Reference `tripmate/` | WayfareOS Target |
| :--- | :--- | :--- |
| **Stack & UI** | FastAPI + Jinja2 + HTML/CSS/JS + `pip` | **Python 3.12+ + `uv` + Streamlit** (`src/` layout) |
| **V1 — Core Multi-Agent** | Linear LangGraph (`flight → hotel → itinerary → final`), AviationStack REST + `airportsdata`/`pycountry`, Tavily SDK, Groq, Postgres checkpointer | Phases 0–5 (`tag: v1.0.0`) — Lazy clients, SQLite default checkpointer (+ optional Postgres) |
| **V2 — MCP Integration** | Adds `weather_agent`, `MultiServerMCPClient` (Tavily HTTP MCP, `uvx aviationstack-mcp` stdio, custom OpenWeather FastMCP stdio) | Phases 6–9 (`tag: v2.0.0`) — Isolated per-server loading, timeouts, safe sync bridge, MCP health panel |
| **V3 — Supervisor, Guardrails & HITL** | Adds `supervisor` guardrail & dynamic routing, `budget_agent`, `human_approval` (`interrupt` / `Command(resume=...)`), graceful fallbacks | Phases 10–14 (`tag: v3.0.0`) — Allowlisted routing, budget analyst, HITL review & revision UI |

---

## 2. Reference Findings & Fixes Built Into WayfareOS

Reference code (`/home/parmanand/Downloads/tripmate/{v1,v2,v3}`) inspect karne par ye issues mile jo WayfareOS mein **by design** fix kiye jayenge:

1. **No Import-Time Side Effects:** Reference `backend.py`, `mcp_client.py`, aur `flight_tool.py` import hote hi `load_dotenv()`, SSL env setup, `ChatGroq(...)`, `TavilyClient(...)`, aur `psycopg.connect(...)` chala dete hain. WayfareOS mein sab explicit helpers / lazy getters (`if _client is None:`) ke andar rahega.
2. **Database Flexibility & SSL Safety:** Reference hamesha Render Postgres URL maangta hai aur `sslmode=require` force karta hai (local Postgres pe fail ho jata hai). WayfareOS default mein local **SQLite** checkpointer (`langgraph-checkpoint-sqlite`) use karega; `DATABASE_URL` set hone par optional **PostgreSQL** (`langgraph-checkpoint-postgres`) support milega — aur `sslmode=require` sirf non-local hosts par lagega.
3. **Configurable LLM Model:** Hardcoded `"llama-3.3-70b-versatile"` ki jagah `GROQ_MODEL` env variable (Phase 3 mein API key available hone par live model availability verify karenge).
4. **Accurate `llm_calls` Counter:** Reference `v1` mein `flight_agent`/`hotel_agent` bina LLM call ke `llm_calls` badhate the; `v2`/`v3` mein `weather_agent` LLM (`extract_destination`) call karke bhi count nahi badhata tha. WayfareOS sirf actual LLM invocations count karega.
5. **Safer Weather MCP Server & HTTP Calls:** `v2` weather server mein timeout aur `raise_for_status()` missing tha (`v3` mein add hua). WayfareOS mein shuru se `timeout=20`, `raise_for_status()`, consistent keys (`temperature_c`, `condition`), aur sanitized error messages honge.
6. **Flight Data Quality Note:** Reference `v2`/`v3` `aviation_mcp_call("list_airports")` / `list_airlines` se raw dump `[:3000]` truncate karte the. WayfareOS mein MCP tool arguments / route filtering improve karenge (aur live pricing unavailable hone par clear note + optional V1 REST fallback option rakhenge).
7. **Secrets & Logging Hygiene:** Tavily MCP URL mein `?tavilyApiKey=...` query string hoti hai — full URL kabhi print/log nahi karenge. Errors server-side log honge; Streamlit UI mein friendly messages jayenge.
8. **Async Bridge Without Fragile Global Patches:** Reference `app.py` mein `nest_asyncio.apply()` use hota tha. WayfareOS mein MCP async calls ek clean dedicated sync-runner helper se chalenge (UI thread-safe, bina global event-loop mutation ke).
9. **Offline, Free Unit Tests:** Reference mein unit tests nahi the (`v1/test.py` manual script tha). WayfareOS mein har phase ke liye mocked `pytest` tests honge (`tmp_path`, `monkeypatch`, fake LLM/MCP) — zero live API calls, zero runtime folder pollution.
10. **Python Version Compatibility:** System par `uv 0.14.0` aur `Python 3.14.4` detected hain. Phase 0 mein `pyproject.toml` aur `uv` ke saath verify karenge ki sab dependencies (especially `pydantic-core`, `langgraph`, `mcp`, `streamlit`) 3.14 wheels support karti hain ya project ko `uv` ke through **Python 3.12 / 3.13** par pin karna better hai.

---

## 3. Target Architecture (`src/` Layout)

> **Recommended Default (Option A — Single Evolving Repo + Git Tags):**
> `phased-python-builder` standard ke hisaab se ek clean `uv` project with `src/wayfareos/` aur milestone tags `v1.0.0`, `v2.0.0`, `v3.0.0`. Zero code duplication aur clean Git progression.
> *(Agar aap teeno versions ko `tripmate/` ki tarah alag runnable folders `v1/`, `v2/`, `v3/` mein side-by-side rakhna chahte hain, to Phase 0 start karne se pehle bata dena — hum isi roadmap ko `uv` workspace layout mein adapt kar denge.)*

```text
/home/parmanand/Desktop/WayfareOS/
├── main.py                              # Thin entry point calling run_app()
├── pyproject.toml                       # uv project metadata, deps, ruff/ty/pytest config
├── uv.lock                              # Reproducible lockfile (committed)
├── .python-version                      # Pinned Python version (e.g. 3.12 or 3.13)
├── .env                                 # Real secrets (gitignored — NEVER committed)
├── .env.example                         # Safe template with empty placeholders
├── .gitignore                           # Ignores .env, data/, *.db, caches, .venv
├── README.md                            # Setup, architecture, trade-offs, run guide
├── development_phases.md                # This living phase roadmap
├── src/wayfareos/
│   ├── __init__.py
│   ├── app.py                           # Thin Streamlit orchestrator (UI only)
│   ├── config.py                        # BASE_DIR, Paths, env helpers, SSL & logging
│   ├── components/                      # Reusable Streamlit UI components
│   │   ├── __init__.py
│   │   ├── sidebar.py                   # Status, MCP health (V2+), thread reset, settings
│   │   ├── planner_input.py             # Prompt input + quick-prompt buttons
│   │   ├── execution_plan.py            # Supervisor chips & guardrail badge (V3)
│   │   ├── results_view.py              # Tabs (Summary/Flights/Hotels/Weather/Budget) + Copy/Export
│   │   └── approval_panel.py            # HITL Approve / Revise form (V3)
│   ├── mcp_servers/                     # Standalone local MCP servers (V2+)
│   │   ├── __init__.py
│   │   └── weather_server.py            # Custom OpenWeather FastMCP stdio server
│   └── core/                            # PURE BACKEND — ZERO streamlit imports!
│       ├── __init__.py
│       ├── llm.py                       # Lazy ChatGroq client + JSON extraction helper
│       ├── state.py                     # TravelState TypedDict (evolves V1 → V2 → V3)
│       ├── checkpointer.py              # Lazy SQLite (default) / optional Postgres saver
│       ├── mcp_client.py                # Isolated MultiServerMCPClient + sync runner (V2+)
│       ├── tools/
│       │   ├── __init__.py
│       │   ├── flight_tool.py           # AviationStack REST + airportsdata/pycountry parser (V1)
│       │   └── hotel_tool.py            # Lazy Tavily SDK search (V1)
│       ├── agents/
│       │   ├── __init__.py
│       │   ├── supervisor.py            # Input guardrail + dynamic routing (V3)
│       │   ├── flight_agent.py          # Flight specialist (REST in V1 → MCP + fallback in V2/V3)
│       │   ├── hotel_agent.py           # Hotel specialist (SDK in V1 → MCP + fallback in V2/V3)
│       │   ├── weather_agent.py         # Weather + forecast specialist (V2+)
│       │   ├── budget_agent.py          # Budget feasibility analyst (V3)
│       │   ├── itinerary_agent.py       # Draft/full itinerary generator
│       │   ├── approval_agent.py        # HITL interrupt() node (V3)
│       │   └── final_agent.py           # Polished final response formatter
│       └── graphs/
│           ├── __init__.py
│           ├── v1_graph.py              # Linear graph (V1)
│           ├── v2_graph.py              # + weather_agent & MCP (V2)
│           └── v3_graph.py              # + supervisor, guardrail, budget, HITL (V3)
└── test/
    ├── conftest.py                      # Shared fake LLM, temp DB, env fixtures
    └── core/                            # Offline mocked unit tests matching core/
```

> **Note:** Phase 0 mein sirf Phase 0 ke files aur dependencies add honge — baaki folders/files sirf us phase mein banenge jab unki zaroorat hogi.

---

## 4. Environment Variables (`.env.example`)

Kabhi real API keys chat, logs, ya git mein print/commit nahi karni hain.

| Variable | Required From | Purpose |
| :--- | :--- | :--- |
| `GROQ_API_KEY` | Phase 3 (V1) | Groq LLM inference (`ChatGroq`) |
| `GROQ_MODEL` | Phase 3 (V1) | Optional override for model name (verified before pinning) |
| `AVIATIONSTACK_API_KEY` | Phase 1 (V1) | AviationStack REST & MCP (`AVIATION_STACK_API_KEY` alias bhi support hoga V2 mein) |
| `TAVILY_API_KEY` | Phase 2 (V1) | Tavily hotel/web search SDK & remote HTTP MCP |
| `OPENWEATHER_API_KEY` | Phase 6 (V2) | Custom OpenWeather FastMCP server |
| `DEFAULT_ORIGIN_IATA` | Phase 1 (V1) | Default origin airport jab user sirf destination bataye (e.g. `DEL` ya `DAC`) |
| `DATABASE_URL` | Optional (Phase 3+) | Set hone par PostgreSQL checkpointer; blank hone par local `data/wayfareos.db` SQLite |

---

## 5. Phased Implementation Roadmap (Phases 0 → 14)

### Overview Table

| Phase | Milestone | Title | Key Dependencies Added | Status |
| :--- | :--- | :--- | :--- | :--- |
| **0** | Foundation | `uv` Setup, Config, Logging & Dev Gates | `python-dotenv`, `certifi`; dev: `pytest`, `ruff`, `ty` | ⏳ Pending |
| **1** | **V1** | Flight Tool (AviationStack REST + NLP Route Parser) | `requests`, `airportsdata`, `pycountry` | ⏳ Pending |
| **2** | **V1** | Hotel Tool (Lazy Tavily SDK Search) | `tavily-python` | ⏳ Pending |
| **3** | **V1** | LangGraph V1 Workflow & Lazy Checkpointer | `langgraph`, `langchain-core`, `langchain-groq`, `langgraph-checkpoint-sqlite` *(opt extra: `postgres`)* | ⏳ Pending |
| **4** | **V1** | Streamlit V1 UI & Components | `streamlit` | ⏳ Pending |
| **5** | **V1** | V1 Verification, README & `v1.0.0` Gate | *(none)* | ⏳ Pending |
| **6** | **V2** | Custom OpenWeather FastMCP Server | `mcp` | ⏳ Pending |
| **7** | **V2** | Isolated Multi-Server MCP Client & Sync Bridge | `langchain-mcp-adapters` | ⏳ Pending |
| **8** | **V2** | LangGraph V2 Workflow (MCP + Weather Agent) | *(none)* | ⏳ Pending |
| **9** | **V2** | Streamlit V2 UI (Weather & MCP Health) & `v2.0.0` Gate | *(none)* | ⏳ Pending |
| **10** | **V3** | Input Guardrail & Supervisor Dynamic Routing | *(none)* | ⏳ Pending |
| **11** | **V3** | Budget Analyst Agent & Graceful MCP Fallbacks | *(none)* | ⏳ Pending |
| **12** | **V3** | Human-in-the-Loop (`interrupt` / `Command(resume=...)`) | *(none)* | ⏳ Pending |
| **13** | **V3** | Streamlit V3 UI (Execution Plan, Tabs & HITL Panel) | *(optional export pkg if needed, e.g. `fpdf2`)* | ⏳ Pending |
| **14** | **V3** | Final QA, Trade-Offs Docs & `v3.0.0` Close-Out | *(none)* | ⏳ Pending |

---

### Detailed Phase Breakdown

#### Phase 0 — Foundation (`uv`, Config, Logging, Dev Gates)
- **Goal:** Clean, reproducible `uv` `src/` skeleton with zero import-time side effects and working quality gates.
- **Files:** `pyproject.toml`, `uv.lock`, `.python-version`, `.env.example`, `.gitignore` (add `data/`, `uploads/`, `chroma_db/`, `*.db`, `*.sqlite*`, `.env.*` except `.env.example`), `src/wayfareos/__init__.py`, `src/wayfareos/config.py` (`BASE_DIR`, `DATA_DIR`, `DATABASE_URL`, `ensure_directories()`, `configure_ssl()`, `setup_logging()`, boolean env-status helper), `src/wayfareos/core/__init__.py`, `test/conftest.py`, `test/core/test_config.py`.
- **Verify:** Python version compatibility, `uv sync`, `config.py` has no side effects on import, `test_config.py` passes offline, `ruff`/`ty`/`pytest` all green.

---

#### VERSION 1 — Core Multi-Agent Travel Planner (`tag: v1.0.0`)

##### Phase 1 — Flight Tool (AviationStack REST + NLP Route Parser)
- **Goal:** TripMate `v1/tools/flight_tool.py` parity — natural-language query se origin/destination IATA parse karke AviationStack live flights fetch karna.
- **Files:** `src/wayfareos/core/tools/__init__.py`, `src/wayfareos/core/tools/flight_tool.py`, `test/core/test_flight_tool.py`.
- **Key Features:** `COUNTRY_ALIASES`, `COUNTRY_MAIN_AIRPORT`, `CITY_MAIN_AIRPORT`, `resolve_location_to_iata()`, `parse_route()` (`from X to Y`, `to Y from X`, direct IATA, global flights, single destination → `DEFAULT_ORIGIN_IATA`), `format_flight()`, `search_flights()` with `timeout=20` and friendly errors.
- **Tests (mocked):** Route parsing edge cases, alias lookup, missing API key message, HTTP error/timeout handling, empty flight list pricing note, mocked JSON formatting.

##### Phase 2 — Hotel Tool (Lazy Tavily SDK Search)
- **Goal:** TripMate `v1/tools/tavily_tool.py` parity with lazy client initialization.
- **Files:** `src/wayfareos/core/tools/hotel_tool.py`, `test/core/test_hotel_tool.py`.
- **Key Features:** Lazy `get_tavily_client()`, `max_results=5`, 300-char word-boundary snippet cap, clean markdown list formatting, friendly fallback message when key missing or API fails.
- **Tests (mocked):** Missing key, snippet truncation, API exception handling, markdown formatting.

##### Phase 3 — LangGraph V1 Workflow & Lazy Checkpointing
- **Goal:** Complete UI-free multi-agent backend for V1: `START → flight_agent → hotel_agent → itinerary_agent → final_agent → END`.
- **Files:**
  - `src/wayfareos/core/llm.py` (lazy `ChatGroq`, configurable `GROQ_MODEL`)
  - `src/wayfareos/core/state.py` (`TravelState` `TypedDict`)
  - `src/wayfareos/core/checkpointer.py` (lazy SQLite default `SqliteSaver` under `data/wayfareos.db`; optional `PostgresSaver` when `DATABASE_URL` is configured, safe `sslmode` handling)
  - `src/wayfareos/core/agents/{__init__.py,flight_agent.py,hotel_agent.py,itinerary_agent.py,final_agent.py}`
  - `src/wayfareos/core/graphs/{__init__.py,v1_graph.py}` (`build_v1_graph(checkpointer, ...)`, `run_travel_agent(user_input, thread_id=None)`)
  - `test/core/test_v1_graph.py`
- **Key Fixes:** Accurate `llm_calls` (only increments when LLM is invoked), `thread_id` passed through `RunnableConfig` (no mutable globals), 6-section final response (`Trip Summary`, `Flight Information`, `Hotel Suggestions`, `Day-by-Day Itinerary`, `Estimated Budget`, `Final Recommendations`).
- **Tests (mocked):** Full graph traversal with fake LLM + mocked flight/hotel tools + `tmp_path` SQLite checkpointer, thread persistence, `llm_calls` exact count.

##### Phase 4 — Streamlit V1 UI & Components
- **Goal:** TripMate V1 ke FastAPI/HTML UI ka clean Streamlit replacement.
- **Files:** `main.py`, `src/wayfareos/app.py`, `src/wayfareos/components/{__init__.py,sidebar.py,planner_input.py,results_view.py}`.
- **Key Features:** Hero header & online/key-readiness indicator (booleans only), quick-prompt buttons (`Japan Trip`, `Dubai Trip`, `Thailand Trip`, `Global Flights`), spinner during generation, formatted Markdown plan + expandable Flight/Hotel/Draft tabs, Thread ID display + `New Trip` reset button, Download `.md` button (plus copy-friendly code/text block), friendly error banners.
- **Verify:** `grep -rn "streamlit" src/wayfareos/core/` returns clean + manual Streamlit launch smoke test.

##### Phase 5 — V1 Verification, README & `v1.0.0` Gate
- **Goal:** V1 fully verified, documented, committed, and optionally tagged `v1.0.0`.
- **Checks:** `ruff format --check .`, `ruff check .`, `ty check`, `pytest -v`, `core/` UI-free check, `git status` & `git ls-files` secret audit, manual end-to-end trip test (live keys present hon to), `README.md` V1 section.

---

#### VERSION 2 — MCP-Powered Multi-Agent Travel Planner (`tag: v2.0.0`)

##### Phase 6 — Custom OpenWeather FastMCP Server
- **Goal:** TripMate `v2`/`v3` `custom_weather_mcp_server.py` ka hardened version.
- **Files:** `src/wayfareos/mcp_servers/__init__.py`, `src/wayfareos/mcp_servers/weather_server.py`, `test/core/test_weather_server.py`.
- **Key Features:** `FastMCP("Weather MCP Server")`, `get_current_weather(city)` & `get_forecast(city)` (first 5 three-hour entries), `timeout=20`, `raise_for_status()`, empty city validation, consistent keys (`temperature_c`, `condition`), explicit `transport="stdio"`.
- **Tests (mocked):** Valid current weather & forecast responses, empty city `ValueError`, missing API key `RuntimeError`, HTTP 401/404/timeout handling.

##### Phase 7 — Isolated Multi-Server MCP Client & Sync Bridge
- **Goal:** TripMate `v2`/`v3` `mcp_client.py` parity — 3 MCP servers independently load hon.
- **Files:** `src/wayfareos/core/mcp_client.py`, `test/core/test_mcp_client.py`.
- **Key Features:**
  - `tavily`: remote `streamable_http` (`https://mcp.tavily.com/mcp/?tavilyApiKey=...` — **URL never logged**)
  - `aviationstack`: local `stdio` (`shutil.which("uvx")` + `aviationstack-mcp`, supports `AVIATIONSTACK_API_KEY` and `AVIATION_STACK_API_KEY`)
  - `weather`: local `stdio` (`sys.executable` + `weather_server.py`)
  - `_get_server_tool(server_name, tool_name)` — ek broken server doosre ko crash nahi karega
  - `check_mcp_servers()` health diagnostic (returns status + tool names only, no secrets)
  - Thread-safe `run_async(coro)` helper (handles running vs closed event loops cleanly without global `nest_asyncio`)
  - `extract_destination(query)` using lazy `ChatGroq`
- **Tests (mocked):** Isolated server failure doesn't affect others, missing `uvx` readable error, missing tool name error, sync runner works both inside & outside an event loop, destination extraction.

##### Phase 8 — LangGraph V2 Workflow (MCP + Weather Agent)
- **Goal:** Linear 5-agent MCP graph: `START → flight_agent → hotel_agent → weather_agent → itinerary_agent → final_agent → END`.
- **Files:** Update `state.py` (`weather_results`), add `src/wayfareos/core/agents/weather_agent.py`, add MCP mode/adapters in `flight_agent.py` & `hotel_agent.py`, update `itinerary_agent.py` & `final_agent.py` (7 sections incl. `Weather Information` + weather-based travel advice), add `src/wayfareos/core/graphs/v2_graph.py`, add `test/core/test_v2_graph.py`.
- **Key Improvements:** Accurate `llm_calls` (counts `extract_destination`), clear flight-data note (`list_airports`/`list_airlines` limitation + optional REST flight-tool fallback toggle), strict error isolation.
- **Tests (mocked):** Full V2 graph flow, weather agent formatting, single MCP server failure handling, `llm_calls` count.

##### Phase 9 — Streamlit V2 UI (Weather & MCP Health) & `v2.0.0` Gate
- **Goal:** UI mein Weather tab + sidebar MCP Server Diagnostics panel (`Check MCP Connections` button — tool names & OK/FAIL status only, zero secret values), updated `README.md`, full gates + optional tag `v2.0.0`.

---

#### VERSION 3 — Supervisor, Guardrails, Budget & HITL (`tag: v3.0.0`)

##### Phase 10 — Input Guardrail & Supervisor Dynamic Routing
- **Goal:** TripMate `v3` ka input guardrail + dynamic supervisor router cleanly modularize karna.
- **Files:** Update `state.py` (`guardrail_allowed`, `guardrail_reason`, `selected_agents`, `trip_constraints`, `supervisor_reasoning`, `budget_results`, `approval_request`, `approved`, `human_feedback`, `final_response`), add `src/wayfareos/core/agents/supervisor.py` (guardrail check, strict JSON extraction, allowlisted `KNOWN_AGENTS` / `AGENT_ORDER`, `itinerary_agent` always enforced, fail-open fallback on JSON parse error, `guardrail_blocked_agent`, `route_from_supervisor`, `route_after_agent`), `test/core/test_supervisor.py`.
- **Tests (mocked):** Valid full trip, partial request (e.g. weather-only), off-topic/harmful blocked request, malformed LLM JSON fallback, unknown agent hallucination filtered out by allowlist.

##### Phase 11 — Budget Analyst Agent & Graceful MCP Fallbacks
- **Goal:** Dedicated `budget_agent` aur resilient non-crashing fallbacks across flight/hotel/weather agents.
- **Files:** `src/wayfareos/core/agents/budget_agent.py`, harden MCP `try/except` fallbacks in `flight_agent.py`, `hotel_agent.py`, `weather_agent.py` (clearly labeling non-live guidance & approximate estimates), `test/core/test_budget_agent.py`.
- **Tests (mocked):** Cost categories/feasibility prompt construction, fallback messages when each MCP tool raises an exception.

##### Phase 12 — Human-in-the-Loop (HITL) Approval & Revision Flow
- **Goal:** LangGraph `interrupt()` + `Command(resume=...)` pause/resume cycle with persistent checkpointing.
- **Files:** `src/wayfareos/core/agents/approval_agent.py` (**never** wrap `interrupt()` inside `try/except`!), update `final_agent.py` (applies `approved` / `human_feedback`), add `src/wayfareos/core/graphs/v3_graph.py` (`build_v3_graph`, `_interrupt_payload`, `_serialize_result`, `run_travel_agent`, `resume_travel_agent`), `test/core/test_v3_graph.py`.
- **Tests (mocked):**
  - Blocked prompt stops at `guardrail_blocked` (`requires_approval=False`)
  - Valid prompt pauses at `human_approval` (`requires_approval=True`, returns draft itinerary + `thread_id`)
  - Resuming with `approved=True` produces polished final response
  - Resuming with `approved=False, feedback="..."` incorporates revision feedback into final response
  - Partial routing skips unselected specialist agents

##### Phase 13 — Streamlit V3 UI (Execution Plan, Tabs & HITL Panel)
- **Goal:** Complete interactive Streamlit experience matching (and polishing) TripMate `v3`.
- **Files:** `src/wayfareos/components/execution_plan.py` (Guardrail badge, Supervisor reasoning, selected agent chips), `src/wayfareos/components/approval_panel.py` (`Approve & Generate Final` / `Revise Using Feedback` buttons with non-empty feedback validation on reject), update `results_view.py` (Draft vs Final header, tabs for Summary / Flights / Hotels / Weather / Budget / Itinerary, Copy + Markdown download, optional printable HTML/PDF download), update `app.py` (Streamlit `st.session_state` synced with `thread_id` & `requires_approval`).
- **Verify:** End-to-end manual UI check for: (1) blocked off-topic prompt, (2) valid trip → draft pause → reject with feedback → revised final plan, (3) valid trip → draft pause → approve → final plan, (4) `New Trip` thread reset.

##### Phase 14 — Final QA, Trade-Offs Docs & `v3.0.0` Close-Out
- **Goal:** Production-ready portfolio wrap-up.
- **Deliverables:**
  - Clean `git status` & `git ls-files` audit (zero `.env`, DBs, caches tracked)
  - Green `ruff format --check .`, `ruff check .`, `ty check`, `pytest -v`, `core/` UI-free check
  - Complete `README.md` (overview, V1→V2→V3 Mermaid diagram, setup, `.env` guide, trade-offs table)
  - Optional `v3.0.0` Git tag
  - Optional next steps: GitHub Actions CI (`ruff`/`ty`/`pytest`), demo GIF/screenshots, automated prompt/guardrail eval script

---

## 6. Standard Verification Gate (Every Phase)

```bash
grep -rn "streamlit" src/wayfareos/core/ || echo "CLEAN"
uv run ruff format --check .
uv run ruff check .
uv run ty check
uv run pytest -v
git status -s
```

Har phase complete hone par confirm karenge:
- [ ] Only current phase dependencies added (`pyproject.toml` + `uv.lock`)
- [ ] Zero `streamlit` imports inside `src/wayfareos/core/`
- [ ] Zero import-time API/DB/SSL side effects
- [ ] Mocked unit tests passing offline
- [ ] `ruff format`, `ruff check`, `ty check`, `pytest` all green
- [ ] `development_phases.md` status updated (`✅ Done`)
- [ ] No `.env`, DB files, or secrets staged in `git status`
- [ ] Clean phase commit (`git commit -m "feat(phase-N): ..."`)

---

## 7. Open Decisions Before Phase 0 Starts

1. **Repo Layout:**
   - **Option A (Recommended):** Single evolving `src/wayfareos/` repo with Git tags `v1.0.0`, `v2.0.0`, `v3.0.0` (clean, no duplication).
   - **Option B:** `uv` workspace with side-by-side `v1/`, `v2/`, `v3/` runnable folders (matches `/home/parmanand/Downloads/tripmate/` visually).
2. **Database Checkpointer Default:**
   - **Recommended:** SQLite default (`data/wayfareos.db`) + optional PostgreSQL via `DATABASE_URL`.
   - **Alternative:** PostgreSQL only (requires live Postgres server / Render DB before Phase 3).
3. **Default Origin & Available API Keys:**
   - `DEFAULT_ORIGIN_IATA` kya rakhein? (e.g. `DEL` for India or `DAC` like TripMate)
   - Kaunse keys ready hain? (`GROQ_API_KEY`, `AVIATIONSTACK_API_KEY`, `TAVILY_API_KEY`, `OPENWEATHER_API_KEY` — sirf yes/no batana, key values kabhi share mat karna).
