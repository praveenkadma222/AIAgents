import time
import threading
import pyperclip
from pynput import keyboard
from PySide6.QtCore import QThread, Signal
from services.groq_service import improve_text

class HotkeyWorker(QThread):
    status_changed = Signal(str)

    def __init__(self, tone_getter, model_getter):
        super().__init__()
        self.tone_getter = tone_getter
        self.model_getter = model_getter
        self._stop_event = threading.Event()
        self.controller = keyboard.Controller()
        self.listener = None
        self._busy = threading.Lock()

    def run(self):
        try:
            self.listener = keyboard.GlobalHotKeys({
                "<ctrl>+<shift>+g": self.on_hotkey
            })
            self.listener.start()
            self.status_changed.emit("Ready. Select text in Teams and press Ctrl + Shift + G.")
            while not self._stop_event.wait(0.2):
                pass
        except Exception as exc:
            self.status_changed.emit(f"Hotkey could not start: {exc}")

    def on_hotkey(self):
        if not self._busy.acquire(blocking=False):
            return
        threading.Thread(target=self.process_selection, daemon=True).start()

    def process_selection(self):
        old_clipboard = ""
        try:
            self.status_changed.emit("Capturing selected text...")
            try:
                old_clipboard = pyperclip.paste()
            except Exception:
                old_clipboard = ""

            # Clear first so a missing selection cannot reuse stale clipboard text.
            pyperclip.copy("")
            with self.controller.pressed(keyboard.Key.ctrl):
                self.controller.press("c")
                self.controller.release("c")

            selected = ""
            for _ in range(15):
                time.sleep(0.08)
                selected = pyperclip.paste()
                if selected:
                    break

            if not selected.strip():
                self.status_changed.emit("No text captured. Select a sentence in Teams first.")
                return

            self.status_changed.emit("Improving your message with Groq...")
            corrected = improve_text(selected, self.tone_getter(), self.model_getter())

            pyperclip.copy(corrected)
            time.sleep(0.15)
            with self.controller.pressed(keyboard.Key.ctrl):
                self.controller.press("v")
                self.controller.release("v")

            self.status_changed.emit("Message corrected and inserted. Please review before sending.")
            time.sleep(1.2)
        except Exception as exc:
            self.status_changed.emit(f"Correction failed: {exc}")
        finally:
            try:
                pyperclip.copy(old_clipboard)
            except Exception:
                pass
            self._busy.release()

    def stop(self):
        self._stop_event.set()
        try:
            if self.listener:
                self.listener.stop()
        except Exception:
            pass
