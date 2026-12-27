# Jarvis Node

Move Hyprland windows and change workspace from a phone's browser. One Python file, nothing to install.

```
python3 jarvis_node.py
```

Run it inside Hyprland (0.57 or newer, with the Lua config) and open the address it prints on a phone on the same
Wi-Fi. The key in that address is new each time, and nothing works without it. It is plain HTTP, so use it on a network
you trust.

- **Pad:** hold to float the focused window, drag to move it.
- **Prev WS / Next WS:** the workspaces on this monitor.
- **Launcher:** opens rofi, which has to be installed.
