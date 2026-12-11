
import tkinter as tk
import threading
import json
import queue
import time

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse


# =====================================
# CONFIGURATION
# =====================================

VALVE_FLOW_RATE = 10.0       # Tank points per second at 100% opening
VALVE_MOVE_RATE = 1       # Valve opening points per second
TANK_CAPACITY = 1000.0      # Maximum tank level

LED_WAIT_TIME_MS = 500
TANK_UPDATE_INTERVAL_MS = 50

HTTP_HOST = "0.0.0.0"
HTTP_PORT = 8000

WINDOW_WIDTH = 1100
WINDOW_HEIGHT = 650


# =====================================
# SHARED APPLICATION STATE
# =====================================

tank_states = {
    "Tank A": 0.0
}

valve_states = {
    "Valve 1": 0.0,
    "Valve 2": 0.0
}

led_states = {
    "Valve 1": "off",
    "Valve 2": "off",
    "E-STOP": "off",
    "Valve 1 Moving": "off",
    "Valve 2 Moving": "off",
}

led_colours = {
    "Valve 1": "red",
    "Valve 2": "red",
    "E-STOP": "grey",
    "Valve 1 Moving": "grey",
    "Valve 2 Moving": "grey",
}

DEFAULT_LED_STATES = led_states.copy()
DEFAULT_LED_COLOURS = led_colours.copy()

state_lock = threading.Lock()

button_actions = {}
key_actions = {}

http_command_queue = queue.Queue()


# =====================================
# TKINTER GUI
# =====================================

root = tk.Tk()
root.title("Machine Operator Panel")
root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
root.configure(bg="#25282c")
# root.resizable(False, False)

canvas = tk.Canvas(
    root,
    width=WINDOW_WIDTH,
    height=WINDOW_HEIGHT,
    bg="#25282c",
    highlightthickness=0
)
canvas.pack()

leds = {}


# =====================================
# DRAW OPERATOR PANEL
# =====================================

led_data = [
    ("Valve 1", 100, 65),
    ("Valve 2", 270, 65),
    ("E-STOP", 440, 65),
    ("Valve 1 Moving", 100, 145),
    ("Valve 2 Moving", 270, 145),
]

for name, x, y in led_data:

    canvas.create_text(
        x, y - 25,
        text=name,
        fill="white",
        font=("Arial", 14)
    )

    leds[name] = canvas.create_oval(
        x - 20, y - 10,
        x + 20, y + 30,
        fill=led_colours[name],
        outline="black",
        width=2
    )


# =====================================
# TANK A VISUALISATION
# =====================================

TANK_X1 = 800
TANK_Y1 = 200
TANK_X2 = 1000
TANK_Y2 = 400

TANK_WIDTH = TANK_X2 - TANK_X1
TANK_HEIGHT = TANK_Y2 - TANK_Y1

canvas.create_text(
    (TANK_X1 + TANK_X2) / 2,
    90,
    text="TANK A",
    fill="white",
    font=("Arial", 22, "bold")
)

# Tank outer border / empty tank
tank_outline = canvas.create_rectangle(
    TANK_X1,
    TANK_Y1,
    TANK_X2,
    TANK_Y2,
    fill="white",
    outline="#dcdcdc",
    width=4
)

# Water level rectangle
water_rect = canvas.create_rectangle(
    TANK_X1 + 4,
    TANK_Y2 - 4,
    TANK_X2 - 4,
    TANK_Y2 - 4,
    fill="#1688e8",
    outline=""
)
# HERE CREATE TANK TEXT
tank_level_text = canvas.create_text(
    (TANK_X1 + TANK_X2) / 2,
    TANK_Y2 + 130,
    text="0 / 1000",
    fill="white",
    font=("Arial", 15, "bold")
)

tank_percentage_text = canvas.create_text(
    (TANK_X1 + TANK_X2) / 2,
    TANK_Y2 + 155,
    text="0.0%",
    fill="#3498db",
    font=("Arial", 13)
)

# =====================================
# VALVE INFORMATION
# =====================================

valve1_info = canvas.create_text(
    TANK_X1,
    TANK_Y1-36,
    text="Valve 1: 0.0%",
    fill="white",
    font=("Arial", 12)
)

valve2_info = canvas.create_text(
    TANK_X1,
    TANK_Y2+36,
    text="Valve 2: 0.0%",
    fill="white",
    font=("Arial", 12)
)


# =====================================
# LED CONTROL
# =====================================

