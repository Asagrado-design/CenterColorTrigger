@Asagrado-design ➜ /workspaces/CenterColorTrigger (main) $
import tkinter as tk
from tkinter import ttk
import threading
import time
import ctypes
import numpy as np
import mss
from pynput import keyboard, mouse
from pynput.mouse import Button
from PIL import Image, ImageTk

class CenterColorTrigger:
    def __init__(self, root):
        self.root = root
        self.root.title("Center Color Trigger")
        self.root.geometry("420x490")
        self.active = False
        self.baseline = None
        self.armed = True
        self.lock = threading.Lock()
        self.mouse = mouse.Controller()

        self.diameter = tk.DoubleVar(value=2.0)
        self.sensitivity = tk.IntVar(value=75)
        self.color_threshold = tk.IntVar(value=30)
        self.delay = tk.IntVar(value=0)

        self.status = tk.StringVar(value="ОЖИДАНИЕ — удерживайте X")
        self.percent = tk.StringVar(value="Изменение: 0%")

        self.build_ui()
        self.listener = keyboard.Listener(
            on_press=self.key_down,
            on_release=self.key_up
        )
        self.listener.start()
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def build_ui(self):
        frame = ttk.Frame(self.root, padding=18)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="CENTER COLOR TRIGGER",
                  font=("Arial", 16, "bold")).pack(pady=10)

        ttk.Label(frame, textvariable=self.status,
                  font=("Arial", 11, "bold")).pack(pady=8)

        ttk.Label(frame, textvariable=self.percent).pack(pady=5)

        self.add_setting(frame, "Диаметр зоны (мм)", self.diameter, 0.5, 10, 0.5)
        self.add_setting(frame, "Чувствительность (%)", self.sensitivity, 1, 100, 1)
        self.add_setting(frame, "Порог изменения цвета", self.color_threshold, 1, 255, 1)
        self.add_setting(frame, "Задержка перед кликом (мс)", self.delay, 0, 3000, 10)

        ttk.Separator(frame).pack(fill="x", pady=15)

        ttk.Label(
            frame,
            text="Удерживайте X для активации.\n"
                 "При отпускании X мониторинг прекращается.\n"
                 "Клик выполняется в текущем положении курсора.",
            justify="center"
        ).pack(pady=8)

        ttk.Label(frame, text="Windows 11 x64",
                  foreground="gray").pack(side="bottom", pady=5)

    def add_setting(self, parent, title, variable, minimum, maximum, step):
        box = ttk.Frame(parent)
        box.pack(fill="x", pady=6)
        ttk.Label(box, text=title).pack(anchor="w")
        ttk.Scale(
            box, from_=minimum, to=maximum,
            variable=variable, orient="horizontal"
        ).pack(fill="x")
        ttk.Label(box, textvariable=variable).pack(anchor="e")

    def get_region(self):
        with mss.mss() as sct:
            monitor = sct.monitors[1]
            dpi = ctypes.windll.user32.GetDpiForSystem()
            radius = max(1, round(
                self.diameter.get() * dpi / 25.4 / 2
            ))
            cx = monitor["width"] // 2
            cy = monitor["height"] // 2
            left = max(0, cx - radius)
            top = max(0, cy - radius)
            width = min(monitor["width"] - left, radius * 2 + 1)
            height = min(monitor["height"] - top, radius * 2 + 1)
            shot = np.array(sct.grab({
                "left": left, "top": top,
                "width": width, "height": height
            }))[:, :, :3]

        yy, xx = np.ogrid[:height, :width]
        mask = (xx - width // 2)**2 + (yy - height // 2)**2 <= radius**2
        return shot[mask]

    def key_down(self, key):
        try:
            if key.char and key.char.lower() == "x":
                with self.lock:
                    if not self.active:
                        self.baseline = self.get_region()
                        self.active = True
                        self.armed = True
                        self.root.after(0, lambda: self.status.set("АКТИВНО — X удерживается"))
                        threading.Thread(target=self.monitor, daemon=True).start()
        except (AttributeError, Exception):
            pass

    def key_up(self, key):
        try:
            if key.char and key.char.lower() == "x":
                with self.lock:
                    self.active = False
                    self.baseline = None
                self.root.after(0, lambda: self.status.set("ОЖИДАНИЕ — удерживайте X"))
                self.root.after(0, lambda: self.percent.set("Изменение: 0%"))
        except (AttributeError, Exception):
            pass

    def monitor(self):
        while True:
            with self.lock:
                if not self.active or self.baseline is None:
                    break
                baseline = self.baseline.copy()

            try:
                current = self.get_region()
                if len(current) != len(baseline):
                    continue

                diff = np.max(
                    np.abs(current.astype(np.int16) -
                           baseline.astype(np.int16)), axis=1
                )
                changed = np.count_nonzero(diff >= self.color_threshold.get())
                percentage = changed / len(diff) * 100

                self.root.after(
                    0, lambda p=percentage:
                    self.percent.set(f"Изменение: {p:.1f}%")
                )

                if percentage < self.sensitivity.get():
                    self.armed = True

                if percentage >= self.sensitivity.get() and self.armed:
                    self.armed = False
                    delay = self.delay.get() / 1000
                    time.sleep(delay)

                    with self.lock:
                        still_active = self.active

                    if still_active:
                        self.mouse.click(Button.left, 1)

                time.sleep(0.05)

            except Exception:
                time.sleep(0.1)

    def close(self):
        with self.lock:
            self.active = False
        self.listener.stop()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = CenterColorTrigger(root)
    root.mainloop()
PY