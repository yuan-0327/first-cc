"""
🍅 番茄钟 - Pomodoro Timer Desktop App
A beautiful, functional Pomodoro timer built with Python tkinter.
"""

import tkinter as tk
from tkinter import ttk
import math
import time
import threading
import json
import os
from datetime import datetime

# ─── Configuration ───────────────────────────────────────────────────────────

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
SOUND_ENABLED = True

DEFAULT_CONFIG = {
    "work_duration": 25 * 60,
    "short_break": 5 * 60,
    "long_break": 15 * 60,
    "long_break_interval": 4,
    "auto_start_break": False,
    "auto_start_pomodoro": False,
    "sound_enabled": True,
    "always_on_top": False,
}

COLORS = {
    "bg": "#1a1a2e",
    "fg": "#e0e0e0",
    "accent": "#e74c3c",
    "accent_hover": "#c0392b",
    "break": "#2ecc71",
    "break_hover": "#27ae60",
    "pause": "#f39c12",
    "pause_hover": "#e67e22",
    "card": "#16213e",
    "card_border": "#0f3460",
    "success": "#2ecc71",
    "text_muted": "#7f8c8d",
    "dark_overlay": "#0f0f23",
    "progress_bg": "#0f3460",
    "progress_fg": "#e74c3c",
    "progress_break": "#2ecc71",
}

FONTS = {
    "timer": ("Helvetica", 72, "bold"),
    "title": ("Helvetica", 20, "bold"),
    "subtitle": ("Helvetica", 14),
    "button": ("Helvetica", 13, "bold"),
    "label": ("Helvetica", 11),
    "small": ("Helvetica", 9),
    "counter": ("Helvetica", 48, "bold"),
}


# ─── Pomodoro Timer Core Logic ───────────────────────────────────────────────