def set_led(name, colour):

    with state_lock:
        led_colours[name] = colour

    canvas.itemconfig(
        leds[name],
        fill=colour
    )


def get_state(name):

    with state_lock:
        return led_states[name]


def set_state(name, state):

    with state_lock:
        led_states[name] = state


def reset_state():

    with state_lock:

        for key in led_states:
            led_states[key] = DEFAULT_LED_STATES[key]

        for key in led_colours:
            led_colours[key] = DEFAULT_LED_COLOURS[key]

        for key in valve_states:
            valve_states[key] = 0.0

        tank_states["Tank A"] = 0.0

    for key in led_states:
        canvas.itemconfig(
            leds[key],
            fill=led_colours[key]
        )

    update_tank_visual()


def blink_estop():

    current = canvas.itemcget(
        leds["E-STOP"],
        "fill"
    )

    if get_state("E-STOP") == "on":

        new_colour = "yellow" if current == "red" else "red"

        set_led("E-STOP", new_colour)

        root.after(500, blink_estop)


# =====================================
# TANK VISUAL UPDATE
# =====================================

def update_tank_visual():

    with state_lock:

        level = tank_states["Tank A"]
        valve1 = valve_states["Valve 1"]
        valve2 = valve_states["Valve 2"]

    level = max(0.0, min(TANK_CAPACITY, level))

    fill_ratio = level / TANK_CAPACITY

    water_height = TANK_HEIGHT * fill_ratio

    water_top = TANK_Y2 - 4 - water_height

    canvas.coords(
        water_rect,
        TANK_X1 + 4,
        water_top,
        TANK_X2 - 4,
        TANK_Y2 - 4
    )

    canvas.itemconfig(
        tank_level_text,
        text=f"{level:.1f} / {TANK_CAPACITY:.0f}"
    )

    canvas.itemconfig(
        tank_percentage_text,
        text=f"{fill_ratio * 100:.1f}%"
    )

    canvas.itemconfig(
        valve1_info,
        text=f"Valve 1: {valve1 * 100:.1f}%"
    )

    canvas.itemconfig(
        valve2_info,
        text=f"Valve 2: {valve2 * 100:.1f}%"
    )

# =====================================
# PIPE AND VALVE VISUALISATION
# =====================================

# # Tank position – adjust these to match your tank rectangle
# TANK_X1 = 850
# TANK_Y1 = 230
# TANK_X2 = 1030
# TANK_Y2 = 500

PIPE_COLOUR = "#%02x%02x%02x"
VALVE_COLOUR = "#a0a0a0"
PIPE_WIDTH = 8

def draw_vertical_valve(x, y, opening, tag):
    """
    Draws a vertical pipe valve.
    opening: 0.0 = closed, 1.0 = fully open.
    """

    opening = max(0.0, min(1.0, opening))

    # Distance between the two triangle tips
    gap = opening * 18

    # Triangle size
    half_width = 15
    half_height = 18
    pipe_colour = PIPE_COLOUR % ( 255 - int(255*opening),255 - int(255*opening) , 255)
    # Pipe behind the valve
    canvas.create_line(
        x, y - 35,
        x, y + 35,
        fill=pipe_colour,
        width=PIPE_WIDTH,
        tags=(tag,)
    )

    # Upper triangle points down
    canvas.create_polygon(
        x - half_width, y - half_height,
        x - half_width, y + half_height,
        x - gap / 2, y,
        fill=VALVE_COLOUR,
        outline="black",
        width=2,
        tags=(tag,)
    )

    # Lower triangle points up
    canvas.create_polygon(
        x + half_width, y - half_height,
        x + half_width, y + half_height,
        x + gap / 2, y,
        fill=VALVE_COLOUR,
        outline="black",
        width=2,
        tags=(tag,)
    )

def update_pipe_valves():
    """Redraws valves according to their current opening."""

    canvas.delete("valve_1_symbol")
    canvas.delete("valve_2_symbol")

    tank_centre_x = (TANK_X1 + TANK_X2) / 2

    with state_lock:
        valve_1_opening = valve_states["Valve 1"]
        valve_2_opening = valve_states["Valve 2"]

    draw_vertical_valve(
        tank_centre_x,
        TANK_Y1-36,
        valve_1_opening,
        "valve_1_symbol"
    )

    draw_vertical_valve(
        tank_centre_x,
        TANK_Y2+36,
        valve_2_opening,
        "valve_2_symbol"
    )

# =====================================
# TANK SIMULATION LOOP
# =====================================

