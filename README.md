# ⚡ Intelligent Energy Infrastructure Monitoring & Predictive Risk Management Platform

> A full-stack AI-powered energy monitoring platform that combines live electrical simulation, intelligent analytics, and an interactive dashboard to support real-time monitoring and predictive maintenance.

<img width="1435" height="810" alt="Screenshot 2026-07-14 at 11 49 25 PM" src="https://github.com/user-attachments/assets/8e3bf275-ea39-42a2-bd9d-5aa91e37686c" />

---

## 🎥 Demo Video

Watch the complete project demonstration:

📺 **Demo:** https://www.loom.com/share/b923de104e6b4ec5b652e9025945f896
---

## 📖 Overview

The **Intelligent Energy Infrastructure Monitoring & Predictive Risk Management Platform (IEI)** is a full-stack web application developed for **CAP 6951 – Intelligent Energy Infrastructure** at Florida Atlantic University.

The platform simulates an enterprise-grade energy management system by integrating a live electrical simulator with a FastAPI backend and an interactive React dashboard. Instead of displaying static values, the system continuously receives simulated electrical telemetry, analyzes system conditions, generates intelligent alerts, evaluates equipment health, and provides AI-assisted maintenance recommendations.

The project demonstrates how modern software engineering and AI techniques can improve situational awareness and support proactive maintenance decisions in electrical infrastructure.

---

# ✨ Features

### ⚡ Real-Time Monitoring

- Live electrical telemetry
- Voltage, Current, Frequency
- Active & Reactive Power
- Equipment Health Monitoring
- Historical Telemetry Visualization

## 🤖 AI Analytics

- Deterministic equipment health assessment
- Operational risk scoring
- Predictive maintenance recommendations
- Intelligent alert generation
- Google Gemini operator reports
- AI-generated telemetry interpretation
- AI equipment assessments
- AI root-cause explanations
- AI executive summaries
- Shared AI snapshot across all dashboard modules
- Manual global AI refresh
- Deterministic fallback when Gemini is unavailable

### 📊 Interactive Dashboard

- Executive Overview
- Telemetry Dashboard
- Equipment Dashboard
- Alerts Dashboard
- Reports Dashboard

### ⚙️ Electrical Simulator

- Utility Source Simulation
- Transformers
- Circuit Breakers
- Distribution Loads
- Live Telemetry Generation
- Simulated Operating Conditions

---

# 🏗 System Architecture

<img width="1536" height="1024" alt="ChatGPT Image Jul 17, 2026, 10_09_12 AM" src="https://github.com/user-attachments/assets/7ef7f049-ad86-46b5-bcf1-82471436e5cd" />


The platform follows a three-tier architecture with an integrated AI interpretation layer:

### Electrical Simulator

Generates live electrical telemetry, including:

- Voltage
- Current
- Frequency
- Active power
- Reactive power
- Equipment state
- Component-level measurements

### FastAPI Backend

- Polls the simulator API
- Calculates equipment health
- Performs deterministic risk analysis
- Generates alerts and predictions
- Stores telemetry history
- Exposes dashboard and history APIs
- Sends structured system snapshots to Google Gemini
- Validates Gemini responses against deterministic risk values
- Returns deterministic fallback reports when Gemini is unavailable

### React Dashboard

- Displays live KPIs
- Visualizes telemetry trends
- Monitors equipment and alerts
- Presents predictive maintenance indicators
- Generates and refreshes a shared Gemini report
- Displays AI interpretations across Overview, Telemetry, Equipment, Alerts, and Reports
# 🔄 System Workflow

```text
Electrical Simulator
        │
        ▼
Simulator REST API
        │
        ▼
FastAPI Backend
        │
 ┌──────┼───────────────┬─────────────┐
 │      │               │             │
 ▼      ▼               ▼             ▼
Rules  Alerts       Predictions     History
 │
 ▼
Structured System Snapshot
 │
 ▼
Google Gemini
 │
 ▼
Validated AI Report
 │
 ▼
React Dashboard
 │
 ├── Overview
 ├── Telemetry
 ├── Equipment
 ├── Alerts
 └── Reports
```

---

# 🖥 Dashboard Modules

## Executive Overview

<p align="center">
<img src="docs/images/dashboard-overview.png" width="750">
</p>

Provides a high-level summary of system performance including:

- Live KPIs
- Equipment Health
- AI Insights
- Active Alerts
- Power Metrics

---

## Telemetry Dashboard

<p align="center">
<img src="docs/images/telemetry-dashboard.png" width="750">
</p>

Displays:

- Historical Telemetry
- Active Power
- Reactive Power
- AI Forecasting
- System Load Trends

---

## Equipment Dashboard

<p align="center">
<img src="docs/images/equipment-dashboard.png" width="750">
</p>

Displays:

- Equipment Health
- Electrical Measurements
- Failure Risk
- Maintenance Priority
- AI Recommendations

