
from fastapi import FastAPI

app = FastAPI(
    title="KuberWeaver API",
    description="Public API for KuberWeaver.",
    version="0.1.0",
)


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "ok"}