def tank_tick():

    global last_tank_update

    now = time.monotonic()

    dt = min(now - last_tank_update, 0.2)

    last_tank_update = now

    with state_lock:

        # Determine target valve positions

        target_valve1 = (
            1.0 if led_states["Valve 1"] == "on" else 0.0
        )

        target_valve2 = (
            1.0 if led_states["Valve 2"] == "on" else 0.0
        )

        # Move valves gradually

        for name, target in [
            ("Valve 1", target_valve1),
            ("Valve 2", target_valve2)
        ]:

            current = valve_states[name]

            if current < target:

                current = min(
                    target,
                    current + VALVE_MOVE_RATE * dt
                )

            elif current > target:

                current = max(
                    target,
                    current - VALVE_MOVE_RATE * dt
                )

            valve_states[name] = current

        # Calculate tank flow

        inlet_flow = (
            valve_states["Valve 1"] * VALVE_FLOW_RATE
        )

        outlet_flow = (
            valve_states["Valve 2"] * VALVE_FLOW_RATE
        )

        net_flow = inlet_flow - outlet_flow

        tank_states["Tank A"] += net_flow * dt

        # Tank limits

        tank_states["Tank A"] = max(
            0.0,
            min(TANK_CAPACITY, tank_states["Tank A"])
        )

    update_tank_visual()
    update_pipe_valves()
    root.after(TANK_UPDATE_INTERVAL_MS, tank_tick)


# =====================================
# OPERATOR BUTTONS
# =====================================

def create_button(
    name,
    x,
    y,
    shape,
    colour,
    key,
    led,
    function,
    i_led=None
):

    size = 30

    if shape == "circle":

        button = canvas.create_oval(
            x - size / 2,
            y - size / 2,
            x + size / 2,
            y + size / 2,
            fill=colour,
            outline="#111111",
            width=3,
            tags=("button_" + name,)
        )

    else:

        button = canvas.create_rectangle(
            x - size / 2,
            y - size / 2,
            x + size / 2,
            y + size / 2,
            fill=colour,
            outline="#111111",
            width=3,
            tags=("button_" + name,)
        )

    canvas.create_text(
        x,
        y + size + 5,
        text=name,
        fill="white",
        font=("Arial", 13)
    )

    canvas.create_text(
        x,
        y + size + 30,
        text=f"[{key.upper()}]",
        fill="#aaaaaa",
        font=("Arial", 10)
    )

    # =================================
    # BUTTON ACTION
    # =================================

    def action(event=None, duration_ms=0):

        print(f"{name} triggered. Duration: {duration_ms} ms")

        def update_led():

            match function:

                case "on":

                    set_led(led, "green")
                    set_state(led, "on")

                    if i_led is not None:

                        set_led(i_led, "grey")
                        set_state(i_led, "off")

                case "off":

                    set_led(led, "red")
                    set_state(led, "off")

                    if i_led is not None:

                        set_led(i_led, "grey")
                        set_state(i_led, "off")

                case "E-STOP":

                    if get_state("E-STOP") == "off":

                        set_state("E-STOP", "on")
                        blink_estop()

                case "reset":

                    set_state("E-STOP", "off")
                    set_led("E-STOP", "grey")

                case _:
                    pass

        # Block normal operation while E-STOP is active

        if (
            get_state("E-STOP") == "on"
            and name not in ["E-STOP", "Reset"]
        ):
            return

        # Simulate valve movement indication

        if i_led is not None:

            if function != get_state(led):

                set_led(i_led, "green")
                set_state(i_led, "on")

                root.after(
                    LED_WAIT_TIME_MS,
                    update_led
                )

        else:

            root.after(0, update_led)

    # =================================
    # REGISTER BUTTON ACTIONS
    # =================================

    button_actions[name] = action
    key_actions[key.lower()] = action

    canvas.tag_bind(
        "button_" + name,
        "<Button-1>",
        action
    )

    root.bind(key, action)


# =====================================
# CREATE BUTTONS
# =====================================

create_button(
    "Open Valve 1", 100, 220,
    "circle", "green", "q",
    "Valve 1", "on",
    i_led="Valve 1 Moving"
)

create_button(
    "Close Valve 1", 270, 220,
    "circle", "blue", "w",
    "Valve 1", "off",
    i_led="Valve 1 Moving"
)

create_button(
    "Open Valve 2", 100, 310,
    "circle", "green", "a",
    "Valve 2", "on",
    i_led="Valve 2 Moving"
)

