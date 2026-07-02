#!/usr/bin/env python3
"""
Simple script to run the electrical diagram simulator server.
"""

import subprocess
import sys
import os
import socket
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path


DEFAULT_PORT = 8000
HOST = "127.0.0.1"


def is_port_free(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.5)
        return probe.connect_ex((HOST, port)) != 0


def is_server_healthy(port):
    try:
        with urllib.request.urlopen(f"http://{HOST}:{port}/health", timeout=2) as response:
            return response.status == 200
    except (urllib.error.URLError, TimeoutError, socket.timeout):
        return False


def choose_port(start_port=DEFAULT_PORT):
    if is_server_healthy(start_port):
        return start_port, True
    for port in range(start_port, start_port + 20):
        if is_port_free(port):
            return port, False
    raise RuntimeError(f"No free port found from {start_port} to {start_port + 19}")


def wait_for_server(port, timeout_seconds=20):
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        if is_server_healthy(port):
            return True
        time.sleep(0.3)
    return False

def main():
    simulator_dir = Path(__file__).resolve().parent
    repo_root = simulator_dir.parent
    requirements_file = simulator_dir / "requirements.txt"
    
    print("Starting Electrical Diagram Simulator...")
    print("Installing dependencies...")
    
    # Install requirements
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", str(requirements_file)])
        print("Dependencies installed successfully.")
    except subprocess.CalledProcessError as e:
        print(f"Failed to install dependencies: {e}")
        return
    
    try:
        port, already_running = choose_port()
    except RuntimeError as e:
        print(e)
        return

    url = f"http://localhost:{port}/"
    if already_running:
        print(f"Simulator is already running at {url}")
        webbrowser.open(url)
        return

    # Run the server
    try:
        print(f"Starting server on {url}")
        server = subprocess.Popen([
            sys.executable,
            "-m",
            "uvicorn",
            "simulator.backend.api:app",
            "--host", "0.0.0.0",
            "--port", str(port),
        ], cwd=repo_root)
        if not wait_for_server(port):
            print("Server did not become ready. Check the terminal output above for errors.")
            server.terminate()
            return
        print(f"Opening {url}")
        webbrowser.open(url)
        print("Press Ctrl+C to stop the server.")
        server.wait()
    except subprocess.CalledProcessError as e:
        print(f"Server failed to start: {e}")
    except KeyboardInterrupt:
        print("\nStopping server...")
        server.terminate()

if __name__ == "__main__":
    main()
