"""The co-pilot as its own small service, with nothing else of the dashboard's API.

    uv run --no-sync financial-dashboard copilot-serve      # http://127.0.0.1:8211/api/ask

The dashboard itself does not need it: api/main.py mounts the same router. It shares the database
and calls the same read functions in-process, so there is no second copy of any number.
"""

from fastapi import FastAPI

from financial_dashboard.api import auth
from financial_dashboard.api.routers import copilot
from financial_dashboard.copilot import service

app = FastAPI(title="Investment co-pilot", version="1.0.0", lifespan=service.warm_up)
app.include_router(auth.router)
app.include_router(copilot.router)


@app.get("/health")
def health() -> dict:
    return {"ok": True, "agents": sorted(service.all_agents())}
