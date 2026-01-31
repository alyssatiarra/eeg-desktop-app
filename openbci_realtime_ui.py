# =========================
# IMPORT
# =========================
import threading
import time
import pickle
import numpy as np
from scipy.signal import welch
import tkinter as tk
from tkinter import messagebox

from brainflow.board_shim import BoardShim, BrainFlowInputParams, BoardIds

import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


# =========================
# OPENBCI CONFIG
# =========================
BOARD_ID = BoardIds.CYTON_BOARD.value
SERIAL_PORT = "COM5"
FS = 250

BoardShim.enable_dev_board_logger()

board = None
connected = False
lock = threading.Lock()
eeg_buffer = np.zeros(FS)

current_mode = None  # creative / cognitive / test_creative / test_cognitive


# =========================
# LOAD MODEL
# =========================
with open("model_creative.pkl", "rb") as f:
    creative_model = pickle.load(f)

with open("model_cognitive.pkl", "rb") as f:
    cognitive_model = pickle.load(f)


# =========================
# COUNTER
# =========================
creative_counter = [0, 0, 0, 0]
cognitive_counter = [0, 0, 0, 0]

creative_test_count = 0
cognitive_test_count = 0


# =========================
# SIGNAL PROCESSING
# =========================
def preprocess_eeg(signal):
    return signal - np.mean(signal)


def extract_frequency_features(signal):
    freqs, psd = welch(signal, fs=FS, nperseg=FS)

    def bandpower(fmin, fmax):
        idx = np.logical_and(freqs >= fmin, freqs <= fmax)
        return np.mean(psd[idx])

    return np.array([
        bandpower(1, 4),
        bandpower(4, 8),
        bandpower(8, 13),
        bandpower(13, 30),
        bandpower(30, 45)
    ]).reshape(1, -1)


# =========================
# EEG STREAM
# =========================
def eeg_stream_loop():
    global eeg_buffer
    eeg_channels = BoardShim.get_eeg_channels(BOARD_ID)

    while connected:
        data = board.get_current_board_data(50)
        if data.shape[1] > 0:
            ch = data[eeg_channels[0], :]
            with lock:
                eeg_buffer = np.roll(eeg_buffer, -len(ch))
                eeg_buffer[-len(ch):] = ch
        time.sleep(0.02)


# =========================
# CONNECT EEG
# =========================
def connect_eeg():
    global board, connected

    try:
        params = BrainFlowInputParams()
        params.serial_port = SERIAL_PORT

        board = BoardShim(BOARD_ID, params)
        board.prepare_session()
        board.start_stream()

        connected = True
        status_label.config(text="EEG Terhubung ✅", fg="green")
        btn_enter.config(state="normal")

    except Exception as e:
        messagebox.showerror("Error", str(e))


