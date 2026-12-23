"""
Analytz AI - Main Backend Application.

This file is the entry point of our FastAPI backend.
"""

# Import the FastAPI class from the fastapi package.
from fastapi import FastAPI

# Create an instance of our web application.
app = FastAPI(
    title="Analytz AI",
    description="Agentic AI Data Analytics Platform",
    version="0.1.0",
)


# Define a GET endpoint at the URL path /health.
@app.get("/health")
def health_check() -> dict[str, str]:
    """
    Check whether the backend is responding.

    Returns:
        A dictionary containing the service status.
    """

    # FastAPI converts this dictionary into a JSON response.
    return {
        "status": "ok",
        "service": "analytz-ai",
    }


# Root endpoint for the Analytz AI backend.
@app.get("/")
def home() -> dict[str, str]:
    """Return basic information about the API."""
    return {
        "application": "Analytz AI",
        "status": "running",
        "documentation": "/docs",
    }
