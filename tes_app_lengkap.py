import tkinter as tk
from tkinter import messagebox
import threading
import time
import numpy as np
from collections import Counter
import joblib

from scipy.signal import welch
from brainflow.board_shim import BoardShim, BrainFlowInputParams, BoardIds

# =======================
# CONFIG
# =======================
BOARD_ID = BoardIds.CYTON_BOARD.value
SERIAL_PORT = "COM5"
FS = 250

COG_LABELS = [0, 1, 2, 3]
CREA_LABELS = [0, 1, 2, 3]

COG_MODEL_PATH = "model_cognitive.pkl"
CREA_MODEL_PATH = "model_cognitive.pkl"

# =======================
# LOAD MODELS
# =======================
cognitive_model = joblib.load(COG_MODEL_PATH)
creative_model = joblib.load(CREA_MODEL_PATH)

# =======================
# EEG PREPROCESSING
# =======================
def extract_features(eeg_data):
    features = []
    for ch in eeg_data:
        freqs, psd = welch(ch, fs=FS, nperseg=FS)

        def bp(lo, hi):
            idx = (freqs >= lo) & (freqs <= hi)
            return np.mean(psd[idx])

        features.extend([
            bp(1, 4),    # delta
            bp(4, 8),    # theta
            bp(8, 13),   # alpha
            bp(13, 30)   # beta
        ])
    return np.array(features).reshape(1, -1)

# =======================
# EEG ENGINE
# =======================
class EEGEngine:
    def __init__(self, model, labels):
        self.model = model
        self.labels = labels
        self.running = False
        self.counter = Counter()
        self.hit = 0

    def classify_1s(self):
        data = board.get_current_board_data(FS)
        eeg_ch = BoardShim.get_eeg_channels(BOARD_ID)
        eeg = data[eeg_ch, :]

        feat = extract_features(eeg)
        pred = self.model.predict(feat)[0]
        return self.labels[pred]

# =======================
# CONNECT OPENBCI
# =======================
def connect_eeg():
    global board
    try:
        params = BrainFlowInputParams()
        params.serial_port = SERIAL_PORT
        params.timeout = 15

        board = BoardShim(BOARD_ID, params)
        board.prepare_session()
        board.start_stream()

        status_label.config(text="EEG Connected", fg="green")
        open_dashboard()

    except Exception as e:
        messagebox.showerror("Connection Error", str(e))

# =======================
# DASHBOARD UI
# =======================
def open_dashboard():
    connect_window.destroy()

    root = tk.Tk()
    root.title("EEG Power Detection")
    root.geometry("900x500")

    sidebar = tk.Frame(root, bg="#374151", width=220)
    sidebar.pack(side="left", fill="y")

    content = tk.Frame(root, bg="#f3f4f6")
    content.pack(side="left", fill="both", expand=True)

    title = tk.Label(content, text="", font=("Arial", 18, "bold"), bg="#f3f4f6")
    title.pack(pady=20)

    info = tk.Label(content, text="", font=("Arial", 14), bg="#f3f4f6")
    info.pack(pady=10)

    engine = {"obj": None}

    # =======================
    # THREAD RUNNER
    # =======================
    def run_detection(power_type):
        eng = engine["obj"]
        eng.running = True
        eng.hit = 0

        while eng.running:
            label = eng.classify_1s()
            info.config(text=f"Detected: {label}")

            if "non" not in label:
                eng.hit += 1

            if eng.hit >= 10:
                messagebox.showinfo("Info", f"{power_type} power sudah sesuai")
                eng.running = False

            time.sleep(1)

    def run_counter():
        eng = engine["obj"]
        eng.running = True
        eng.counter.clear()

        while eng.running:
            label = eng.classify_1s()
            eng.counter[label] += 1
            info.config(text=str(dict(eng.counter)))
            time.sleep(1)

    # =======================
    # MENU HANDLERS
    # =======================
    def cognitive_detection():
        title.config(text="Cognitive Power Detection")
        engine["obj"] = EEGEngine(cognitive_model, COG_LABELS)
        threading.Thread(target=run_detection, args=("Cognitive",), daemon=True).start()

    def creative_detection():
        title.config(text="Creative Power Detection")
        engine["obj"] = EEGEngine(creative_model, CREA_LABELS)
        threading.Thread(target=run_detection, args=("Creative",), daemon=True).start()

    def cognitive_counter():
        title.config(text="Cognitive Power Counter")
        engine["obj"] = EEGEngine(cognitive_model, COG_LABELS)
        start_stop_buttons(run_counter)

    def creative_counter():
        title.config(text="Creative Power Counter")
        engine["obj"] = EEGEngine(creative_model, CREA_LABELS)
        start_stop_buttons(run_counter)

    def start_stop_buttons(target_func):
        for w in content.pack_slaves():
            if isinstance(w, tk.Button):
                w.destroy()

        def start():
            threading.Thread(target=target_func, daemon=True).start()

        def stop():
            engine["obj"].running = False
            messagebox.showinfo("Result", str(dict(engine["obj"].counter)))

        tk.Button(content, text="START", command=start).pack(pady=5)
        tk.Button(content, text="STOP", command=stop).pack(pady=5)

    # =======================
    # SIDEBAR BUTTONS
    # =======================
    btn = lambda t, c: tk.Button(
        sidebar, text=t, command=c, bg="#4b5563",
        fg="white", relief="flat"
    ).pack(fill="x", padx=10, pady=5)

    btn("Cognitive Power Detection", cognitive_detection)
    btn("Creative Power Detection", creative_detection)
    btn("Cognitive Power Counter", cognitive_counter)
    btn("Creative Power Counter", creative_counter)

    root.mainloop()

# =======================
# CONNECT WINDOW
# =======================
connect_window = tk.Tk()
connect_window.title("Connect EEG")
connect_window.geometry("400x200")

tk.Label(connect_window, text="Connect OpenBCI EEG",
         font=("Arial", 14, "bold")).pack(pady=20)

status_label = tk.Label(connect_window, text="Not Connected", fg="red")
status_label.pack(pady=10)

tk.Button(connect_window, text="CONNECT", width=20,
          command=lambda: threading.Thread(target=connect_eeg).start()).pack()

connect_window.mainloop()
