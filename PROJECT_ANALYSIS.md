# TripMate AI - Project Analysis

## 1. Project Summary

TripMate AI is a web-based, multi-agent travel planning application. A user enters a natural-language request such as:

> Plan a complete 7-day Japan trip from India under 2 lakhs.

The application then:

1. Searches for live flight/status information.
2. Searches for hotel recommendations.
3. Creates a day-by-day itinerary with an AI model.
4. Produces a polished final travel response.
5. Returns the complete plan to the browser and optionally exports it as PDF.

The project combines FastAPI, LangGraph, LangChain, Groq, MCP servers, AviationStack, Tavily, and PostgreSQL.

---

## 2. Technology Stack

| Area | Technology |
|---|---|
| Web framework | FastAPI |
| Frontend | HTML, CSS, JavaScript |
| Agent orchestration | LangGraph |
| LLM framework | LangChain |
| AI model | Groq, `openai/gpt-oss-20b` |
| Flight data | AviationStack REST API |
| Hotel search | Tavily through MCP |
| MCP integration | `langchain-mcp-adapters` |
| Persistent state | PostgreSQL with `PostgresSaver` |
| Markdown rendering | `marked.js` |
| PDF export | `html2pdf.js` |
| ASGI server | Uvicorn |

The Python dependencies are listed in [requirements.txt](requirements.txt).

---

## 3. Repository Structure

```text
TripMate-AI---A-Multi-Agent-Travel-Planner-with-LangGraph-And-MCP/
|-- app.py                 FastAPI application and API endpoints
|-- backend.py             LangGraph workflow and PostgreSQL checkpointer
|-- mcp_client.py          MCP client for Tavily, AviationStack, and weather
|-- mcp_client_test.py     Small Tavily-only MCP integration example
|-- test.py                MCP tool discovery entry point
|-- tools/
|   |-- __init__.py
|   `-- flight_tool.py      Flight route parsing and AviationStack integration
|-- templates/
|   `-- index.html          Main web page
|-- static/
|   |-- style.css          Page styling
|   `-- script.js          Frontend API calls and result/PDF actions
|-- requirements.txt       Python dependencies
|-- LICENSE                MIT license
`-- .gitignore             Ignored files and environment folders
```

---

## 4. System Architecture

```text
Browser
   |
   | POST /api/travel
   v
FastAPI app.py
   |
   | run_travel_agent(...)
   v
LangGraph workflow
   |
   |-- Flight Agent ----> AviationStack / flight_tool.py
   |
   |-- Hotel Agent -----> Tavily MCP server
   |
   |-- Itinerary Agent --> Groq LLM
   |
   `-- Final Agent ------> Groq LLM
   |
   v
PostgreSQL PostgresSaver
   |
   v
JSON response to browser
```

The browser stores the generated `thread_id` in local storage. Subsequent requests reuse this ID so LangGraph can retrieve checkpoints for the same conversation thread.

---

## 5. Core LangGraph Workflow

The workflow is implemented in [backend.py](backend.py).

### State

`TravelState` contains:

- `messages`: accumulated chat and agent messages
- `user_query`: the user's original request
- `flight_results`: formatted flight response
- `hotel_results`: Tavily hotel/search response
- `itinerary`: AI-generated day-by-day itinerary
- `llm_calls`: number of LLM agent calls

The `operator.add` annotation appends messages to the shared message list instead of replacing the previous list.

### Sequential graph

```text
START
  -> flight_agent
  -> hotel_agent
  -> itinerary_agent
  -> final_agent
  -> END
