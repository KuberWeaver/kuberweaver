
from fastapi import FastAPI

app = FastAPI(
    title="KuberWeaver API",
    description="Public API for KuberWeaver.",
    version="0.1.0",
)


@app.get("/health", tags=["Health"])
async def health_check():
    """Report that the process answers. This says nothing about its dependencies."""
    return {"status": "ok"}


@app.get("/version", tags=["Health"])
async def get_version():
    return {"version": app.version}
