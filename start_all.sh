#!/bin/bash

cd "/Users/sashajohnson/IEI Project" || exit

echo "Starting IEI Platform..."

source .venv/bin/activate

echo "Starting simulator on port 8000..."
python simulator/run_server.py &
SIM_PID=$!

sleep 3

echo "Starting FastAPI backend on port 8002..."
uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8002 &
API_PID=$!

sleep 3

echo "Starting React frontend..."
cd frontend || exit
npm run dev &
WEB_PID=$!

echo ""
echo "IEI Platform is running:"
echo "Simulator: http://127.0.0.1:8000"
echo "Backend:   http://127.0.0.1:8002/dashboard"
echo "Frontend:  check Vite output for localhost link"
echo ""
echo "Press CTRL+C to stop all services."

trap "echo 'Stopping IEI Platform...'; kill $SIM_PID $API_PID $WEB_PID; exit" INT

wait