class PomodoroTimer:
    """Core timer logic, independent of UI."""

    def __init__(self, config=None):
        self.config = {**DEFAULT_CONFIG, **(config or {})}
        self.state = "idle"  # idle, running, paused
        self.mode = "work"   # work, short_break, long_break
        self.time_left = self.config["work_duration"]
        self.total_time = self.config["work_duration"]
        self.pomodoro_count = 0
        self.completed_today = 0
        self.session_history = []
        self.callbacks = []
        self.work_sessions_in_cycle = 0
        self.start_time = None
        self.elapsed_before_pause = 0
        self._load_stats()

    def add_callback(self, callback):
        self.callbacks.append(callback)

    def _notify(self):
        for cb in self.callbacks:
            cb()

    def get_mode_duration(self):
        if self.mode == "work":
            return self.config["work_duration"]
        elif self.mode == "short_break":
            return self.config["short_break"]
        else:
            return self.config["long_break"]

    def start(self):
        if self.state == "idle":
            self._prepare_mode()
        self.state = "running"
        self.start_time = time.time()
        self._notify()

    def _prepare_mode(self):
        self.total_time = self.get_mode_duration()
        self.time_left = self.total_time

    def pause(self):
        if self.state == "running":
            self.state = "paused"
            if self.start_time:
                self.elapsed_before_pause += time.time() - self.start_time
                self.start_time = None
            self._notify()

    def resume(self):
        if self.state == "paused":
            self.state = "running"
            self.start_time = time.time()
            self._notify()

    def reset(self):
        self.state = "idle"
        self.time_left = self.get_mode_duration()
        self.total_time = self.get_mode_duration()
        self.start_time = None
        self.elapsed_before_pause = 0
        self._notify()

    def tick(self):
        """Called every second. Returns True if timer is active."""
        if self.state != "running":
            return False

        if self.start_time is None:
            return False

        elapsed = self.elapsed_before_pause + (time.time() - self.start_time)
        self.time_left = max(0, self.total_time - elapsed)

        if self.time_left <= 0:
            self.time_left = 0
            self._on_complete()
            return False

        self._notify()
        return True

    def _on_complete(self):
        """Called when the timer reaches zero."""
        self.state = "idle"
        self.start_time = None
        self.elapsed_before_pause = 0

        if self.mode == "work":
            self.pomodoro_count += 1
            self.completed_today += 1
            self.work_sessions_in_cycle += 1
            self._save_session("work")

            # Decide next mode
            if self.work_sessions_in_cycle >= self.config["long_break_interval"]:
                self.mode = "long_break"
                self.work_sessions_in_cycle = 0
            else:
                self.mode = "short_break"

            if self.config["auto_start_break"]:
                self.start()
        else:
            # Break is over, back to work
            self.mode = "work"
            if self.config["auto_start_pomodoro"]:
                self.start()

        self.time_left = self.get_mode_duration()
        self.total_time = self.get_mode_duration()
        self._save_stats()
        self._notify()

        # Fire notification in background
        threading.Thread(target=self._notify_user, daemon=True).start()

    def _notify_user(self):
        """Show system notification and play sound."""
        if self.mode == "work":
            title = "🍅 工作时间到！"
            msg = f"已完成 {self.pomodoro_count} 个番茄钟"
        elif self.mode == "short_break":
            title = "☕ 休息时间"
            msg = f"休息 {self.config['short_break'] // 60} 分钟"
        else:
            title = "🎉 长休息时间"
            msg = f"休息 {self.config['long_break'] // 60} 分钟"

        # Try notification
        self._show_notification(title, msg)

        # Play sound
        if self.config.get("sound_enabled", True):
            self._play_sound()

    def _show_notification(self, title, message):
        """Cross-platform notification."""
        try:
            from plyer import notification
            notification.notify(title=title, message=message, app_name="番茄钟", timeout=5)
        except ImportError:
            try:
                # Windows fallback
                import win32api
                win32api.MessageBox(0, message, title, 0x00000040 | 0x00001000)
            except ImportError:
                pass  # Silently skip if no notification library available

    def _play_sound(self):
        """Play notification sound."""
        try:
            import winsound
            frequency = 880
            duration = 300
            winsound.Beep(frequency, duration)
            time.sleep(0.1)
            winsound.Beep(frequency, duration)
        except Exception:
            pass

    def switch_mode(self, mode):
        """Manually switch timer mode."""
        if self.state != "idle":
            return
        self.mode = mode
        self.work_sessions_in_cycle = 0
        self.reset()

    def set_duration(self, mode, minutes):
        """Update duration for a mode."""
        key = f"{mode}_duration"
        if key in self.config:
            self.config[key] = minutes * 60
            if self.mode == mode and self.state == "idle":
                self.reset()
            self._save_config()

    def _save_config(self):
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _save_session(self, mode):
        today = datetime.now().strftime("%Y-%m-%d")
        now = datetime.now().strftime("%H:%M")
        self.session_history.append({
            "date": today,
            "time": now,
            "type": mode,
            "duration": self.config["work_duration"] // 60,
        })
        # Keep last 100 sessions
        if len(self.session_history) > 100:
            self.session_history = self.session_history[-100:]

    def _save_stats(self):
        stats_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stats.json")
        data = {
            "total_pomodoros": self.pomodoro_count,
            "completed_today": self.completed_today,
            "last_date": datetime.now().strftime("%Y-%m-%d"),
            "history": self.session_history[-50:],
        }
        try:
            with open(stats_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _load_stats(self):
        stats_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stats.json")
        try:
            with open(stats_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                self.pomodoro_count = data.get("total_pomodoros", 0)
                self.completed_today = data.get("completed_today", 0)
                self.session_history = data.get("history", [])
                # Reset daily count if last recorded date is not today
                if data.get("last_date") != datetime.now().strftime("%Y-%m-%d"):
                    self.completed_today = 0
        except Exception:
            pass


# ─── UI ──────────────────────────────────────────────────────────────────────

class PomodoroApp:
    """Main application window."""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("🍅 番茄钟")
        self.root.configure(bg=COLORS["bg"])

        # Window size and centering
        win_w, win_h = 420, 620
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = (screen_w - win_w) // 2
        y = (screen_h - win_h) // 2
        self.root.geometry(f"{win_w}x{win_h}+{x}+{y}")
        self.root.resizable(False, False)
        self.root.attributes("-alpha", 0.0)  # Start invisible, fade in

        # Focus handling
        self.root.bind("<FocusIn>", lambda e: self._on_focus())

        # Load config
        self._load_config()

        # Init core timer
        self.timer = PomodoroTimer(self.config)
        self.timer.add_callback(self._update_ui)

        # Build UI
        self._build_ui()
        self._update_ui()

        # Setup keybindings
        self.root.bind("<space>", lambda e: self._toggle_start())
        self.root.bind("<Escape>", lambda e: self._reset())
        self.root.bind("<Control-s>", lambda e: self._open_settings())

        # Fade in
        self._fade_in()

        # Start tick loop
        self._tick_loop()

    def _load_config(self):
        self.config = dict(DEFAULT_CONFIG)
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    self.config.update(loaded)
        except Exception:
            pass

    def _fade_in(self):
        """Smooth fade-in animation."""
        def _fade(step=0):
            if step <= 10:
                self.root.attributes("-alpha", step / 10)
                self.root.after(20, lambda: _fade(step + 1))
        _fade()

    def _build_ui(self):
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(0, weight=1)

        # ── Main container ──
        main = tk.Frame(self.root, bg=COLORS["bg"])
        main.pack(fill="both", expand=True, padx=24, pady=20)

        # ── Header ──
        header = tk.Frame(main, bg=COLORS["bg"])
        header.pack(fill="x", pady=(0, 10))

        tk.Label(
            header, text="🍅 番茄钟", font=FONTS["title"],
            fg=COLORS["fg"], bg=COLORS["bg"]
        ).pack(side="left")

        # Always on top toggle
        self.pin_btn = tk.Label(
            header, text="📌", font=("Segoe UI", 16),
            fg=COLORS["text_muted"], bg=COLORS["bg"], cursor="hand2"
        )
        self.pin_btn.pack(side="right")
        self.pin_btn.bind("<Button-1>", lambda e: self._toggle_pin())

        # Settings button
        settings_btn = tk.Label(
            header, text="⚙️", font=("Segoe UI", 16),
            fg=COLORS["text_muted"], bg=COLORS["bg"], cursor="hand2"
        )
        settings_btn.pack(side="right", padx=(0, 8))
        settings_btn.bind("<Button-1>", lambda e: self._open_settings())

        # ── Mode tabs ──
        self.mode_tabs = tk.Frame(main, bg=COLORS["bg"])
        self.mode_tabs.pack(fill="x", pady=(0, 16))

        self.tab_work = self._make_tab("🍅 工作", "work")
        self.tab_work.pack(side="left", fill="x", expand=True, padx=(0, 3))

        self.tab_short = self._make_tab("☕ 短休", "short_break")
        self.tab_short.pack(side="left", fill="x", expand=True, padx=(1.5, 1.5))

        self.tab_long = self._make_tab("🎉 长休", "long_break")
        self.tab_long.pack(side="left", fill="x", expand=True, padx=(3, 0))

        # ── Timer display (circular canvas) ──
        self.canvas_size = 260
        self.canvas = tk.Canvas(
            main, width=self.canvas_size, height=self.canvas_size,
            bg=COLORS["bg"], highlightthickness=0
        )
        self.canvas.pack(pady=(0, 8))

        # Draw circular progress background
        cx = cy = self.canvas_size // 2
        r = 110
        self.canvas.create_oval(
            cx - r, cy - r, cx + r, cy + r,
            outline=COLORS["progress_bg"], width=8, tags="bg_ring"
        )
        # Arc (will be updated)
        self.progress_arc = self.canvas.create_arc(
            cx - r, cy - r, cx + r, cy + r,
            start=90, extent=0,
            outline=COLORS["progress_fg"], width=8,
            style="arc", tags="progress_arc"
        )

        # Timer label
        self.timer_label = tk.Label(
            main, text="25:00", font=FONTS["timer"],
            fg=COLORS["fg"], bg=COLORS["bg"]
        )
        self.timer_label.pack()

        # Mode label
        self.mode_label = tk.Label(
            main, text="准备开始", font=FONTS["subtitle"],
            fg=COLORS["text_muted"], bg=COLORS["bg"]
        )
        self.mode_label.pack(pady=(4, 12))

        # ── Control buttons ──
        controls = tk.Frame(main, bg=COLORS["bg"])
        controls.pack(pady=(4, 12))

        self.start_btn = self._make_button(
            controls, "▶  开始", COLORS["accent"], COLORS["accent_hover"],
            self._toggle_start, width=180
        )
        self.start_btn.pack(side="left", padx=(0, 8))

        self.reset_btn = self._make_button(
            controls, "↺  重置", COLORS["card"], COLORS["dark_overlay"],
            self._reset, width=100, fg_color=COLORS["fg"]
        )
        self.reset_btn.pack(side="left")

        # ── Stats row ──
        stats_frame = tk.Frame(main, bg=COLORS["bg"])
        stats_frame.pack(fill="x", pady=(8, 0))

        # Pomodoro counter
        self.pomo_label = tk.Label(
            stats_frame, text="🍅 × 0", font=FONTS["label"],
            fg=COLORS["text_muted"], bg=COLORS["bg"]
        )
        self.pomo_label.pack(side="left")

        # Today's count
        self.today_label = tk.Label(
            stats_frame, text="今日: 0", font=FONTS["label"],
            fg=COLORS["text_muted"], bg=COLORS["bg"]
        )
        self.today_label.pack(side="right")

        # ── Progress dots ──
        self.dots_frame = tk.Frame(main, bg=COLORS["bg"])
        self.dots_frame.pack(pady=(8, 0))

        # ── Keyboard hints ──
        hints = tk.Label(
            main,
            text="Space: 开始/暂停  │  Esc: 重置  │  Ctrl+S: 设置",
            font=FONTS["small"], fg=COLORS["text_muted"], bg=COLORS["bg"]
        )
        hints.pack(side="bottom", pady=(0, 4))

    def _make_tab(self, text, mode):
        """Create a mode selection tab."""
        frame = tk.Frame(
            self.root, bg=COLORS["card"], cursor="hand2", height=36
        )
        frame.propagate(False)

        label = tk.Label(
            frame, text=text, font=FONTS["label"],
            fg=COLORS["text_muted"], bg=COLORS["card"], cursor="hand2"
        )
        label.pack(expand=True)

        def on_click(e):
            self.timer.switch_mode(mode)
            self._update_ui()
            self._update_tabs()

        frame.bind("<Button-1>", on_click)
        label.bind("<Button-1>", on_click)
        return frame

    def _update_tabs(self):
        """Highlight the active tab."""
        tab_map = {
            "work": self.tab_work,
            "short_break": self.tab_short,
            "long_break": self.tab_long,
        }
        for mode, tab in tab_map.items():
            is_active = self.timer.mode == mode
            tab.configure(bg=COLORS["accent"] if (is_active and mode == "work")
                          else (COLORS["break"] if (is_active and "break" in mode)
                                else COLORS["card"]))
            for child in tab.winfo_children():
                child.configure(
                    fg=COLORS["fg"] if is_active else COLORS["text_muted"],
                    bg=COLORS["accent"] if (is_active and mode == "work")
                    else (COLORS["break"] if (is_active and "break" in mode)
                          else COLORS["card"])
                )

    def _make_button(self, parent, text, bg, hover_bg, command,
                     width=140, fg_color=None):
        """Create a styled button."""
        btn = tk.Frame(
            parent, bg=bg, cursor="hand2", width=width, height=44
        )
        btn.propagate(False)

        label = tk.Label(
            btn, text=text, font=FONTS["button"],
            fg=fg_color or COLORS["fg"], bg=bg, cursor="hand2"
        )
        label.pack(expand=True)

        def on_enter(e):
            btn.configure(bg=hover_bg)
            label.configure(bg=hover_bg)

        def on_leave(e):
            btn.configure(bg=bg)
            label.configure(bg=bg)

        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", on_leave)
        btn.bind("<Button-1>", lambda e: command())
        label.bind("<Button-1>", lambda e: command())

        return btn

    def _toggle_start(self):
        if self.timer.state == "idle" or self.timer.state == "paused":
            if self.timer.state == "idle":
                self.timer.start()
            else:
                self.timer.resume()
            self._update_button_state()
        elif self.timer.state == "running":
            self.timer.pause()
            self._update_button_state()

    def _reset(self):
        self.timer.reset()
        self._update_button_state()

    def _update_button_state(self):
        if self.timer.state == "running":
            self.start_btn.configure(bg=COLORS["pause"])
            for c in self.start_btn.winfo_children():
                c.configure(text="⏸  暂停", bg=COLORS["pause"])
        elif self.timer.state == "paused":
            self.start_btn.configure(bg=COLORS["accent"])
            for c in self.start_btn.winfo_children():
                c.configure(text="▶  继续", bg=COLORS["accent"])
        else:
            self.start_btn.configure(bg=COLORS["accent"])
            for c in self.start_btn.winfo_children():
                c.configure(text="▶  开始", bg=COLORS["accent"])

    def _format_time(self, seconds):
        m = int(seconds // 60)
        s = int(seconds % 60)
        return f"{m:02d}:{s:02d}"

    def _update_ui(self):
        """Update all UI elements."""
        # Timer label
        self.timer_label.configure(text=self._format_time(self.timer.time_left))

        # Mode label
        mode_names = {
            "work": "🍅 专注时间",
            "short_break": "☕ 短休息",
            "long_break": "🎉 长休息",
        }
        status = {
            "idle": "准备开始",
            "running": "进行中",
            "paused": "已暂停",
        }
        self.mode_label.configure(
            text=f"{mode_names.get(self.timer.mode, '')} · {status.get(self.timer.state, '')}"
        )

        # Progress arc
        if self.timer.total_time > 0:
            progress = self.timer.time_left / self.timer.total_time
            extent = -progress * 360
            color = COLORS["progress_break"] if "break" in self.timer.mode else COLORS["progress_fg"]
            self.canvas.itemconfig("progress_arc", extent=extent, outline=color)

        # Timer color
        timer_color = COLORS["fg"]
        if self.timer.state == "running":
            if self.timer.time_left <= 60:
                timer_color = "#e74c3c"  # Red when last minute
            elif self.timer.time_left <= 300:
                timer_color = "#f39c12"  # Yellow when last 5 minutes
        elif self.timer.state == "paused":
            timer_color = COLORS["pause"]
        self.timer_label.configure(fg=timer_color)

        if "break" in self.timer.mode:
            timer_color = COLORS["break"]

        # Stats
        self.pomo_label.configure(text=f"🍅 × {self.timer.pomodoro_count}")
        self.today_label.configure(text=f"今日: {self.timer.completed_today}")

        # Progress dots
        self._update_dots()

        # Tabs
        self._update_tabs()

    def _update_dots(self):
        """Show progress dots for completed sessions in current cycle."""
        for w in self.dots_frame.winfo_children():
            w.destroy()

        interval = self.timer.config["long_break_interval"]
        for i in range(interval):
            completed = i < self.timer.work_sessions_in_cycle
            dot_color = COLORS["success"] if completed else COLORS["card_border"]
            dot = tk.Canvas(
                self.dots_frame, width=10, height=10,
                bg=COLORS["bg"], highlightthickness=0
            )
            dot.create_oval(1, 1, 9, 9, fill=dot_color, outline="")
            dot.pack(side="left", padx=3)

    def _toggle_pin(self):
        """Toggle always-on-top."""
        current = self.root.attributes("-topmost")
        self.root.attributes("-topmost", not current)
        self.pin_btn.configure(
            fg=COLORS["accent"] if not current else COLORS["text_muted"]
        )
        # Update config
        self.timer.config["always_on_top"] = not current
        self.timer._save_config()

    def _open_settings(self):
        """Open settings dialog."""
        SettingsDialog(self.root, self.timer, self)

    def _on_focus(self):
        """Refresh UI when window gets focus."""
        self._update_ui()

    def _tick_loop(self):
        """Main timer loop - runs every second."""
        self.timer.tick()
        self.root.after(1000, self._tick_loop)

    def run(self):
        self.root.mainloop()


# ─── Settings Dialog ─────────────────────────────────────────────────────────

class SettingsDialog:
    """Settings dialog window."""

    def __init__(self, parent, timer, app):
        self.timer = timer
        self.app = app
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("⚙️ 设置")
        self.dialog.configure(bg=COLORS["bg"])
        self.dialog.resizable(False, False)
        self.dialog.transient(parent)
        self.dialog.grab_set()

        # Center on parent
        pw, ph = parent.winfo_width(), parent.winfo_height()
        px, py = parent.winfo_x(), parent.winfo_y()
        dw, dh = 340, 360
        self.dialog.geometry(
            f"{dw}x{dh}+{px + (pw - dw) // 2}+{py + (ph - dh) // 2}"
        )

        self._build_ui()

    def _build_ui(self):
        main = tk.Frame(self.dialog, bg=COLORS["bg"], padx=24, pady=20)
        main.pack(fill="both", expand=True)

        tk.Label(
            main, text="⚙️ 设置", font=FONTS["title"],
            fg=COLORS["fg"], bg=COLORS["bg"]
        ).pack(anchor="w", pady=(0, 16))

        # Duration settings
        fields = [
            ("🍅 工作时长 (分钟)", "work_duration", 1, 120),
            ("☕ 短休息时长 (分钟)", "short_break", 1, 60),
            ("🎉 长休息时长 (分钟)", "long_break", 1, 120),
            ("🔄 长休息间隔 (番茄数)", "long_break_interval", 1, 10),
        ]

        self.entries = {}
        for label_text, key, min_val, max_val in fields:
            row = tk.Frame(main, bg=COLORS["bg"])
            row.pack(fill="x", pady=4)

            tk.Label(
                row, text=label_text, font=FONTS["label"],
                fg=COLORS["fg"], bg=COLORS["bg"]
            ).pack(side="left")

            def make_validator(k, mn, mx):
                def validate(value):
                    return self._validate(value, mn, mx)
                return validate

            # Get current value
            if key == "long_break_interval":
                current = self.timer.config[key]
            else:
                current = self.timer.config[key] // 60

            entry = tk.Entry(
                row, font=FONTS["label"], width=6, justify="center",
                bg=COLORS["card"], fg=COLORS["fg"],
                relief="flat", bd=4
            )
            entry.insert(0, str(current))
            entry.pack(side="right")
            self.entries[key] = (entry, min_val, max_val)

        # Checkboxes
        cb_frame = tk.Frame(main, bg=COLORS["bg"])
        cb_frame.pack(fill="x", pady=(12, 0))

        # Custom checkbox style
        self.auto_start_break_var = tk.BooleanVar(
            value=self.timer.config.get("auto_start_break", False)
        )
        self.auto_start_pomo_var = tk.BooleanVar(
            value=self.timer.config.get("auto_start_pomodoro", False)
        )
        self.sound_var = tk.BooleanVar(
            value=self.timer.config.get("sound_enabled", True)
        )

        cb1 = ttk.Checkbutton(
            cb_frame, text="自动开始休息",
            variable=self.auto_start_break_var,
        )
        cb1.pack(anchor="w")

        cb2 = ttk.Checkbutton(
            cb_frame, text="自动开始下一个番茄",
            variable=self.auto_start_pomo_var,
        )
        cb2.pack(anchor="w")

        cb3 = ttk.Checkbutton(
            cb_frame, text="启用提示音",
            variable=self.sound_var,
        )
        cb3.pack(anchor="w")

        # Buttons
        btn_frame = tk.Frame(main, bg=COLORS["bg"])
        btn_frame.pack(fill="x", pady=(16, 0))

        # Save button
        save_btn = tk.Frame(
            btn_frame, bg=COLORS["accent"], cursor="hand2", height=40
        )
        save_btn.propagate(False)
        save_btn.pack(side="left", fill="x", expand=True, padx=(0, 6))

        save_label = tk.Label(
            save_btn, text="✓ 保存", font=FONTS["button"],
            fg=COLORS["fg"], bg=COLORS["accent"], cursor="hand2"
        )
        save_label.pack(expand=True)

        # Cancel button
        cancel_btn = tk.Frame(
            btn_frame, bg=COLORS["card"], cursor="hand2", height=40
        )
        cancel_btn.propagate(False)
        cancel_btn.pack(side="left", fill="x", expand=True, padx=(6, 0))

        cancel_label = tk.Label(
            cancel_btn, text="✕ 取消", font=FONTS["button"],
            fg=COLORS["fg"], bg=COLORS["card"], cursor="hand2"
        )
        cancel_label.pack(expand=True)

        def on_save(e):
            self._save()
            self.dialog.destroy()

        def on_cancel(e):
            self.dialog.destroy()

        save_btn.bind("<Button-1>", on_save)
        save_label.bind("<Button-1>", on_save)
        cancel_btn.bind("<Button-1>", on_cancel)
        cancel_label.bind("<Button-1>", on_cancel)

        # Bind Enter to save
        self.dialog.bind("<Return>", lambda e: on_save(None))
        self.dialog.bind("<Escape>", lambda e: on_cancel(None))

    def _validate(self, value, min_val, max_val):
        try:
            v = int(value)
            return min_val <= v <= max_val
        except ValueError:
            return False

    def _save(self):
        for key, (entry, mn, mx) in self.entries.items():
            try:
                value = int(entry.get())
                value = max(mn, min(mx, value))
                if key == "long_break_interval":
                    self.timer.config[key] = value
                else:
                    self.timer.config[key] = value * 60
            except ValueError:
                pass

        self.timer.config["auto_start_break"] = self.auto_start_break_var.get()
        self.timer.config["auto_start_pomodoro"] = self.auto_start_pomo_var.get()
        self.timer.config["sound_enabled"] = self.sound_var.get()

        self.timer._save_config()
        if self.timer.state == "idle":
            self.timer.reset()
        self.app._update_ui()


# ─── Entry Point ─────────────────────────────────────────────────────────────

def main():
    # Set DPI awareness for Windows
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    app = PomodoroApp()
    app.run()


if __name__ == "__main__":
    main()