```

The current graph is linear. It does not branch or run agents in parallel.

### Flight agent

The flight agent calls `search_flights(user_query)` from [tools/flight_tool.py](tools/flight_tool.py). It returns live flight/status details, but it is not a ticket-pricing service.

### Hotel agent

The hotel agent calls the Tavily MCP integration and searches for:

> Best hotels for `<user travel request>`

The current active implementation is `mcp_client_test.py`, because [backend.py](backend.py) imports `tavily_mcp_search` from that module.

### Itinerary agent

The itinerary agent sends the original request, flight results, and hotel results to Groq. It asks the model to create a practical, budget-aware itinerary.

### Final agent

The final agent creates the user-facing response using these sections:

1. Trip Summary
2. Flight Information
3. Hotel Suggestions
4. Day-by-Day Itinerary
5. Estimated Budget
6. Final Recommendations

The last message in the final state becomes the answer returned to FastAPI.

---

## 6. Flight Search

[tools/flight_tool.py](tools/flight_tool.py) contains a natural-language flight parser and a local airport lookup.

### Supported query patterns

- `"DAC to NRT"`
- `"from Dhaka to Tokyo"`
- `"to Japan from Bangladesh"`
- `"flights from Dhaka"`
- `"flights to Japan"`
- `"global flights"`
- Named countries and known cities
- Direct IATA airport codes already present in the airport database

The parser uses:

- Regular expressions
- `airportsdata` for IATA airport records
- `pycountry` for country and alias resolution
- Custom city/country-to-primary-airport maps

### Route resolution

Examples:

| Input | Resolved IATA |
|---|---|
| Dhaka | DAC |
| Bangladesh | DAC |
| Japan | NRT |
| Tokyo | NRT |
| New York | JFK |
| London | LHR |

The default origin is `DAC` unless `DEFAULT_ORIGIN_IATA` is configured.

### AviationStack limitations

AviationStack data is used for:

- Flight numbers
- Airline names
- Scheduled times
- Flight status
- Departure/arrival gates and terminals
- Delays

It does not necessarily provide ticket prices. The prompt and formatted response explicitly note this limitation.

---

## 7. MCP Integration

[mcp_client.py](mcp_client.py) configures a `MultiServerMCPClient` with three MCP servers:

### Tavily MCP

- Uses the Tavily hosted HTTP MCP endpoint
- Loads the `tavily_search` tool
- Provides hotel and destination web-search results

### AviationStack MCP

- Runs `uvx aviationstack-mcp`
- Receives `AVIATION_STACK_API_KEY`
- Supports dynamic discovery of AviationStack tools
- Uses separate initialization to avoid unrelated servers blocking it

### Weather MCP

- Runs the project-local Python process
- Loads `custom_weather_mcp_server.py`
- Exposes:
  - `get_current_weather`
  - `get_forecast`

The weather server file is referenced but is not present in the repository snapshot. MCP calls therefore cannot initialize successfully until that file is restored or implemented.

The MCP module validates missing tool names and provides useful messages listing available tools. This is a good pattern for diagnosing server mismatches.

---

## 8. FastAPI API

[app.py](app.py) provides the following endpoints.

### `GET /`

Renders [templates/index.html](templates/index.html).

### `POST /api/travel`

Request body:

```json
{
  "message": "Plan a 7 days Japan trip from India",
  "thread_id": "optional-existing-thread-id"
}
```

Successful response:

```json
{
  "success": true,
  "thread_id": "generated-or-existing-thread-id",
  "answer": "Final formatted Markdown response",
  "flight_results": "...",
  "hotel_results": "...",
  "itinerary": "...",
  "llm_calls": 4
}
```

The route:

- Rejects blank prompts with HTTP 400
- Calls the synchronous LangGraph function from an async route
- Returns HTTP 500 with the error message for unexpected failures
- Uses `nest_asyncio` because some MCP functions run nested async event loops

### `GET /health`

Returns a simple service liveness response.

### `GET /favicon.ico`

Returns an empty JSON response to avoid favicon 404 noise.

---

## 9. Frontend Behavior

[templates/index.html](templates/index.html) renders:

- A travel prompt card
- Quick example prompts
- A loading state
- Generated Markdown output
- Copy and PDF actions

[static/script.js](static/script.js) handles:

- Blank prompt validation
- API requests
- Thread ID persistence with `localStorage`
- Markdown conversion through `marked`
- Copy-to-clipboard
- PDF export through `html2pdf`
- Ctrl+Enter submission

The frontend sends the previous thread ID to FastAPI. A new thread ID is generated only when no valid thread ID is supplied.

---

## 10. PostgreSQL Persistence

[backend.py](backend.py) initializes a PostgreSQL connection using `psycopg` and `PostgresSaver`.

Important behavior:

- `DATABASE_URL` is required at application startup
- Hosted database URLs receive `sslmode=require` when missing
- `PostgresSaver.setup()` creates required checkpoint tables
- LangGraph stores each thread under its `thread_id`
- The graph can continue or inspect previous state for that thread

An in-memory fallback is not implemented. The application will not start successfully when PostgreSQL configuration is absent or unreachable.

---

## 11. Environment Variables

Create a `.env` file in the project root:

```dotenv
GROQ_API_KEY=your_groq_api_key
TAVILY_API_KEY=your_tavily_api_key
AVIATIONSTACK_API_KEY=your_aviationstack_api_key
OPENWEATHER_API_KEY=your_openweather_api_key
DATABASE_URL=postgresql://user:password@host:port/database
DEFAULT_ORIGIN_IATA=DAC
```

Required for the current main workflow:

| Variable | Used by |
|---|---|
| `GROQ_API_KEY` | Itinerary and final-agent LLM calls |
| `TAVILY_API_KEY` | Hotel search MCP |
| `AVIATIONSTACK_API_KEY` | Flight lookup |
| `DATABASE_URL` | LangGraph checkpoint persistence |

`OPENWEATHER_API_KEY` is needed only for the weather MCP server.

The repository `.gitignore` excludes `.env`, but a committed environment file should never be added because it can expose credentials.

---

## 12. Installation and Running

From the project root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create `.env`, then start the application:

```powershell
python app.py
```

Open:

```text
http://127.0.0.1:8000
```

API documentation is automatically available at:

```text
http://127.0.0.1:8000/docs
```

---

## 13. Strengths

- Clear separation between web, agent workflow, flight logic, and MCP clients
- Persistent sessions through PostgreSQL
- Modular LangGraph nodes
- MCP server isolation in `mcp_client.py`
- Robust flight-route parsing for several natural-language patterns
- Human-readable API error handling
- Browser-friendly thread persistence
- Useful Markdown and PDF output features
- SSL certificate configuration for Windows and hosted environments

---

## 14. Current Implementation Considerations

### 1. README is incomplete

The README contains only the project title. It should include setup, environment variables, architecture, run commands, and sample prompts.

### 2. Weather server is missing

`mcp_client.py` references `custom_weather_mcp_server.py`, but the repository snapshot does not contain it. Weather MCP initialization will fail unless this file is added.

### 3. MCP integration has two implementations

The application uses `mcp_client_test.py` for Tavily, while `mcp_client.py` contains a more complete Tavily/Aviation/Weather implementation. Consolidating these modules would reduce duplication and make the MCP integration easier to maintain.

### 4. Flight information is separate from the active MCP client

Flight data currently comes from the direct AviationStack REST API in [tools/flight_tool.py](tools/flight_tool.py). The AviationStack MCP client is implemented but is not used by [backend.py](backend.py).

### 5. PostgreSQL is mandatory

Both local development and deployment require a reachable PostgreSQL database. The graph cannot start if `DATABASE_URL` is missing or invalid.

### 6. LLM calls are non-streaming

The agents invoke Groq synchronously. The browser waits until the complete workflow finishes before displaying a response.

### 7. No automated tests

Apart from route/API smoke tests and MCP tool discovery, the repository has no formal unit or integration test suite. Tests would be valuable for:

- Route parsing
- Country/city/IATA resolution
- API error responses
- LangGraph state transitions
- MCP tool discovery
- Thread persistence

### 8. External API pricing and quotas

Tavily, Groq, AviationStack, PostgreSQL, and `uvx` dependencies may require credentials or paid access. API outages, quota limits, or package availability can interrupt the workflow.

---

## 15. Recommended Improvements

1. Replace the placeholder README with complete setup documentation.
2. Add `custom_weather_mcp_server.py` or remove weather functionality.
3. Consolidate Tavily/MCP code into one client module.
4. Let LangGraph use the MCP-based flight tools instead of maintaining a direct REST implementation.
5. Add an optional in-memory checkpointer for local development.
6. Stream agent responses to the browser.
7. Add retry, timeout, and circuit-breaker logic around external services.
8. Add unit and integration tests.
9. Cache airport and hotel lookups where appropriate.
10. Mask API keys and database credentials in logs and exceptions.
11. Add structured logging and a request ID.
12. Add an optional real flight-pricing provider such as Amadeus.

---

## 16. Example Learning Path

To understand this repository, read the files in this order:

1. [app.py](app.py) - understand the web entry point
2. [templates/index.html](templates/index.html) - understand the user interface
3. [static/script.js](static/script.js) - trace browser-to-API behavior
4. [backend.py](backend.py) - understand LangGraph agents and state
5. [tools/flight_tool.py](tools/flight_tool.py) - understand route parsing and flight lookup
6. [mcp_client_test.py](mcp_client_test.py) - understand the active Tavily MCP path
7. [mcp_client.py](mcp_client.py) - study the broader MCP architecture
8. [requirements.txt](requirements.txt) - understand the dependencies

---

## Conclusion

TripMate AI demonstrates an end-to-end AI application that combines:

- A FastAPI web interface
- A LangGraph agent pipeline
- Groq language generation
- AviationStack flight data
- Tavily hotel research
- MCP-based tool integration
- PostgreSQL conversation persistence

The core travel-planning workflow is already present and understandable. The largest technical improvements would be completing the missing weather implementation, consolidating MCP code, adding automated tests, and improving setup documentation.
