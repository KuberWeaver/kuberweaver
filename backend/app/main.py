
from fastapi import FastAPI

from app.routers import users

app = FastAPI(
    title="My Backend API",
    description="Backend de mon application web",
    version="1.0.0"
)

# Enregistrement des routes
app.include_router(users.router)


@app.get("/")
def home():
    return {
        "message": "Bienvenue sur mon API FastAPI"
    }


@app.get("/health")
def health_check():
    return {
        "status": "ok"
    }
