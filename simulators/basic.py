
import tkinter as tk
import threading
import json
import queue

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


# =====================================
# SHARED APPLICATION STATE
# =====================================
LED_WAIT_TIME_MS = 1000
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
DEFAULT_LED_colourS = led_colours.copy()

state_lock = threading.Lock()

# Button action dictionaries
button_actions = {}
key_actions = {}

# Queue for HTTP commands
http_command_queue = queue.Queue()


# =====================================
# TKINTER GUI
# =====================================

root = tk.Tk()
root.title("Machine Operator Panel")
root.geometry("720x450")
root.configure(bg="#25282c")

canvas = tk.Canvas(
    root,
    width=720,
    height=450,
    bg="#25282c",
    highlightthickness=0
)
canvas.pack()

leds = {}


# =====================================
# DRAW LEDS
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
        x-20, y-10,
        x+20, y+30,
        fill=led_colours[name],
        outline="black",
        width=2
    )


# =====================================
# LED CONTROL
# =====================================

def reset_state():
    # with state_lock:
        for key in led_states:
            led_states[key] = DEFAULT_LED_STATES[key]

        for key in led_colours:
            led_colours[key] = DEFAULT_LED_colourS[key]
            canvas.itemconfig(
                leds[key],
                fill=led_colours[key]
            )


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


# =====================================
# E-STOP BLINKING
# =====================================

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
# OPERATOR BUTTONS
# =====================================

def create_button(name, x, y, shape, colour, key, led, function, i_led=None):

    size = 30

    if shape == "circle":

        button = canvas.create_oval(
            x-size/2, y-size/2,
            x+size/2, y+size/2,
            fill=colour,
            outline="#111111",
            width=3,
            tags=("button_" + name,)
        )

    else:

        button = canvas.create_rectangle(
            x-size/2, y-size/2,
            x+size/2, y+size/2,
            fill=colour,
            outline="#111111",
            width=3,
            tags=("button_" + name,)
        )

    # Button caption

    canvas.create_text(
        x, y+size+5,
        text=name,
        fill="white",
        font=("Arial", 13)
    )

    # Keyboard shortcut caption

    canvas.create_text(
        x, y+size+30,
        text=f"[{key.upper()}]",
        fill="#aaaaaa",
        font=("Arial", 10)
    )

    # =================================
    # BUTTON ACTION
    # =================================

    def action(event=None, duration_ms=0):

        # Duration for future
        # short-press / long-press logic.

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

        if get_state("E-STOP") == "on" and name not in ["E-STOP", "Reset"]:
            return

        # Simulate valve movement

        if i_led is not None:

            if function != get_state(led):

                set_led(i_led, "green")
                set_state(i_led, "on")

                root.after(LED_WAIT_TIME_MS, update_led)

        else:

            root.after(0, update_led)

    # =================================
    # REGISTER BUTTON ACTIONS
    # =================================

    button_actions[name] = action
    key_actions[key.lower()] = action

    # Mouse click

    canvas.tag_bind(
        "button_" + name,
        "<Button-1>",
        action
    )

    # Keyboard shortcut

    root.bind(key, action)


# =====================================
# CREATE BUTTONS
# =====================================

create_button(
    "Open Valve 1", 100, 220,
    "circle", "green", "q",
    "Valve 1", "on", i_led="Valve 1 Moving"
)

create_button(
    "Close Valve 1", 270, 220,
    "circle", "blue", "w",
    "Valve 1", "off", i_led="Valve 1 Moving"
)

create_button(
    "Open Valve 2", 100, 310,
    "circle", "green", "a",
    "Valve 2", "on", i_led="Valve 2 Moving"
)

create_button(
    "Close Valve 2", 270, 310,
    "circle", "blue", "s",
    "Valve 2", "off", i_led="Valve 2 Moving"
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

            key, duration_ms = http_command_queue.get_nowait()

            action = key_actions.get(key)

            if action is not None:
                action(duration_ms=duration_ms)

    except queue.Empty:
        pass

    # Check queue again in 50 ms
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

        if self.path == "/status":

            with state_lock:

                response = {
                    "leds": led_states.copy()
                }

            self.send_json(200, response)
        elif self.path == "/reset":

            with state_lock:
                print("Resetting state...")
                reset_state()
                response = {
                    "state": "Reset. Request status to confirm."
                }
            self.send_json(200, response)

        else:

            self.send_json(404, {
                "error": "Endpoint not found"
            })

    def do_POST(self):

        if self.path == "/keypress":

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

                request = json.loads(body)

                key = request.get("key")
                duration_ms = request.get("duration_ms")

                # Validate key

                if not isinstance(key, str) or len(key) != 1:
                    self.send_json(400, {
                        "error": "Key must be a single character"
                    })
                    return

                key = key.lower()

                # Validate duration

                if (
                    isinstance(duration_ms, bool)
                    or not isinstance(duration_ms, int)
                    or not 0 <= duration_ms <= 60000
                ):
                    self.send_json(400, {
                        "error": "duration_ms must be an integer between 0 and 60000"
                    })
                    return

                # Check whether key exists

                if key not in key_actions:

                    self.send_json(404, {
                        "error": f"No button assigned to key '{key}'"
                    })
                    return

                # Queue command for Tkinter main thread

                http_command_queue.put(
                    (key, duration_ms)
                )

                self.send_json(202, {
                    "status": "accepted",
                    "key": key,
                    "duration_ms": duration_ms
                })

            except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
                self.send_json(400, {
                    "error": "Invalid JSON request"
                })

            except Exception:
                self.send_json(500, {
                    "error": "Internal server error"
                })

        else:

            self.send_json(404, {
                "error": "Endpoint not found"
            })

    def log_message(self, format, *args):
        pass


# =====================================
# START HTTP SERVER
# =====================================

server = ThreadingHTTPServer(
    ("0.0.0.0", 8000),
    RequestHandler
)

server_thread = threading.Thread(
    target=server.serve_forever,
    daemon=True
)

server_thread.start()

print("HTTP server running at http://0.0.0.0:8000")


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

blink_estop()
process_http_commands()


# =====================================
# MAIN LOOP
# =====================================

root.mainloop()