create_button(
    "Close Valve 2", 270, 310,
    "circle", "blue", "s",
    "Valve 2", "off",
    i_led="Valve 2 Moving"
)

create_button(
    "E-STOP", 440, 220,
    "circle", "red", "r",
    "E-STOP", "E-STOP"
)

create_button(
    "Reset", 610, 220,
    "circle", "blue", "t",
    "E-STOP", "reset"
)


# =====================================
# EXTERNAL BUTTON ACTIONS
# =====================================

def open_both_valves():

    button_actions["Open Valve 1"]()
    button_actions["Open Valve 2"]()


def close_both_valves():

    button_actions["Close Valve 1"]()
    button_actions["Close Valve 2"]()


# =====================================
# PROCESS HTTP COMMANDS
# =====================================

def process_http_commands():

    try:

        while True:

            command = http_command_queue.get_nowait()

            if command[0] == "__reset__":

                reset_state()
                continue

            key, duration_ms = command

            action = key_actions.get(key)

            if action is not None:
                action(duration_ms=duration_ms)

    except queue.Empty:
        pass

    root.after(50, process_http_commands)


# =====================================
# HTTP SERVER
# =====================================

class RequestHandler(BaseHTTPRequestHandler):

    def send_json(self, status, response):

        data = json.dumps(response).encode("utf-8")

        self.send_response(status)

        self.send_header(
            "Content-Type",
            "application/json"
        )

        self.send_header(
            "Content-Length",
            str(len(data))
        )

        self.end_headers()

        self.wfile.write(data)

    def do_GET(self):

        path = urlparse(self.path).path

        if path == "/status":

            with state_lock:

                response = {
                    "leds": led_states.copy(),
                    "tank": tank_states.copy(),
                    "valves": valve_states.copy()
                }

            self.send_json(200, response)

        elif path == "/reset":

            http_command_queue.put(("__reset__", 0))

            self.send_json(202, {
                "status": "reset accepted"
            })

        else:

            self.send_json(404, {
                "error": "Endpoint not found"
            })

    def do_POST(self):

        if self.path != "/keypress":

            self.send_json(404, {
                "error": "Endpoint not found"
            })

            return

        try:

            content_length = int(
                self.headers.get("Content-Length", 0)
            )

            if content_length <= 0 or content_length > 4096:

                self.send_json(400, {
                    "error": "Invalid request size"
                })

                return

            body = self.rfile.read(content_length)

            request = json.loads(body.decode("utf-8"))

            if not isinstance(request, dict):

                self.send_json(400, {
                    "error": "JSON object required"
                })

                return

            key = request.get("key")
            duration_ms = request.get("duration_ms")

            if not isinstance(key, str) or len(key) != 1:

                self.send_json(400, {
                    "error": "Key must be a single character"
                })

                return

            key = key.lower()

            if (
                isinstance(duration_ms, bool)
                or not isinstance(duration_ms, int)
                or not 0 <= duration_ms <= 60000
            ):

                self.send_json(400, {
                    "error": "duration_ms must be an integer between 0 and 60000"
                })

                return

            if key not in key_actions:

                self.send_json(404, {
                    "error": f"No button assigned to key '{key}'"
                })

                return

            http_command_queue.put(
                (key, duration_ms)
            )

            self.send_json(202, {
                "status": "accepted",
                "key": key,
                "duration_ms": duration_ms
            })

        except (
            json.JSONDecodeError,
            UnicodeDecodeError,
            ValueError
        ):

            self.send_json(400, {
                "error": "Invalid JSON request"
            })

        except Exception:

            self.send_json(500, {
                "error": "Internal server error"
            })

    def log_message(self, format, *args):
        pass


# =====================================
# START HTTP SERVER
# =====================================

server = ThreadingHTTPServer(
    (HTTP_HOST, HTTP_PORT),
    RequestHandler
)

server_thread = threading.Thread(
    target=server.serve_forever,
    daemon=True
)

server_thread.start()

print(f"HTTP server running at http://{HTTP_HOST}:{HTTP_PORT}")


# =====================================
# CLEAN SHUTDOWN
# =====================================

def on_close():

    server.shutdown()
    server.server_close()
    root.destroy()


root.protocol(
    "WM_DELETE_WINDOW",
    on_close
)


# =====================================
# START BACKGROUND TASKS
# =====================================

last_tank_update = time.monotonic()

blink_estop()
process_http_commands()
tank_tick()


# =====================================
# MAIN LOOP
# =====================================

root.mainloop()
