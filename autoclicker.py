import random
import threading
import time
import tkinter as tk

from pynput import keyboard, mouse

# ---- defaults (changeable in the GUI) ----
MIN_CPS = 6
MAX_CPS = 20
ARM_KEY = keyboard.Key.f6   # global hotkey: arm/disarm
QUIT_KEY = keyboard.Key.f7  # global hotkey: exit
# ------------------------------------------

controller = mouse.Controller()
clicking = threading.Event()
running = True
state = {
    "armed": False,
    "held": False,        # is the real mouse button physically down
    "gui_focused": True,  # never click while this window has focus
    "hold_mode": True,    # True = click only while holding, False = old toggle-spam
    "min": MIN_CPS,
    "max": MAX_CPS,
    "button": mouse.Button.left,
}


def update_clicking():
    active = (state["armed"] and not state["gui_focused"]
              and (state["held"] or not state["hold_mode"]))
    if active:
        clicking.set()
    else:
        clicking.clear()


def click_loop():
    while running:
        clicking.wait()
        if not running:
            break
        controller.click(state["button"])
        lo, hi = sorted((state["min"], state["max"]))
        time.sleep(random.uniform(1 / hi, 1 / lo))


def on_click(x, y, button, pressed, injected=False):
    if injected:  # our own synthetic clicks come back through the hook - ignore them
        return
    if button == state["button"]:
        state["held"] = pressed
        update_clicking()


def on_press(key, injected=False):
    # pynput runs on its own thread; hand GUI work to the tkinter thread
    if key == ARM_KEY:
        root.after(0, toggle_armed)
    elif key == QUIT_KEY:
        root.after(0, on_close)


root = tk.Tk()
root.title("7Clicker")
root.resizable(False, False)

min_var = tk.IntVar(value=MIN_CPS)
max_var = tk.IntVar(value=MAX_CPS)
right_var = tk.BooleanVar(value=False)
hold_var = tk.BooleanVar(value=True)


def apply_settings(*_):
    try:
        state["min"] = max(1, min_var.get())
        state["max"] = max(1, max_var.get())
    except tk.TclError:  # spinbox is empty/mid-edit
        return
    state["button"] = mouse.Button.right if right_var.get() else mouse.Button.left
    state["hold_mode"] = hold_var.get()
    update_clicking()


def toggle_armed():
    state["armed"] = not state["armed"]
    power.config(text="Disarm  (F6)" if state["armed"] else "Arm  (F6)")
    update_clicking()


def refresh_status():
    if not state["armed"]:
        status.config(text="OFF", fg="red")
    elif clicking.is_set():
        status.config(text="CLICKING", fg="green")
    else:
        status.config(text="ARMED", fg="orange")
    root.after(100, refresh_status)


def on_close():
    global running
    running = False
    clicking.set()  # unblock the click loop so it exits
    kb_listener.stop()
    ms_listener.stop()
    root.destroy()


def on_focus(focused):
    state["gui_focused"] = focused
    update_clicking()


status = tk.Label(root, text="OFF", fg="red", font=("Segoe UI", 22, "bold"))
status.grid(row=0, column=0, columnspan=2, pady=(10, 0))

power = tk.Button(root, text="Arm  (F6)", width=18, command=toggle_armed)
power.grid(row=1, column=0, columnspan=2, padx=14, pady=8)

tk.Label(root, text="Min CPS").grid(row=2, column=0, sticky="e", padx=(14, 4))
tk.Spinbox(root, from_=1, to=100, textvariable=min_var, width=6,
           command=apply_settings).grid(row=2, column=1, sticky="w", padx=(0, 14))
tk.Label(root, text="Max CPS").grid(row=3, column=0, sticky="e", padx=(14, 4))
tk.Spinbox(root, from_=1, to=100, textvariable=max_var, width=6,
           command=apply_settings).grid(row=3, column=1, sticky="w", padx=(0, 14))

tk.Checkbutton(root, text="Right click", variable=right_var,
               command=apply_settings).grid(row=4, column=0, columnspan=2)
tk.Checkbutton(root, text="Hold mode (click only while button held)", variable=hold_var,
               command=apply_settings).grid(row=5, column=0, columnspan=2)
tk.Label(root, text="Arm it, then hold the mouse button · F7 quits",
         fg="gray").grid(row=6, column=0, columnspan=2, padx=14, pady=(2, 10))

min_var.trace_add("write", apply_settings)
max_var.trace_add("write", apply_settings)
root.bind("<FocusIn>", lambda e: on_focus(True))
root.bind("<FocusOut>", lambda e: on_focus(False))
root.protocol("WM_DELETE_WINDOW", on_close)

threading.Thread(target=click_loop, daemon=True).start()
kb_listener = keyboard.Listener(on_press=on_press)
kb_listener.start()
ms_listener = mouse.Listener(on_click=on_click)
ms_listener.start()
refresh_status()
root.mainloop()
