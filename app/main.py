
from fastapi import FastAPI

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
        "application": "FoodResQ"
    }
