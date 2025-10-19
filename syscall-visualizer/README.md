# System Call Visualizer (Mid-Project)

This is a working mid-project submission for the "System Call Visualizer" (Resurge).

## What this includes
- `app.py` : Flask + Flask-SocketIO backend that uses `strace` to capture syscalls and emits events over WebSocket.
- `index.html` : Frontend UI (Tailwind + D3.js + Socket.IO client).
- `syscalls.log` : (created at runtime) appended raw strace output for later analysis.
- `requirements.txt` : Python dependencies.

## Quick setup (Ubuntu/Debian)
1. Install OS dependencies:
   ```bash
   sudo apt update
   sudo apt install -y python3 python3-venv python3-pip strace

