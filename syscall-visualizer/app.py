from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit
import subprocess
import threading
import time
import re
import os
import signal
import logging

# Initialize logging
logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(levelname)s: %(message)s')

# Initialize the Flask application
app = Flask(__name__, template_folder='.', static_folder='.')
app.config['SECRET_KEY'] = 'a_very_secret_key'
socketio = SocketIO(app, async_mode='threading')

# --- Global variables to manage the tracing process ---
strace_process = None
stop_event = threading.Event()
LOG_FILE = "syscalls.log"

SYSCALL_COLORS = {
    'read': 'border-blue-500', 'write': 'border-green-500', 'open': 'border-yellow-500',
    'openat': 'border-yellow-500', 'close': 'border-red-500', 'mmap': 'border-purple-500',
    'futex': 'border-pink-500', 'brk': 'border-teal-500', 'access': 'border-orange-500',
    'execve': 'border-indigo-500', 'clone': 'border-cyan-500', 'exit_group': 'border-gray-500'
}
DEFAULT_COLOR = 'border-gray-400'

def append_log(line):
    """Append a raw strace line to the log file (thread-safe enough for simple demo)."""
    try:
        with open(LOG_FILE, "a") as f:
            f.write(line.rstrip() + "\n")
    except Exception as e:
        logging.warning("Failed to write log: %s", e)

def parse_strace_line(line):
    """Parses a single line of strace output and returns a dictionary.
    Example: openat(AT_FDCWD, "/etc/ld.so.cache", O_RDONLY|O_CLOEXEC) = 3"""
    line = line.strip()
    # quick log of raw line for audit/debug
    append_log(line)
    # Regex: capture syscall name, args, return value.
    match = re.match(r'^(\w+)\((.*?)\)\s+=\s+(.*)$', line)
    if match:
        name, args, ret = match.groups()
        if len(args) > 150:
            args = args[:150] + '...'
        return {
            'name': name,
            'args': args,
            'ret': ret.strip(),
            'color': SYSCALL_COLORS.get(name, DEFAULT_COLOR),
            'timestamp': time.strftime('%H:%M:%S', time.localtime())
        }
    # Not matched: return a minimal object for display
    if line:
        return {
            'name': 'unknown',
            'args': line,
            'ret': '',
            'color': DEFAULT_COLOR,
            'timestamp': time.strftime('%H:%M:%S', time.localtime())
        }
    return None

def syscall_tracer(pid):
    """Background thread that runs strace and emits events."""
    global strace_process
    command = ['strace', '-p', str(pid), '-e', 'trace=all', '--decode-fds=path']
    try:
        logging.info("Starting strace for PID %s", pid)
        strace_process = subprocess.Popen(
            command,
            stderr=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            preexec_fn=os.setsid
        )
        # Read strace stderr line-by-line
        while not stop_event.is_set():
            line = strace_process.stderr.readline()
            if not line:
                break
            # Ignore attach/detach noise
            if 'attach' in line or 'detach' in line:
                continue
            parsed = parse_strace_line(line)
            if parsed:
                socketio.emit('new_syscall', {'data': parsed})
    except FileNotFoundError:
        logging.exception("strace not found")
        socketio.emit('tracing_error', {'error': 'strace command not found. Is it installed?'})
    except Exception as e:
        logging.exception("Failed to start tracing")
        socketio.emit('tracing_error', {'error': f'Failed to start tracing. Is the PID correct and do you have sudo permissions? Details: {e}'})
    finally:
        # Attempt to kill strace process group if still running
        if strace_process and strace_process.poll() is None:
            try:
                os.killpg(os.getpgid(strace_process.pid), signal.SIGTERM)
            except Exception:
                pass
        logging.info("Tracing stopped for PID %s", pid)
        socketio.emit('tracing_stopped')

# --- Flask routes and socket events ---
@app.route('/')
def index():
    return render_template('index.html')

@socketio.on('connect')
def on_connect():
    logging.info('Client connected: %s', request.sid)

@socketio.on('disconnect')
def on_disconnect():
    logging.info('Client disconnected: %s', request.sid)
    # Ensure tracing is stopped when the client disconnects
    _stop_tracing()

@socketio.on('start_tracing')
def on_start_tracing(data):
    pid = data.get('pid')
    if not pid or not str(pid).isdigit():
        emit('tracing_error', {'error': 'Invalid PID format.'})
        return
    logging.info("Received start_tracing for PID %s", pid)
    stop_event.clear()
    socketio.start_background_task(syscall_tracer, pid)

def _stop_tracing():
    """Internal helper to stop tracing."""
    global strace_process
    stop_event.set()
    if strace_process:
        try:
            if strace_process.poll() is None:
                os.killpg(os.getpgid(strace_process.pid), signal.SIGTERM)
        except Exception:
            pass
        strace_process = None

@socketio.on('stop_tracing')
def on_stop_tracing():
    logging.info("Received stop_tracing")
    _stop_tracing()

if __name__ == '__main__':
    logging.info('Starting System Call Visualizer server...')
    logging.info('Open http://127.0.0.1:5000 in your browser.')
    logging.info("NOTE: You will likely need to run this script with 'sudo' to trace processes.")
    socketio.run(app, host='127.0.0.1', port=5000, debug=True, allow_unsafe_werkzeug=True)

