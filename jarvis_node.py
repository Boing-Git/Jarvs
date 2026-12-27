import http.server
import json
import os
import secrets
import socket
import sys

# ==============================================================================
# 1. HYPRLAND IPC SOCKET SETUP
# ==============================================================================
xdg_runtime_dir = os.environ.get("XDG_RUNTIME_DIR")
his = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")

if not xdg_runtime_dir or not his:
    print("FATAL: Not running inside a Hyprland session (Environment variables missing).")
    sys.exit(1)

HYPR_SOCKET = f"{xdg_runtime_dir}/hypr/{his}/.socket.sock"

def dispatch(command_string):
    """
    Connects directly to the Hyprland UNIX socket and sends an IPC command.
    Hyprland 0.57 runs what comes after "dispatch" as Lua, so nothing from the phone goes in as it came.
    """
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.connect(HYPR_SOCKET)
            ipc_payload = f"dispatch {command_string}"
            s.sendall(ipc_payload.encode('utf-8'))
            s.settimeout(0.05)
            reply = s.recv(1024).decode("utf-8", "replace").strip()
            if reply != "ok":
                print(f"Hyprland said: {reply}")
    except Exception as e:
        print(f"IPC Error: {e}")

# ==============================================================================
# 2. STATE MANAGEMENT
# ==============================================================================
is_pinching = False

def process_command(cmd_data):
    """Processes incoming actions from the web interface."""
    global is_pinching
    
    command = cmd_data.get("command")
    
    # ---------------------------------------------------------
    # MOMENTARY LAYER: WINDOW GRABBING
    # ---------------------------------------------------------
    if command == "PINCH_START":
        is_pinching = True
        print("Action: Grab")
        dispatch('hl.dsp.window.float({ action = "on" })')

    elif command == "PINCH_END":
        is_pinching = False
        print("Action: Drop")

    elif command == "MOVE" and is_pinching:
        try:
            dx = int(cmd_data.get("dx", 0))
            dy = int(cmd_data.get("dy", 0))
            dispatch(f"hl.dsp.window.move({{ x = {dx}, y = {dy}, relative = true }})")
        except Exception as e:
            print(f"Move Error: {e}")

    # ---------------------------------------------------------
    # DISCRETE GESTURES: WORKSPACE SWIPING
    # ---------------------------------------------------------
    elif command == "SWIPE_LEFT":
        print("Action: Workspace Next")
        dispatch('hl.dsp.focus({ workspace = "e+1" })')
        
    elif command == "SWIPE_RIGHT":
        print("Action: Workspace Previous")
        dispatch('hl.dsp.focus({ workspace = "e-1" })')

    # ---------------------------------------------------------
    # APP LAUNCHER / EXECUTION
    # ---------------------------------------------------------
    elif command == "PALM_OPEN":
        print("Action: App Launcher")
        dispatch('hl.dsp.exec_cmd("rofi -show drun")')

# ==============================================================================
# 3. EMBEDDED WEB FRONTEND (HTML + JS + CSS)
# ==============================================================================
HTML_INTERFACE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=no">
    <title>Jarvis HyprController</title>
    <style>
        * {
            box-sizing: border-box;
            user-select: none;
            -webkit-user-select: none;
            touch-action: none;
        }
        body {
            margin: 0;
            padding: 16px;
            background-color: #11111b;
            color: #cdd6f4;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            height: 100vh;
            display: flex;
            flex-direction: column;
            gap: 16px;
        }
        .header {
            text-align: center;
            font-weight: 600;
            font-size: 1.1rem;
            color: #cba6f7;
            padding: 8px;
            background: #181825;
            border-radius: 12px;
            border: 1px solid #313244;
        }
        #pad {
            flex: 1;
            background: #1e1e2e;
            border: 2px dashed #45475a;
            border-radius: 16px;
            display: flex;
            align-items: center;
            justify-content: center;
            text-align: center;
            color: #a6adc8;
            font-size: 0.95rem;
            position: relative;
        }
        #pad.active {
            border-color: #a6e3a1;
            background: #182625;
            color: #a6e3a1;
        }
        .btn-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 12px;
        }
        .btn {
            background: #313244;
            color: #cdd6f4;
            border: none;
            padding: 18px;
            font-size: 1rem;
            font-weight: bold;
            border-radius: 12px;
            cursor: pointer;
            text-align: center;
        }
        .btn:active {
            background: #45475a;
            transform: scale(0.98);
        }
        .btn-full {
            grid-column: span 2;
            background: #89b4fa;
            color: #11111b;
        }
    </style>
