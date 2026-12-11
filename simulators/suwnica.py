
import tkinter as tk
import json
import threading
import time
import queue
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import sleep

# =====================================
# CONFIGURATION
# =====================================

WINDOW_WIDTH = 900
WINDOW_HEIGHT = 450

RAIL_LEFT = 75
RAIL_RIGHT = 825
RAIL_Y = 150

WAGON_WIDTH = 70
WAGON_HEIGHT = 35

MOVE_SPEED = 25  # pixels per second
TICK_MS = 16      # approximately 60 FPS

SCALE_STEP = 25

keypress_queue = queue.Queue()
keypress_token = 0

# =====================================
# APPLICATION STATE
# =====================================

movement = 0
# -1 = left
#  0 = stopped
#  1 = right

status_lock = threading.Lock()

status_snapshot = {
    "moving": False,
    "direction": "stopped",
    "position_px": round((RAIL_LEFT + RAIL_RIGHT) / 2 - RAIL_LEFT, 2)
}

last_tick = None


# =====================================
# WINDOW
# =====================================

root = tk.Tk()
root.title("Suwnica - symulator")
root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
root.resizable(False, False)
root.configure(bg="#25282c")


canvas = tk.Canvas(
    root,
    width=WINDOW_WIDTH,
    height=WINDOW_HEIGHT,
    bg="#25282c",
    highlightthickness=0
)

canvas.pack()


# =====================================
# RAIL
# =====================================

canvas.create_line(
    RAIL_LEFT,
    RAIL_Y,
    RAIL_RIGHT,
    RAIL_Y,
    fill="#aaaaaa",
    width=10
)

for x in range(RAIL_LEFT, RAIL_RIGHT + 1, 150):
    canvas.create_line(
        x,
        RAIL_Y - 15,
        x,
        RAIL_Y + 15,
        fill="#666666",
        width=3
    )


# =====================================
# MEASUREMENT SCALE
# =====================================

SCALE_Y = RAIL_Y + 35

canvas.create_line(
    RAIL_LEFT,
    SCALE_Y,
    RAIL_RIGHT,
    SCALE_Y,
    fill="white",
    width=2
)

position = 0

for x in range(RAIL_LEFT, RAIL_RIGHT + 1, SCALE_STEP):

    canvas.create_line(
        x,
        SCALE_Y,
        x,
        SCALE_Y + 12,
        fill="white",
        width=2
    )

    canvas.create_text(
        x,
        SCALE_Y + 25,
        text=str(position),
        fill="#cccccc",
        font=("Arial", 8)
    )

    position += SCALE_STEP


# =====================================
# WAGON
# =====================================

wagon_start_x = (RAIL_LEFT + RAIL_RIGHT) / 2

wagon = canvas.create_rectangle(
    wagon_start_x - WAGON_WIDTH / 2,
    RAIL_Y - 15,
    wagon_start_x + WAGON_WIDTH / 2,
    RAIL_Y + 15,
    fill="#ffcc00",
    outline="#222222",
    width=3
)

measurement_line = canvas.create_line(
    wagon_start_x, RAIL_Y,
    wagon_start_x, SCALE_Y,
    fill="red",
    width=2,
    dash=(4, 3)
)

canvas.coords(
    measurement_line,
    wagon_start_x, RAIL_Y,
    wagon_start_x, RAIL_Y + 50
)


# =====================================
# POSITION DISPLAY
# =====================================

position_text = canvas.create_text(
    WINDOW_WIDTH / 2,
    260,
    text="Position: 0 px",
    fill="white",
    font=("Arial", 16, "bold")
)


# =====================================
# MOVEMENT CONTROL
# =====================================

def start_movement(direction):
    global movement
    movement = direction


def stop_movement(event=None):
    global movement
    movement = 0


def move_wagon(dx):
    """Moves the wagon and its wheels."""

    canvas.move(wagon, dx, 0)
    canvas.move(measurement_line, dx, 0)


def get_wagon_center():
    x1, y1, x2, y2 = canvas.coords(wagon)
    return (x1 + x2) / 2


# =====================================
# MAIN MOVEMENT LOOP
# =====================================

def process_keypress_queue():
    global keypress_token

    while True:
        try:
            key, duration = keypress_queue.get_nowait()
        except queue.Empty:
            break
        sleep(0.2)


        direction = -1 if key == "q" else 1

        # Start simulated keypress
        keypress_token += 1
        current_token = keypress_token

        start_movement(direction)

        # Release after the requested duration
        def release_key(token=current_token):
            if token == keypress_token:
                stop_movement()

        root.after(duration, release_key)


