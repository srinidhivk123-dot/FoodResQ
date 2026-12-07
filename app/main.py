
from fastapi import FastAPI

from app.database.connection import engine, Base
from app.models.user import User

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="FoodResQ API",
    description="AI-Powered Food Waste Rescue and Redistribution System",
    version="1.0.0"
)


@app.get("/")
def home():
    return {
        "message": "Welcome to FoodResQ!",
        "status": "Backend is running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "FoodResQ",
        "database": "connected"
    }
