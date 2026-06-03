import sys
import io
import os

# Force stdout/stderr to be UTF-8 to prevent encoding errors on Windows
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
if sys.stderr.encoding != 'utf-8':
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import requests
import uvicorn

# Add current folder to path to import chatbot
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from chatbot import ask_chatbot, API_URL

app = FastAPI(
    title="GeekBrain AI Chatbot Backend",
    description="FastAPI Backend for GeekBrain RAG & Tool Chatbot",
    version="1.0.0"
)

# Enable CORS for localhost frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatRequest(BaseModel):
    message: str
    history: List[Dict[str, Any]] = []

class ChatResponse(BaseModel):
    answer: str
    history: List[Dict[str, Any]]
    logs: List[Dict[str, Any]]

@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(req: ChatRequest):
    try:
        # Run chatbot logic
        answer, updated_history, logs = ask_chatbot(req.message, req.history)
        return ChatResponse(
            answer=answer,
            history=updated_history,
            logs=logs
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/services")
async def get_services_dashboard():
    """Fetch live data from monitoring API and compile dashboard metrics."""
    try:
        # Get list of services
        services_resp = requests.get(f"{API_URL}/services", timeout=2)
        services_resp.raise_for_status()
        services = services_resp.json()
    except Exception as e:
        return {"error": f"Monitoring API not available. Ensure port 8000 is active. Details: {e}"}

    dashboard = {}
    for service in services:
        try:
            # Get status
            status_resp = requests.get(f"{API_URL}/status/{service}", timeout=1)
            status_data = status_resp.json() if status_resp.status_code == 200 else {}
            
            # Get metrics
            metrics_resp = requests.get(f"{API_URL}/metrics/{service}", timeout=1)
            metrics_data = metrics_resp.json() if metrics_resp.status_code == 200 else {}
            
            dashboard[service] = {
                "status": status_data.get("status", "unknown"),
                "alerts": status_data.get("active_alerts", []),
                "uptime_24h": status_data.get("uptime_percent_24h", 100.0),
                "metrics": {
                    "latency_p99": metrics_data.get("latency_ms", {}).get("p99", 0),
                    "error_rate": metrics_data.get("error_rate_percent", 0.0),
                    "requests_per_minute": metrics_data.get("requests_per_minute", 0),
                    "cpu": metrics_data.get("cpu_utilization_percent", 0.0),
                    "memory": metrics_data.get("memory_utilization_percent", 0.0)
                }
            }
        except Exception:
            dashboard[service] = {
                "status": "error",
                "alerts": ["CONNECTION_FAILED"],
                "uptime_24h": 0.0,
                "metrics": {}
            }
            
    return dashboard

if __name__ == "__main__":
    uvicorn.run("app:app", host="127.0.0.1", port=5000, reload=True)