# =========================
# DASHBOARD
# =========================
def open_dashboard():
    global current_mode
    global creative_test_count, cognitive_test_count

    connect_window.destroy()

    dashboard = tk.Tk()
    dashboard.title("EEG Cognitive & Creative System")
    dashboard.geometry("1100x650")

    sidebar = tk.Frame(dashboard, bg="#374151", width=240)
    sidebar.pack(side="left", fill="y")

    content = tk.Frame(dashboard, bg="#f3f4f6")
    content.pack(side="left", fill="both", expand=True)

    # =========================
    # PLOT
    # =========================
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.set_ylim(-200, 200)
    ax.set_xlim(0, FS)
    line, = ax.plot(np.zeros(FS))

    canvas = FigureCanvasTkAgg(fig, master=content)
    canvas.get_tk_widget().pack(fill="both", expand=True)

    def update_plot():
        with lock:
            line.set_ydata(eeg_buffer)
        canvas.draw()
        dashboard.after(50, update_plot)

    update_plot()

    # =========================
    # STATUS LABEL
    # =========================
    status_text = tk.StringVar()
    status_text.set("Mode: -")

    tk.Label(
        content,
        textvariable=status_text,
        font=("Arial", 12, "bold"),
        bg="#f3f4f6"
    ).pack(pady=10)

    # =========================
    # COUNTER DISPLAY
    # =========================
    counter_frame = tk.Frame(content, bg="#f3f4f6")
    counter_frame.pack(pady=10)

    tk.Label(
        counter_frame,
        text="Counters:",
        font=("Arial", 11, "bold"),
        bg="#f3f4f6"
    ).grid(row=0, column=0, columnspan=4, pady=5)

    counter_labels = []
    labels_text = ["A", "B", "C", "Others"]
    
    for i, label_name in enumerate(labels_text):
        # Label name
        tk.Label(
            counter_frame,
            text=f"{label_name}:",
            font=("Arial", 10),
            bg="#f3f4f6"
        ).grid(row=1, column=i, padx=15)
        
        # Counter value
        counter_var = tk.StringVar()
        counter_var.set("0")
        counter_labels.append(counter_var)
        
        tk.Label(
            counter_frame,
            textvariable=counter_var,
            font=("Arial", 14, "bold"),
            fg="#2563eb",
            bg="#f3f4f6"
        ).grid(row=2, column=i, padx=15)

    def update_counter_display():
        if current_mode in ["creative", "test_creative"]:
            for i in range(4):
                counter_labels[i].set(str(creative_counter[i]))
        elif current_mode in ["cognitive", "test_cognitive"]:
            for i in range(4):
                counter_labels[i].set(str(cognitive_counter[i]))
        else:
            for i in range(4):
                counter_labels[i].set("0")
        
        dashboard.after(100, update_counter_display)
    
    update_counter_display()

    # =========================
    # MODE SWITCH
    # =========================
    def set_mode(mode):
        nonlocal status_text
        global current_mode, creative_counter, cognitive_counter
        global creative_test_count, cognitive_test_count

        current_mode = mode

        # Reset counters when changing mode
        if mode == "creative":
            creative_counter = [0, 0, 0, 0]
        elif mode == "cognitive":
            cognitive_counter = [0, 0, 0, 0]
        elif mode == "test_creative":
            creative_counter = [0, 0, 0, 0]
            creative_test_count = 0
        elif mode == "test_cognitive":
            cognitive_counter = [0, 0, 0, 0]
            cognitive_test_count = 0

        status_text.set(f"Mode: {mode.replace('_', ' ').upper()}")

    # =========================
    # SIDEBAR BUTTON
    # =========================
    def sb(text, mode):
        tk.Button(
            sidebar, text=text,
            command=lambda: set_mode(mode),
            bg="#4b5563", fg="white",
            relief="flat"
        ).pack(fill="x", padx=10, pady=5)

    sb("Creative", "creative")
    sb("Cognitive", "cognitive")
    sb("Band Power Test Creative", "test_creative")
    sb("Band Power Test Cognitive", "test_cognitive")

    # =========================
    # CLASSIFICATION LOOP
    # =========================
    def classify_loop():
        global creative_test_count, cognitive_test_count

        with lock:
            window = eeg_buffer.copy()

        features = extract_frequency_features(preprocess_eeg(window))

        if current_mode in ["creative", "test_creative"]:
            pred = int(creative_model.predict(features)[0])
            creative_counter[pred] += 1

            if current_mode == "test_creative":
                creative_test_count += 1
                if creative_test_count >= 10:
                    messagebox.showinfo("SUCCESS", "Band Power Test Creative BERHASIL")
                    creative_test_count = 0

        if current_mode in ["cognitive", "test_cognitive"]:
            pred = int(cognitive_model.predict(features)[0])
            cognitive_counter[pred] += 1

            if current_mode == "test_cognitive":
                cognitive_test_count += 1
                if cognitive_test_count >= 10:
                    messagebox.showinfo("SUCCESS", "Band Power Test Cognitive BERHASIL")
                    cognitive_test_count = 0

        dashboard.after(1000, classify_loop)

    classify_loop()

    threading.Thread(target=eeg_stream_loop, daemon=True).start()
    dashboard.mainloop()


# =========================
# CONNECT WINDOW
# =========================
connect_window = tk.Tk()
connect_window.title("Connect OpenBCI")
connect_window.geometry("400x250")

tk.Label(
    connect_window,
    text="Sambungkan OpenBCI EEG",
    font=("Arial", 14, "bold")
).pack(pady=20)

status_label = tk.Label(
    connect_window,
    text="EEG belum terhubung",
    fg="red"
)
status_label.pack(pady=10)

tk.Button(
    connect_window,
    text="Connect EEG",
    command=lambda: threading.Thread(target=connect_eeg).start()
).pack(pady=10)

btn_enter = tk.Button(
    connect_window,
    text="Masuk Dashboard",
    state="disabled",
    command=open_dashboard
)
btn_enter.pack(pady=10)

connect_window.mainloop()