def movement_tick():
    global last_tick

    process_keypress_queue()

    now = time.perf_counter()

    if last_tick is None:
        last_tick = now

    dt = now - last_tick
    last_tick = now

    actual_dx = 0

    if movement != 0:
        dx = movement * MOVE_SPEED * dt

        center = get_wagon_center()

        min_center = RAIL_LEFT + WAGON_WIDTH / 2
        max_center = RAIL_RIGHT - WAGON_WIDTH / 2

        new_center = max(
            min_center,
            min(max_center, center + dx)
        )

        actual_dx = new_center - center
        move_wagon(actual_dx)

    center = get_wagon_center()
    displayed_position = round(center - RAIL_LEFT, 2)

    canvas.itemconfig(
        position_text,
        text=f"Position: {round(displayed_position)} px"
    )

    # Update HTTP status snapshot
    direction = (
        "left" if movement == -1 else
        "right" if movement == 1 else
        "stopped"
    )

    with status_lock:
        status_snapshot["moving"] = abs(actual_dx) > 0.001
        status_snapshot["direction"] = direction
        status_snapshot["position_px"] = displayed_position

    root.after(TICK_MS, movement_tick)


# =====================================
# BUTTONS
# =====================================

def create_control_button(text, x, direction):
    button = tk.Button(
        root,
        text=text,
        font=("Arial", 16, "bold"),
        width=12,
        height=2,
        bg="#444a50",
        fg="white",
        activebackground="#666d75",
        activeforeground="white",
        relief="raised"
    )

    button.place(x=x, y=330)

    # Start immediately when mouse button is pressed
    button.bind(
        "<ButtonPress-1>",
        lambda event: start_movement(direction)
    )

    # Stop when mouse button is released
    button.bind(
        "<ButtonRelease-1>",
        stop_movement
    )

    # Also stop if mouse leaves the button while held
    button.bind(
        "<Leave>",
        lambda event: stop_movement()
    )

    return button


left_button = create_control_button(
    "◀ LEFT (Q)",
    250,
    -1
)

right_button = create_control_button(
    "(W) RIGHT ▶",
    520,
    1
)


# =====================================
# KEYBOARD CONTROL (OPTIONAL)
# =====================================

root.bind(
    "<KeyPress-Left>",
    lambda event: start_movement(-1)
)

root.bind(
    "<KeyPress-Right>",
    lambda event: start_movement(1)
)

root.bind(
    "<KeyRelease-Left>",
    stop_movement
)

root.bind(
    "<KeyRelease-Right>",
    stop_movement
)

root.bind(
    "<FocusOut>",
    stop_movement
)

# keyboard shortcuts
root.bind(
    "<KeyPress-q>",
    lambda event: start_movement(-1)
)

root.bind(
    "<KeyRelease-q>",
    stop_movement
)

root.bind(
    "<KeyPress-w>",
    lambda event: start_movement(1)
)

root.bind(
    "<KeyRelease-w>",
    stop_movement
)

# =====================================
# HTTP STATUS SERVER
# =====================================

class StatusHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        if self.path != "/status":
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"Not found")
            return

        # Safely read the latest simulation status
        with status_lock:
            status = status_snapshot.copy()

        response = json.dumps(status).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()

        self.wfile.write(response)

    def do_POST(self):
        if self.path != "/keypress":
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"Not found")
            return

        try:
            content_length = int(self.headers.get("Content-Length", 0))

            if content_length <= 0 or content_length > 4096:
                raise ValueError("Invalid request size")

            body = self.rfile.read(content_length)
            data = json.loads(body)

            key = str(data.get("key", "")).lower()
            duration = int(data.get("duration", 0))

            if key not in ("q", "w"):
                raise ValueError("Key must be q or w")

            # Send command to Tkinter main thread
            keypress_queue.put((key, duration))

            response = json.dumps({
                "accepted": True,
                "key": key,
                "duration_ms": duration
            }).encode("utf-8")

            self.send_response(202)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)

        except (ValueError, TypeError, json.JSONDecodeError):
            response = json.dumps({
                "accepted": False,
                "error": "Invalid JSON or parameters. Expected key=q/w and duration=1..60000 ms."
            }).encode("utf-8")

            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)

    def log_message(self, format, *args):
        pass  # Disable HTTP request logging


http_server = ThreadingHTTPServer(
    ("0.0.0.0", 8001),
    StatusHandler
)

http_thread = threading.Thread(
    target=http_server.serve_forever,
    daemon=True
)

http_thread.start()

print("HTTP interface: http://0.0.0.0:8001")


# =====================================
# CLEAN SHUTDOWN
# =====================================

def on_close():
    global movement

    movement = 0

    http_server.shutdown()
    http_server.server_close()

    root.destroy()


root.protocol("WM_DELETE_WINDOW", on_close)


# =====================================
# START
# =====================================

movement_tick()

root.mainloop()
