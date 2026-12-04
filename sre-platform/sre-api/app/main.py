import logging

from fastapi import FastAPI

from app.routers import agent, alerts, incidents, metrics, pods, postmortems, reports, runbooks

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(
    title="SRE API",
    description="Internal API for cluster observability: pods, metrics, alerts, "
    "LLM-driven incident investigation, reports, postmortems, and runbooks.",
    version="1.1.0",
)

app.include_router(pods.router, prefix="/api/pods", tags=["pods"])
app.include_router(metrics.router, prefix="/api/metrics", tags=["metrics"])
app.include_router(alerts.router, prefix="/api/alerts", tags=["alerts"])
app.include_router(incidents.router, prefix="/api/incidents", tags=["incidents"])
app.include_router(agent.router, prefix="/api/agent", tags=["agent"])
app.include_router(reports.router, prefix="/api/reports", tags=["reports"])
app.include_router(postmortems.router, prefix="/api/postmortems", tags=["postmortems"])
app.include_router(runbooks.router, prefix="/api/runbooks", tags=["runbooks"])


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}