</head>
<body>
    <div class="header" id="status">Jarvis Controller Connected</div>

    <div id="pad">
        Touch & Hold to Grab Window<br>Drag to Move
    </div>

    <div class="btn-grid">
        <button class="btn" onclick="sendCmd({command: 'SWIPE_RIGHT'})">← Prev WS</button>
        <button class="btn" onclick="sendCmd({command: 'SWIPE_LEFT'})">Next WS →</button>
        <button class="btn btn-full" onclick="sendCmd({command: 'PALM_OPEN'})">🚀 Open Rofi Launcher</button>
    </div>

    <script>
        // --- SCREEN WAKE LOCK ---
        async function requestWakeLock() {
            try {
                if ('wakeLock' in navigator) {
                    await navigator.wakeLock.request('screen');
                    document.getElementById('status').innerText = 'Connected • Wake Lock Active';
                }
            } catch (err) {
                console.log('Wake Lock Error:', err);
            }
        }
        requestWakeLock();
        document.addEventListener('visibilitychange', () => {
            if (document.visibilityState === 'visible') requestWakeLock();
        });

        // --- COMMAND TRANSMISSION ---
        const KEY = new URLSearchParams(location.search).get('key') || '';
        function sendCmd(data) {
            fetch('/cmd', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'X-Jarvis-Key': KEY },
                body: JSON.stringify(data)
            }).then(r => {
                if (r.status === 403) document.getElementById('status').innerText = 'Open the address the terminal shows now';
            }).catch(err => console.error(err));
        }

        // --- TOUCH TRACKPAD LOGIC ---
        const pad = document.getElementById('pad');
        let lastX = 0, lastY = 0;
        let isTouching = false;

        pad.addEventListener('touchstart', (e) => {
            e.preventDefault();
            const touch = e.touches[0];
            lastX = touch.clientX;
            lastY = touch.clientY;
            isTouching = true;
            pad.classList.add('active');
            pad.innerText = 'Moving Window...';
            sendCmd({ command: 'PINCH_START' });
        });

        pad.addEventListener('touchmove', (e) => {
            if (!isTouching) return;
            e.preventDefault();
            const touch = e.touches[0];
            const dx = Math.round((touch.clientX - lastX) * 2.5);
            const dy = Math.round((touch.clientY - lastY) * 2.5);
            
            if (Math.abs(dx) > 1 || Math.abs(dy) > 1) {
                sendCmd({ command: 'MOVE', dx: dx, dy: dy });
                lastX = touch.clientX;
                lastY = touch.clientY;
            }
        });

        const endTouch = (e) => {
            if (!isTouching) return;
            e.preventDefault();
            isTouching = false;
            pad.classList.remove('active');
            pad.innerHTML = 'Touch & Hold to Grab Window<br>Drag to Move';
            sendCmd({ command: 'PINCH_END' });
        };

        pad.addEventListener('touchend', endTouch);
        pad.addEventListener('touchcancel', endTouch);
    </script>
</body>
</html>
"""

# ==============================================================================
# 4. HTTP REQUEST HANDLER
# ==============================================================================
# New at each start, and part of the address the terminal shows: without it, anyone on the same Wi-Fi
# (or a web page open on a device there) could move your windows.
KEY = secrets.token_urlsafe(9)

class JarvisServer(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Silence routine HTTP access logs in terminal for speed
        return

    def do_GET(self):
        """Serves the web application interface."""
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(HTML_INTERFACE.encode('utf-8'))

    def do_POST(self):
        """Receives commands from the web application."""
        if not secrets.compare_digest(self.headers.get('X-Jarvis-Key', '').encode(), KEY.encode()):
            self.send_response(403)
            self.end_headers()
            return
        if self.path == '/cmd':
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            
            try:
                cmd_data = json.loads(post_data.decode('utf-8'))
                process_command(cmd_data)
                
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"status":"ok"}')
            except Exception as e:
                self.send_response(400)
                self.end_headers()

# ==============================================================================
# 5. SERVER RUNNER
# ==============================================================================
def get_local_ip():
    """Gets local network IP to display connection URL for phone."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "localhost"

def main():
    port = 4242
    server_address = ('0.0.0.0', port)
    httpd = http.server.HTTPServer(server_address, JarvisServer)
    
    local_ip = get_local_ip()
    print("==================================================")
    print(f" Jarvis Node Web Server Active!")
    print(f" Hyprland Socket Connected: {HYPR_SOCKET}")
    print(f" Open on your iPhone: http://{local_ip}:{port}/?key={KEY}")
    print("==================================================")

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Jarvis Node.")
        httpd.server_close()

if __name__ == "__main__":
    main()
