import tkinter as tk
from tkinter import messagebox
import threading
import time
import numpy as np

from brainflow.board_shim import (
    BoardShim,
    BrainFlowInputParams,
    BoardIds
)

# =========================
# KONFIGURASI OPENBCI
# =========================
BOARD_ID = BoardIds.CYTON_BOARD.value   # Cyton
SERIAL_PORT = "COM5"  # GANTI sesuai port kamu

BoardShim.enable_dev_board_logger()

board = None
connected = False
signal_counter = 0


# =========================
# EEG CONNECTION LOGIC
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
        connected = False


# =========================
# EEG DATA READER (THREAD)
# =========================
def eeg_data_loop():
    global signal_counter

    while connected:
        try:
            data = board.get_current_board_data(250)
            eeg_channels = BoardShim.get_eeg_channels(BOARD_ID)

            if len(data) > 0:
                eeg_data = data[eeg_channels, :]
                avg_signal = np.mean(np.abs(eeg_data))

                if avg_signal > 20:  # threshold sederhana
                    signal_counter += 1
                    counter_label.config(text=f"Signal Count: {signal_counter}")

        except:
            pass

        time.sleep(0.5)


# =========================
# DASHBOARD UI
# =========================
def open_dashboard():
    connect_window.destroy()

    dashboard = tk.Tk()
    dashboard.title("OpenBCI Dashboard")
    dashboard.geometry("900x500")

    # Navbar
    navbar = tk.Frame(dashboard, bg="#1f2933", height=50)
    navbar.pack(side="top", fill="x")

    tk.Label(
        navbar,
        text="OpenBCI Power Test",
        fg="white",
        bg="#1f2933",
        font=("Arial", 14, "bold")
    ).pack(side="left", padx=20)

    # Main container
    main = tk.Frame(dashboard)
    main.pack(fill="both", expand=True)

    # Sidebar
    sidebar = tk.Frame(main, bg="#374151", width=220)
    sidebar.pack(side="left", fill="y")

    # Content
    content = tk.Frame(main, bg="#f3f4f6")
    content.pack(side="left", fill="both", expand=True)

    content_title = tk.Label(
        content,
        text="Power Test Cognitive",
        font=("Arial", 18, "bold"),
        bg="#f3f4f6"
    )
    content_title.pack(pady=20)

    global counter_label
    counter_label = tk.Label(
        content,
        text="Signal Count: 0",
        font=("Arial", 14),
        bg="#f3f4f6"
    )
    counter_label.pack(pady=10)

    # Sidebar buttons
    def set_content(title):
        content_title.config(text=title)

    btn_style = {
        "font": ("Arial", 11),
        "bg": "#4b5563",
        "fg": "white",
        "relief": "flat"
    }

    tk.Button(sidebar, text="Power Test Cognitive",
              command=lambda: set_content("Power Test Cognitive"),
              **btn_style).pack(fill="x", padx=10, pady=5)

    tk.Button(sidebar, text="Power Test Creative",
              command=lambda: set_content("Power Test Creative"),
              **btn_style).pack(fill="x", padx=10, pady=5)

    tk.Button(sidebar, text="Cognitive Signal Counter",
              command=lambda: set_content("Cognitive Signal Counter"),
              **btn_style).pack(fill="x", padx=10, pady=5)

    tk.Button(sidebar, text="Creative Signal Counter",
              command=lambda: set_content("Creative Signal Counter"),
              **btn_style).pack(fill="x", padx=10, pady=5)

    # Start EEG Thread
    threading.Thread(target=eeg_data_loop, daemon=True).start()

    dashboard.mainloop()


# =========================
# CONNECT WINDOW
# =========================
connect_window = tk.Tk()
connect_window.title("Connect OpenBCI")
connect_window.geometry("400x250")

tk.Label(
    connect_window,
    text="Sambungkan EEG OpenBCI",
    font=("Arial", 14, "bold")
).pack(pady=20)

status_label = tk.Label(
    connect_window,
    text="EEG belum terhubung",
    font=("Arial", 12),
    fg="red"
)
status_label.pack(pady=10)

tk.Button(
    connect_window,
    text="Connect EEG",
    width=20,
    command=lambda: threading.Thread(target=connect_eeg).start()
).pack(pady=10)

btn_enter = tk.Button(
    connect_window,
    text="Masuk Aplikasi",
    width=20,
    state="disabled",
    command=open_dashboard
)
btn_enter.pack(pady=10)

connect_window.mainloop()
