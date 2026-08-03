import socket
import os
import sys

# --- 1. NETWORK SETUP (Listening to the iPhone) ---
UDP_IP = "0.0.0.0" 
UDP_PORT = 4242

# --- 2. HYPRLAND IPC SOCKET SETUP ---
# Hyprland > 0.40.0 uses XDG_RUNTIME_DIR for its sockets
xdg_runtime_dir = os.environ.get("XDG_RUNTIME_DIR")
his = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")

if not xdg_runtime_dir or not his:
    print("FATAL: Not running inside a Hyprland session (Environment variables missing).")
    sys.exit(1)

# .socket.sock is used for sending commands to the compositor
HYPR_SOCKET = f"{xdg_runtime_dir}/hypr/{his}/.socket.sock"

def dispatch(command_string):
    """
    Connects directly to the Hyprland UNIX socket and sends an IPC command.
    This is infinitely faster than running `subprocess.run(["hyprctl"...])` 
    because it bypasses the shell entirely.
    """
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.connect(HYPR_SOCKET)
            # The socket expects the format: "dispatch <dispatcher> <args>"
            ipc_payload = f"dispatch {command_string}"
            s.sendall(ipc_payload.encode('utf-8'))
            
            # We don't necessarily need to read the response for movement, 
            # but it prevents broken pipe errors.
            s.settimeout(0.05)
            s.recv(1024) 
    except Exception as e:
        print(f"IPC Error: {e}")

# --- 3. STATE MANAGEMENT ---
is_pinching = False

# --- 4. MAIN EVENT LOOP ---
def main():
    global is_pinching
    
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((UDP_IP, UDP_PORT))
    print(f"Jarvis Node active on port {UDP_PORT}. Connected to Hyprland socket.")

    while True:
        data, addr = sock.recvfrom(1024)
        packet = data.decode('utf-8').strip().split()
        
        if not packet:
            continue

        command = packet[0]

        # ---------------------------------------------------------
        # MOMENTARY LAYER: WINDOW GRABBING
        # ---------------------------------------------------------
        if command == "PINCH_START":
            is_pinching = True
            print("Action: Grab")
            # Optional: Force the window into floating mode so it can actually be moved
            dispatch("setfloating") 

        elif command == "PINCH_END":
            is_pinching = False
            print("Action: Drop")

        elif command == "MOVE" and is_pinching:
            # Expecting: "MOVE <dx> <dy>"
            try:
                dx, dy = packet[1], packet[2]
                # Natively moves the currently focused window across your screen
                dispatch(f"moveactive {dx} {dy}")
            except IndexError:
                pass

        # ---------------------------------------------------------
        # DISCRETE GESTURES: WORKSPACE SWIPING
        # ---------------------------------------------------------
        elif command == "SWIPE_LEFT":
            print("Action: Workspace Next")
            dispatch("workspace e+1")
            
        elif command == "SWIPE_RIGHT":
            print("Action: Workspace Previous")
            dispatch("workspace e-1")

        # ---------------------------------------------------------
        # REPLACING THE KEYBOARD MACRO WITH NATIVE IPC
        # ---------------------------------------------------------
        elif command == "PALM_OPEN":
            print("Action: App Launcher / Kill Window")
            
            # Instead of simulating SUPER+SHIFT+Q, just tell Hyprland to kill the window!
            # dispatch("killactive")
            
            # Or, instead of simulating SUPER+SPACE, directly launch your app runner:
            dispatch("exec rofi -show drun")

if __name__ == "__main__":
    main()