from pathlib import Path
import traceback
import uvicorn

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from backend import run_travel_agent

# Allow nested asyncio event loops so async MCP/client calls can run inside FastAPI
import nest_asyncio
nest_asyncio.apply()

# Resolve project root so static and template directories work from any working directory
BASE_DIR = Path(__file__).resolve().parent

# Initialize the FastAPI application and OpenAPI metadata
app = FastAPI(
    title="TripMate AI",
    description="LangGraph Multi-Agent Travel Planner with FastAPI Frontend",
    version="1.0.0"
)

# Mount static assets (CSS, JS, images) at /static
app.mount(
    "/static",
    StaticFiles(directory=str(BASE_DIR / "static")),
    name="static"
)

# Configure Jinja2 templates directory for HTML rendering
templates = Jinja2Templates(
    directory=str(BASE_DIR / "templates")
)


class TravelRequest(BaseModel):
    """Request schema for the travel planning endpoint."""
    message: str
    thread_id: str | None = None  # Optional thread ID to resume persistent conversation state


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Render the main TripMate AI web interface."""
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={}
    )


@app.post("/api/travel")
async def travel_planner(request_data: TravelRequest):
    """Run the LangGraph multi-agent travel workflow and return structured results."""
    try:
        # Trim whitespace and reject empty prompts with HTTP 400
        user_message = request_data.message.strip()

        if not user_message:
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "error": "Message cannot be empty."
                }
            )

        # Invoke the stateful travel graph (blocking call inside an async endpoint)
        result = run_travel_agent(
            user_input=user_message,
            thread_id=request_data.thread_id
        )

        # Return the final response, intermediate agent outputs, and session metadata
        return JSONResponse(
            content={
                "success": True,
                "thread_id": result["thread_id"],
                "answer": result["answer"],
                "flight_results": result["flight_results"],
                "hotel_results": result["hotel_results"],
                "weather_results": result["weather_results"],
                "itinerary": result["itinerary"],
                "llm_calls": result["llm_calls"],
            }
        )

    except Exception as e:
        # Log full traceback to stdout/stderr for debugging, then return HTTP 500
        print("ERROR:", e)
        traceback.print_exc()

        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": str(e)
            }
        )


@app.get("/health")
async def health_check():
    """Health check endpoint for local checks and deployment probes."""
    return {
        "status": "ok",
        "message": "AI Travel Planner API is running"
    }


@app.get("/favicon.ico")
async def favicon():
    """Return an empty JSON response to avoid browser 404 logs for favicon requests."""
    return JSONResponse(content={})


if __name__ == "__main__":
    # Run local development server with auto-reload (expects this module to be named app.py)
    uvicorn.run(
        "app:app",
        host="127.0.0.1",
        port=8010,
        reload=True
    )