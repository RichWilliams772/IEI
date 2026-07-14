from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.ai.analyzer import analyze_system
from datetime import datetime
import os
import requests
import traceback

app = FastAPI(title="Intelligent Energy Monitoring Platform")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://localhost:8081",
        "http://127.0.0.1:8081",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "https://iei-ten.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SIMULATOR_URL = os.getenv(
    "SIMULATOR_URL",
    "http://127.0.0.1:8000/api/state",
)

history = []
latest_data = None


def generate_telemetry():
    global latest_data

    try:
        print("Simulator URL:", SIMULATOR_URL)

        response = requests.get(
            SIMULATOR_URL,
            timeout=60,
        )
        response.raise_for_status()

        state = response.json()

        components = state.get("components", {})

        meter = (
            components.get("meter-load")
            or components.get("meter_load")
            or components.get("meter")
        )

        if not meter:
            raise KeyError(
                "Could not find meter-load in simulator response"
            )

        latest_data = {
            "timestamp": datetime.now().isoformat(),
            "voltage": round(float(meter.get("voltage", 0)), 2),
            "current": round(float(meter.get("current", 0)), 2),
            "frequency": round(float(meter.get("frequency", 0)), 2),
            "active_power": round(
                float(meter.get("real_power", 0)),
                2,
            ),
            "reactive_power": round(
                float(meter.get("reactive_power", 0)),
                2,
            ),
            "equipment_health": 100
            if meter.get("energized")
            else 0,
            "components": components,
        }

        return latest_data

    except Exception:
        print("========== SIMULATOR ERROR ==========")
        traceback.print_exc()
        print("====================================")

        return latest_data or {
            "timestamp": None,
            "voltage": 0,
            "current": 0,
            "frequency": 0,
            "active_power": 0,
            "reactive_power": 0,
            "equipment_health": 0,
            "components": {},
        }


@app.get("/")
def root():
    return {"message": "Energy Monitoring API Running"}


@app.get("/telemetry")
def telemetry():
    data = generate_telemetry()
    history.append(data)
    return data


@app.get("/history")
def get_history():
    if not history:
        history.append(generate_telemetry())

    return history[-50:]


@app.get("/dashboard")
def dashboard():
    data = generate_telemetry()
    history.append(data)

    if len(history) > 100:
        history.pop(0)

    return {
        **data,
        "status": "All Systems Nominal",
        "alerts": build_alerts(data),
        "energy_flow": build_energy_flow(data),
        "insights": analyze_system(data, history),
    }

def build_alerts(data):
    alerts = []

    if data["voltage"] > 500:
        alerts.append("High voltage detected")

    if data["current"] > 750:
        alerts.append("Current overload detected")

    if data["frequency"] < 59.5 or data["frequency"] > 60.5:
        alerts.append("Frequency instability detected")

    if data["equipment_health"] < 80:
        alerts.append("Equipment health warning")

    return alerts

@app.get("/alerts")
def alerts():
    data = generate_telemetry()
    return build_alerts(data)


@app.get("/health")
def health():
    return {"status": "ok"}

def build_energy_flow(data):
    return {
        "grid": round(data["active_power"], 2),
        "load": round(data["active_power"], 2),
        "reactive_load": round(data["reactive_power"], 2),
        "status": "Energized"
        if data["equipment_health"] == 100
        else "Offline",
    }

@app.get("/energy-flow")
def energy_flow():
    data = generate_telemetry()
    return build_energy_flow(data)


@app.get("/insights")
def insights():
    data = generate_telemetry()
    
    

    return analyze_system(data, history)