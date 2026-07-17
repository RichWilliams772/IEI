# ⚡ Intelligent Energy Infrastructure Monitoring & Predictive Risk Management Platform

> A full-stack AI-powered energy monitoring platform that combines live electrical simulation, intelligent analytics, and an interactive dashboard to support real-time monitoring and predictive maintenance.

<img width="1435" height="810" alt="Screenshot 2026-07-14 at 11 49 25 PM" src="https://github.com/user-attachments/assets/8e3bf275-ea39-42a2-bd9d-5aa91e37686c" />

---

## 🎥 Demo Video

Watch the complete project demonstration:

📺 **Demo:** https://www.loom.com/share/f1d07672a5994c04909af2dcc6810e01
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

### 🤖 AI Analytics

- Equipment Health Assessment
- Risk Analysis
- Predictive Maintenance Recommendations
- Intelligent Alert Generation
- AI Operational Insights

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


The platform follows a three-tier architecture consisting of:

1. **Electrical Simulator**
   - Generates realistic electrical telemetry including voltage, current, frequency, active power, reactive power, and equipment status.

2. **FastAPI Backend**
   - Receives telemetry from the simulator
   - Calculates equipment health
   - Generates alerts
   - Performs rule-based analytics
   - Stores historical telemetry

3. **React Dashboard**
   - Displays live KPIs
   - Visualizes telemetry trends
   - Presents AI insights
   - Monitors equipment health
   - Displays active alerts and reports

---

# 🔄 System Workflow

```text
Electrical Simulator
        │
        ▼
REST Telemetry API
        │
        ▼
FastAPI Backend
        │
 ┌──────┼──────────┐
 │      │          │
 ▼      ▼          ▼
Analytics  Alerts  History
        │
        ▼
JSON REST API
        │
        ▼
React Dashboard
        │
        ▼
System Operator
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

# 🤖 AI Analytics Engine

The platform includes a rule-based analytics engine that continuously evaluates incoming telemetry to provide intelligent operational insights.

Current capabilities include:

- Equipment Health Assessment
- Operational Risk Analysis
- Threshold Monitoring
- Alert Generation
- Predictive Maintenance Recommendations

Future versions will integrate machine learning and Large Language Models (LLMs) to generate natural-language explanations and advanced anomaly detection.

---

# 🛠 Technology Stack

| Layer | Technologies |
|--------|--------------|
| Frontend | React, TypeScript, Tailwind CSS, Recharts |
| Backend | FastAPI, Python |
| AI Analytics | Rule-Based Analytics |
| Simulator | Electrical Distribution Simulator |
| APIs | REST APIs |
| Database | SQLite |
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

# 🌐 Services

| Service | URL |
|----------|-----|
| React Dashboard | http://localhost:3000 |
| FastAPI Backend | http://localhost:8002 |
| Simulator API | http://localhost:8000/api/state |

---

# 📊 Evaluation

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

# 🚧 Future Work

- Machine Learning Anomaly Detection
- Large Language Model (LLM) Operational Summaries
- WebSocket Real-Time Streaming
- Time-Series Database (TimescaleDB/InfluxDB)
- Authentication & User Roles
- IoT Sensor Integration
- Cloud Deployment
- SCADA Integration

---

# 👥 Authors

**Team 7**

- Richelle Williams
- Diego Gama
- Kevin Mukai
- Juan Yepes

Florida Atlantic University

CAP 6951 – Intelligent Energy Infrastructure

---

# 📄 Poster

The project poster is available in:

https://canva.link/p309boqwz2vqbaq

---

# 📽 Presentation

Presentation slides are available in:

https://docs.google.com/presentation/d/1uVkr1u4qyjIfXzPTZl7jPPIKN2bxZIDXvUq-eItbn6c/edit?usp=drive_link

---

# 📬 Contact
Florida Atlantic University

Richelle Williams: williamsr2023@fau.edu
Keven Mukai 
Diego Gama





---

## ⭐ If you found this project interesting, consider giving it a star!