---

## Alerts Dashboard

<p align="center">
<img src="docs/images/alerts-dashboard.png" width="750">
</p>

Monitors:

- Current Overload
- Voltage Deviations
- Frequency Instability
- Equipment Warnings

---

## Reports Dashboard

<p align="center">
<img src="docs/images/reports-dashboard.png" width="750">
</p>

Provides:

- Executive Reports
- System Summary
- Alert History
- Equipment Status
- Exportable Reports

---

## 🤖 AI Analytics Engine

The platform uses a hybrid AI architecture that combines deterministic engineering logic with Google Gemini.

### Deterministic Analytics

The backend continuously evaluates incoming telemetry to calculate:

- Equipment health
- Operational risk
- Overload probability
- Maintenance priority
- Current, power, and reactive-power trends
- Threshold-based alerts
- Inspection recommendations

### Gemini AI Interpretation

Gemini receives a structured snapshot containing:

- Current telemetry
- Deterministic analysis
- Active alerts
- Risk and maintenance predictions

Gemini then produces:

- Operator summaries
- Telemetry interpretations
- Equipment assessments
- Root-cause explanations
- Recommended actions
- Executive reports

Gemini does not replace the deterministic safety logic. Risk level and maintenance priority remain controlled by the backend, and Gemini is instructed not to invent measurements, alarms, or probabilities.

A deterministic fallback report is returned when the Gemini API is unavailable.
---

# 🛠 Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, TanStack Router, Tailwind CSS, Recharts |
| Backend | FastAPI, Python, Uvicorn |
| AI Analytics | Deterministic Rule-Based Analytics, Google Gemini |
| AI SDK | Google Gen AI Python SDK |
| Simulator | Python Electrical Distribution Simulator |
| APIs | REST APIs |
| Database | SQLite, SQLAlchemy |
| Configuration | python-dotenv |
| Version Control | Git, GitHub |

---

# 📂 Project Structure

```text
IEI-Project/
│
├── backend/
│   ├── app/
│   ├── ai/
│   ├── database.py
│   ├── routes.py
│   └── main.py
│
├── frontend/
│   ├── src/
│   ├── components/
│   ├── routes/
│   └── assets/
│
├── simulator/
│
├── docs/
│   ├── images/
│   ├── presentation.pdf
│   └── poster.pdf
│
├── start_all.sh
│
└── README.md
```

---

# 🚀 Installation

## Clone Repository

```bash
git clone https://github.com/RichWilliams772/IEI.git

cd IEI-Project
```

---

## Backend

```bash
python -m venv .venv

source .venv/bin/activate

pip install -r requirements.txt
```

---

## Frontend

```bash
cd frontend

npm install
```

---

# ▶ Running the Platform

Launch the complete platform using:

```bash
./start_all.sh
```

This starts:

- Electrical Simulator
- FastAPI Backend
- React Dashboard

---
## Gemini Configuration

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-2.5-flash

# 🌐 Services

| Service | URL |
|----------|-----|
| React Dashboard | http://localhost:3000 |
| FastAPI Backend | http://localhost:8002 |
| Simulator API | http://localhost:8000/api/state |

---

## 📊 Evaluation

The system is evaluated using functional integration and system performance.

Evaluation includes:

- Live telemetry updates
- Correct API communication
- Equipment health calculations
- Alert generation
- Dashboard responsiveness
- End-to-end system integration

The project is considered successful when changes in the electrical simulator are accurately reflected throughout the monitoring platform in real time.

---
## 🔌 Core API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/dashboard` | Current telemetry, alerts, equipment health, and deterministic analysis |
| GET | `/history` | Recent telemetry history |
| GET | `/telemetry` | Current simulator telemetry |
| POST | `/ai/insights` | Generate a validated Gemini operational report |


## 🚧 Future Work

- Machine-learning anomaly detection
- WebSocket real-time streaming
- Time-series database integration
- Authentication and role-based access control
- Cloud deployment
- IoT sensor integration
- SCADA integration
- Per-component Gemini analysis
- Automated AI refresh policies
- AI report history and comparison
- Retrieval-Augmented Generation for maintenance manuals
---

## 👥 Authors

**Team 7**

- Richelle Williams
- Diego Gama
- Kevin Mukai
- Juan Yepes

Florida Atlantic University

CAP 6951 – Intelligent Energy Infrastructure

---

## 📄 Poster

The project poster is available in:

https://canva.link/p309boqwz2vqbaq

---

## 📽 Presentation

Presentation slides are available in:

https://docs.google.com/presentation/d/1uVkr1u4qyjIfXzPTZl7jPPIKN2bxZIDXvUq-eItbn6c/edit?usp=drive_link

---

## 📬 Contact
Florida Atlantic University

Richelle Williams: williamsr2023@fau.edu
Keven Mukai 
Diego Gama





---

## ⭐ If you found this project interesting, consider giving it a star!
