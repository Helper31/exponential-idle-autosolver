"""Графическое меню автосолвера Exponential Idle (Windows, Tkinter)."""

from __future__ import annotations

import ctypes
import math
import os
import queue
import sys
import threading
import time
import traceback
import tkinter as tk
from tkinter import messagebox, ttk

from android_connector import get_screenshot_cv, reset_connection
from device_diagnostics import (
    CheckResult,
    check_app_in_foreground,
    check_app_installed,
    check_screen_awake,
    diagnose_connection,
    launch_game,
)
from solver import farm_by_stars, format_eta, read_board

APP_NAME = "Exponential Idle — автосолвер векторной головоломки"
APP_VERSION = "1.0.0"
SUPPORTED_SIZE = (1080, 2408)

# Тёмная палитра
BG = "#111419"
PANEL = "#1c2029"
PANEL_2 = "#252b37"
BORDER = "#313949"
TEXT = "#eef1f7"
MUTED = "#99a4b6"
ACCENT = "#4c8dff"
GREEN = "#3fb950"
RED = "#f85149"
YELLOW = "#d4a72c"


class UserError(Exception):
    def __init__(self, title: str, message: str):
        super().__init__(message)
        self.title = title
        self.message = message


def _resource_path(relative: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative)


def friendly_error(exc: BaseException) -> tuple[str, str]:
    """Превращает техническую ошибку в понятное сообщение для пользователя."""
    if isinstance(exc, UserError):
        return exc.title, exc.message
    text = str(exc)
    low = text.lower()
    if "monkey" in low:
        return (
            "Не удалось запустить быстрый ввод",
            "Сервер ввода Monkey не запустился. Убедитесь, что телефон разблокирован, "
            "игра открыта, а USB-кабель надёжно подключён. Переподключите телефон и "
            "нажмите «Старт» ещё раз.\n\nТехнические детали: " + text,
        )
    if any(word in low for word in (
        "device", "closed", "connection", "broken pipe", "protocol fault", "timed out",
        "не найдено", "не найден", "offline", "unauthorized", "reset",
    )):
        return (
            "Связь с телефоном потеряна",
            "Проверьте USB-кабель, разблокируйте телефон и убедитесь, что отладка по USB "
            "включена. Затем нажмите «Проверить подключение» и снова «Старт».\n\n"
            "Технические детали: " + text,
        )
    return (
        "Неожиданная ошибка",
        f"{type(exc).__name__}: {text}\n\nПопробуйте переподключить телефон и запустить "
        "снова. Если ошибка повторяется — перезапустите программу.",
    )


def preflight(log) -> int:
    """Проверяет всё до старта. Бросает UserError с понятным текстом."""
    log("Проверяю ADB и телефон…")
    result = diagnose_connection()
    if not result.ok:
        raise UserError(result.title, result.message)
    serial = result.serial
    log(f"Телефон найден: {serial}. Проверяю экран и игру…")

    for check in (
        check_screen_awake(serial),
        check_app_installed(serial),
        check_app_in_foreground(serial),
    ):
        if not check.ok:
            raise UserError(check.title, check.message)

    log("Получаю скриншот с телефона…")
    reset_connection()
    try:
        image = get_screenshot_cv()
    except Exception as exc:
        raise UserError(
            "Не удалось получить скриншот",
            "Проверьте, что телефон разблокирован и USB-кабель не отключился. "
            "Затем нажмите «Проверить подключение».\n\nТехнические детали: " + str(exc),
        ) from exc

    height, width = image.shape[:2]
    if (width, height) != SUPPORTED_SIZE:
        raise UserError(
            "Неподдерживаемое разрешение экрана",
            f"Сейчас экран {width}×{height}. Эта версия настроена на 1080×2408.\n\n"
            "Измените разрешение экрана телефона на 1080×2408 (или используйте "
            "устройство с таким экраном) и попробуйте снова.",
        )

    board = read_board(image)
    if board is None:
        raise UserError(
            "Поле «Векторной головоломки» не найдено",
            "На телефоне откройте Exponential Idle → «Награды» (иконка подарка) → "
            "«Играть в векторную головоломку».\n\n"
            "Выберите сложность «Эксперт — 25 звёзд» или «Сложная — 14 звёзд» и не "
            "выключайте экран. После этого нажмите «Старт» ещё раз.",
        )

    mode, tiles = board
    if all(tile.color == 0 for tile in tiles):
        log("На экране уже решённое поле — скрипт сам получит награду и начнёт новое.")
    else:
        name = "Эксперт (25★)" if mode == 6 else "Сложная (14★)"
        log(f"Поле распознано: {name}. Всё готово к старту.")
    return mode


class SolverApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.running = False
        self.checking = False
        self.opening = False
        self._closing = False
        self._close_deadline = 0.0
        self.stop_event = threading.Event()
        self.events: queue.Queue = queue.Queue()

        self.target_var = tk.StringVar(value="500")
        self.mult_var = tk.StringVar(value="1.0")

        self.progress_var = tk.DoubleVar(value=0.0)
        self.farmed_var = tk.StringVar(value="0 / 500 ★")
        self.percent_var = tk.StringVar(value="0%")
        self.rounds_var = tk.StringVar(value="0")
        self.speed_var = tk.StringVar(value="—")
        self.eta_var = tk.StringVar(value="—")
        self.status_var = tk.StringVar(value="Проверяю подключение…")

        self._setup_window()
        self._build_menu()
        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.report_callback_exception = self._tk_exception
        self.root.after(80, self._poll_events)
        self.root.after(400, self.check_connection)

    # ------------------------------------------------------------------ window
    def _setup_window(self):
        self.root.title(APP_NAME)
        self.root.geometry("980x870")
        self.root.minsize(860, 780)
        self.root.configure(bg=BG)
        try:
            self.root.iconbitmap(default=_resource_path(os.path.join("assets", "icon.ico")))
        except Exception:
            pass
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Farm.Horizontal.TProgressbar",
            troughcolor=PANEL_2, background=ACCENT, darkcolor=ACCENT, lightcolor=ACCENT,
            bordercolor=PANEL_2, thickness=18,
        )
        self._center_window()

    def _center_window(self):
        self.root.update_idletasks()
        width, height = 980, 870
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2 - 15)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _build_menu(self):
        menubar = tk.Menu(self.root)
        program = tk.Menu(menubar, tearoff=0)
        program.add_command(label="Проверить подключение", command=self.check_connection)
        program.add_command(label="Открыть игру на телефоне", command=self.open_game)
        program.add_separator()
        program.add_command(label="Выход", command=self.on_close)
        menubar.add_cascade(label="Программа", menu=program)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="Как включить отладку по USB", command=self.show_adb_help)
        help_menu.add_command(label="О программе", command=self.show_about)
        menubar.add_cascade(label="Справка", menu=help_menu)
        self.root.configure(menu=menubar)

    def _button(self, parent, text, command, bg, active_bg, fg=TEXT, **kwargs):
        font = kwargs.pop("font", ("Segoe UI", 10, "bold"))
        return tk.Button(
            parent, text=text, command=command, bg=bg, activebackground=active_bg,
            fg=fg, activeforeground=fg, disabledforeground="#687181",
            relief=tk.FLAT, bd=0, highlightthickness=0, cursor="hand2",
            font=font, padx=14, pady=8, **kwargs
        )

    def _build_ui(self):
        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill=tk.BOTH, expand=True, padx=26, pady=(18, 14))

        # Заголовок
        head = tk.Frame(outer, bg=BG)
        head.pack(fill=tk.X)
        tk.Label(head, text="EXPONENTIAL IDLE", font=("Segoe UI", 20, "bold"),
                 bg=BG, fg=TEXT).pack(anchor="w")
        tk.Label(head, text="АВТОСОЛВЕР «ВЕКТОРНОЙ ГОЛОВОЛОМКИ»   •   Expert / Hard   •   v" + APP_VERSION,
                 font=("Segoe UI", 9, "bold"), bg=BG, fg=ACCENT).pack(anchor="w", pady=(1, 0))

        hint = tk.Label(
            outer,
            text="Перед стартом: Награды → Играть в векторную головоломку → Эксперт (25★) или Сложная (14★).",
            font=("Segoe UI", 9), bg=BG, fg=MUTED, anchor="w", justify="left",
        )
        hint.pack(fill=tk.X, pady=(8, 0))

        # --- Подключение ---
        card = tk.Frame(outer, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        card.pack(fill=tk.X, pady=(12, 0))
        inner = tk.Frame(card, bg=PANEL)
        inner.pack(fill=tk.X, padx=18, pady=12)
        row = tk.Frame(inner, bg=PANEL)
        row.pack(fill=tk.X)

        self.dot = tk.Label(row, text="●", font=("Segoe UI", 20), bg=PANEL, fg=YELLOW)
        self.dot.pack(side=tk.LEFT, padx=(0, 10))
        text_box = tk.Frame(row, bg=PANEL)
        text_box.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.conn_title = tk.Label(text_box, textvariable=self.status_var, font=("Segoe UI", 11, "bold"),
                                   bg=PANEL, fg=TEXT, anchor="w")
        self.conn_title.pack(fill=tk.X)
        self.conn_detail = tk.Label(
            text_box, text="Смотрю ADB, телефон, игру и поле головоломки…",
            font=("Segoe UI", 9), bg=PANEL, fg=MUTED, anchor="w", justify="left",
            wraplength=585,
        )
        self.conn_detail.pack(fill=tk.X, pady=(2, 0))

        button_box = tk.Frame(row, bg=PANEL)
        button_box.pack(side=tk.RIGHT, padx=(12, 0))
        self.check_btn = self._button(button_box, "Проверить", self.check_connection,
                                      PANEL_2, "#33405a", font=("Segoe UI", 9, "bold"))
        self.check_btn.configure(pady=6, padx=11)
        self.check_btn.pack(fill=tk.X, pady=(0, 5))
        self.open_btn = self._button(button_box, "Открыть игру", self.open_game,
                                     PANEL_2, "#33405a", font=("Segoe UI", 9, "bold"))
        self.open_btn.configure(pady=6, padx=11)
        self.open_btn.pack(fill=tk.X)

        # --- Параметры ---
        settings = tk.Frame(outer, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        settings.pack(fill=tk.X, pady=(10, 0))
        sin = tk.Frame(settings, bg=PANEL)
        sin.pack(fill=tk.X, padx=18, pady=12)

        left = tk.Frame(sin, bg=PANEL)
        left.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Label(left, text="Сколько звёзд нафармить", font=("Segoe UI", 9), bg=PANEL,
                 fg=MUTED).pack(anchor="w")
        self.target_entry = tk.Entry(
            left, textvariable=self.target_var, width=14, font=("Segoe UI", 13, "bold"),
            bg=PANEL_2, fg=TEXT, insertbackground=TEXT, relief=tk.FLAT,
            highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT,
            disabledbackground=PANEL_2, disabledforeground=MUTED,
        )
        self.target_entry.pack(anchor="w", pady=(4, 0), ipady=5)

        right = tk.Frame(sin, bg=PANEL)
        right.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Label(right, text="Множитель звёзд от dt", font=("Segoe UI", 9), bg=PANEL,
                 fg=MUTED).pack(anchor="w")
        self.mult_entry = tk.Entry(
            right, textvariable=self.mult_var, width=14, font=("Segoe UI", 13, "bold"),
            bg=PANEL_2, fg=TEXT, insertbackground=TEXT, relief=tk.FLAT,
            highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT,
            disabledbackground=PANEL_2, disabledforeground=MUTED,
        )
        self.mult_entry.pack(anchor="w", pady=(4, 0), ipady=5)
        tk.Label(right, text="1.0 — если дают ровно 25 ★ за Expert / 14 ★ за Hard",
                 font=("Segoe UI", 8), bg=PANEL, fg=MUTED).pack(anchor="w", pady=(4, 0))

        # --- Прогресс ---
        prog = tk.Frame(outer, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        prog.pack(fill=tk.X, pady=(10, 0))
        pin = tk.Frame(prog, bg=PANEL)
        pin.pack(fill=tk.X, padx=18, pady=12)

        prow = tk.Frame(pin, bg=PANEL)
        prow.pack(fill=tk.X)
        tk.Label(prow, textvariable=self.farmed_var, font=("Segoe UI", 14, "bold"),
                 bg=PANEL, fg=TEXT).pack(side=tk.LEFT)
        tk.Label(prow, textvariable=self.percent_var, font=("Segoe UI", 11, "bold"),
                 bg=PANEL, fg=ACCENT).pack(side=tk.RIGHT)
        self.progress = ttk.Progressbar(
            pin, style="Farm.Horizontal.TProgressbar", variable=self.progress_var,
            maximum=500, mode="determinate",
        )
        self.progress.pack(fill=tk.X, pady=(7, 10))

        metrics = tk.Frame(pin, bg=PANEL)
        metrics.pack(fill=tk.X)
        for column, (caption, variable) in enumerate((
            ("РАУНДОВ", self.rounds_var),
            ("СКОРОСТЬ", self.speed_var),
            ("ОСТАЛОСЬ", self.eta_var),
        )):
            metrics.grid_columnconfigure(column, weight=1)
            cell = tk.Frame(metrics, bg=PANEL)
            cell.grid(row=0, column=column, sticky="w")
            tk.Label(cell, text=caption, font=("Segoe UI", 8, "bold"), bg=PANEL,
                     fg=MUTED).pack(anchor="w")
            tk.Label(cell, textvariable=variable, font=("Segoe UI", 12, "bold"), bg=PANEL,
                     fg=TEXT).pack(anchor="w")

        # --- Кнопки управления ---
        actions = tk.Frame(outer, bg=BG)
        actions.pack(fill=tk.X, pady=(12, 0))
        self.start_btn = self._button(actions, "▶   СТАРТ", self.start_farm, "#238636", "#2ea043")
        self.start_btn.configure(font=("Segoe UI", 11, "bold"), padx=24, pady=9)
        self.start_btn.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.stop_btn = self._button(actions, "■   СТОП", self.stop_farm, "#5a2529", "#7a2d33",
                                     font=("Segoe UI", 11, "bold"))
        self.stop_btn.configure(state=tk.DISABLED, padx=24, pady=9)
        self.stop_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(10, 0))
        self.clear_btn = self._button(actions, "Очистить лог", self.clear_log, PANEL_2, "#33405a",
                                      font=("Segoe UI", 9, "bold"))
        self.clear_btn.pack(side=tk.LEFT, padx=(10, 0))

        # --- Журнал ---
        log_box = tk.Frame(outer, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        log_box.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
        log_head = tk.Frame(log_box, bg=PANEL)
        log_head.pack(fill=tk.X, padx=14, pady=(9, 0))
        tk.Label(log_head, text="ЖУРНАЛ", font=("Segoe UI", 8, "bold"), bg=PANEL,
                 fg=MUTED).pack(side=tk.LEFT)
        self.log_text = tk.Text(
            log_box, height=11, bg="#0d1015", fg="#cfd6e4", insertbackground=TEXT,
            relief=tk.FLAT, bd=0, font=("Consolas", 9), wrap=tk.WORD,
            padx=12, pady=8, state=tk.DISABLED, highlightthickness=0,
        )
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 0), pady=(5, 8))
        scroll = tk.Scrollbar(log_box, command=self.log_text.yview, bg=PANEL_2,
                              troughcolor=PANEL, activebackground=BORDER, relief=tk.FLAT)
        scroll.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 6), pady=8)
        self.log_text.configure(yscrollcommand=scroll.set)

        self._set_running_ui(False)

    # --------------------------------------------------------------- utilities
    def _tk_exception(self, exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        self._append_log("[ОШИБКА ИНТЕРФЕЙСА] " + text)
        messagebox.showerror("Ошибка интерфейса", str(exc), parent=self.root)

    def _put(self, kind: str, payload=None):
        self.events.put((kind, payload))

    def _append_log(self, text: str):
        text = text.strip("\n")
        if not text:
            return
        self.log_text.configure(state=tk.NORMAL)
        for line in text.splitlines():
            if not line.strip():
                continue
            self.log_text.insert(tk.END, f"[{time.strftime('%H:%M:%S')}] {line}\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _log_from_worker(self, text: str):
        self._put("log", text)

    def clear_log(self):
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _set_connection(self, color: str, title: str, detail: str):
        self.dot.configure(fg=color)
        self.status_var.set(title)
        self.conn_detail.configure(text=detail)

    def _set_running_ui(self, running: bool):
        normal = tk.DISABLED if running else tk.NORMAL
        self.start_btn.configure(state=normal)
        self.stop_btn.configure(state=tk.NORMAL if running else tk.DISABLED)
        self.target_entry.configure(state=normal)
        self.mult_entry.configure(state=normal)
        self.check_btn.configure(state=tk.DISABLED if (running or self.checking) else tk.NORMAL)
        self.open_btn.configure(state=tk.DISABLED if (running or self.opening) else tk.NORMAL)

    # ---------------------------------------------------------- event handling
    def _poll_events(self):
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "log":
                    self._append_log(payload)
                elif kind == "check_result":
                    self._handle_check_result(payload)
                elif kind == "progress":
                    self._handle_progress(payload)
                elif kind == "finished":
                    self._handle_finished(payload)
                elif kind == "failed":
                    self._handle_failed(*payload)
                elif kind == "action_result":
                    self._handle_action_result(payload)
        except queue.Empty:
            pass
        self.root.after(80, self._poll_events)

    def _handle_check_result(self, result: CheckResult):
        self.checking = False
        self._append_log(("✓ " if result.ok else "✗ ") + result.title + ": " + result.message)
        if result.ok:
            self._set_connection(GREEN, result.title, result.message)
        else:
            self._set_connection(RED, result.title, result.message)
        if not self.running:
            self._set_running_ui(False)

    def _handle_progress(self, data: dict):
        earned = float(data["earned"])
        target = float(data["target"])
        percent = min(100.0, earned / target * 100.0) if target > 0 else 0.0
        self.progress_var.set(min(earned, target))
        self.progress.configure(maximum=max(target, 1.0))
        self.farmed_var.set(f"{earned:.0f} / {target:.0f} ★")
        self.percent_var.set(f"{percent:.0f}%")
        self.rounds_var.set(str(data["rounds"]))
        self.speed_var.set(f"{data['session_rate']:.1f} ★/с")
        self.eta_var.set(format_eta(data["eta_seconds"]) if data["eta_seconds"] > 0 else "0м 00с")
        name = "Эксперт" if data["mode"] == "Expert" else "Сложная"
        self._set_connection(
            GREEN, "Фарм идёт",
            f"Режим: {name}  •  последний раунд: {data['round_elapsed']:.2f} с, {data['taps']} тапов",
        )

    def _handle_finished(self, result: dict):
        self.running = False
        earned = float(result["earned"])
        rounds = int(result["rounds"])
        elapsed = float(result["elapsed"])
        stopped = bool(result["stopped"])
        if stopped:
            self._set_connection(
                YELLOW, "Остановлено",
                f"Нафармлено {earned:.0f} ★ за {rounds} раундов. Можно продолжить, нажав «Старт».",
            )
        else:
            self.progress_var.set(min(earned, float(result["target"])))
            self._set_connection(
                GREEN, "Готово!",
                f"Нафармлено {earned:.0f} ★ за {rounds} раундов ({format_eta(elapsed).lstrip('~')}).",
            )
        if self._closing:
            self.root.destroy()
            return
        self._set_running_ui(False)
        if stopped:
            messagebox.showinfo("Фарм остановлен", f"Нафармлено {earned:.0f} ★ за {rounds} раундов.", parent=self.root)
        else:
            try:
                self.root.bell()
            except tk.TclError:
                pass
            messagebox.showinfo(
                "Цель достигнута!",
                f"Нафармлено {earned:.0f} ★ за {rounds} раундов.\n"
                f"Средняя скорость: {earned / max(elapsed, 1e-9):.1f} ★/с.\n\n"
                "Скрипт остался на экране награды. При следующем запуске он сам нажмёт кнопку и продолжит.",
                parent=self.root,
            )

    def _handle_failed(self, title: str, message: str):
        self.running = False
        self._append_log(f"✗ {title}: {message}")
        self._set_connection(RED, title, message)
        if self._closing:
            self.root.destroy()
            return
        self._set_running_ui(False)
        messagebox.showerror(title, message, parent=self.root)

    def _handle_action_result(self, result: CheckResult):
        self.opening = False
        self._append_log(("✓ " if result.ok else "✗ ") + result.title + ": " + result.message)
        if result.ok:
            self._set_connection(YELLOW, result.title, result.message)
            self._set_running_ui(False)
            messagebox.showinfo(result.title, result.message, parent=self.root)
        else:
            self._set_connection(RED, result.title, result.message)
            self._set_running_ui(False)
            messagebox.showwarning(result.title, result.message, parent=self.root)

    # ------------------------------------------------------------- check/game
    def check_connection(self):
        if self.running or self.checking:
            return
        self.checking = True
        self.check_btn.configure(state=tk.DISABLED)
        self._set_connection(YELLOW, "Проверка подключения…", "Смотрю ADB, телефон, игру и поле головоломки…")
        threading.Thread(target=self._check_worker, daemon=True).start()

    def _check_worker(self):
        try:
            preflight(self._log_from_worker)
        except UserError as exc:
            result = CheckResult(False, "not_ready", exc.title, exc.message)
        except Exception as exc:
            title, message = friendly_error(exc)
            result = CheckResult(False, "error", title, message)
        else:
            result = CheckResult(True, "ready", "Всё готово",
                                 "Телефон подключён, игра открыта, поле распознано. Можно нажимать «Старт».")
        self._put("check_result", result)

    def open_game(self):
        if self.running or self.opening:
            return
        self.opening = True
        self.open_btn.configure(state=tk.DISABLED)
        self._set_connection(YELLOW, "Открываю игру…", "Отправляю команду запуска на телефон…")

        def worker():
            try:
                conn = diagnose_connection()
                if not conn.ok:
                    result = conn
                else:
                    awake = check_screen_awake(conn.serial)
                    if not awake.ok:
                        result = awake
                    else:
                        result = launch_game(conn.serial)
            except Exception as exc:
                title, message = friendly_error(exc)
                result = CheckResult(False, "error", title, message)
            self._put("action_result", result)

        threading.Thread(target=worker, daemon=True).start()

    # -------------------------------------------------------------------- farm
    def start_farm(self):
        if self.running:
            return
        raw_target = self.target_var.get().strip().replace(" ", "").replace("\u00a0", "")
        try:
            target = int(raw_target)
            if target <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Неверная цель", "Введите целое число звёзд больше нуля. Например: 500.", parent=self.root)
            return

        raw_mult = self.mult_var.get().strip().replace(",", ".")
        try:
            multiplier = float(raw_mult)
            if not math.isfinite(multiplier) or multiplier <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Неверный множитель", "Введите положительное число, например 1.0.", parent=self.root)
            return

        self.running = True
        self.stop_event.clear()
        self._set_running_ui(True)
        self._set_connection(YELLOW, "Запускаю фарм…", "Проверяю подключение, экран и поле головоломки…")
        self.progress_var.set(0.0)
        self.progress.configure(maximum=float(target))
        self.farmed_var.set(f"0 / {target} ★")
        self.percent_var.set("0%")
        self.rounds_var.set("0")
        self.speed_var.set("—")
        self.eta_var.set("—")
        self._append_log("────────── Новый запуск ──────────")

        threading.Thread(target=self._farm_worker, args=(target, multiplier), daemon=True).start()

    def _farm_worker(self, target: int, multiplier: float):
        try:
            preflight(self._log_from_worker)
            if self.stop_event.is_set():
                result = {"earned": 0.0, "rounds": 0, "elapsed": 0.0, "stopped": True, "target": target}
            else:
                result = farm_by_stars(
                    target, multiplier,
                    log=self._log_from_worker,
                    stop_event=self.stop_event,
                    progress=lambda data: self._put("progress", data),
                )
            self._put("finished", result)
        except UserError as exc:
            self._put("failed", (exc.title, exc.message))
        except Exception as exc:
            title, message = friendly_error(exc)
            self._put("log", "[ТЕХНИЧЕСКАЯ ОШИБКА]\n" + traceback.format_exc())
            self._put("failed", (title, message))

    def stop_farm(self):
        if not self.running:
            return
        self.stop_event.set()
        self.stop_btn.configure(state=tk.DISABLED)
        self._set_connection(YELLOW, "Останавливаю…", "Жду завершения текущего шага (обычно до пары секунд)…")
        self._append_log("Нажата кнопка «Стоп»: завершаю текущий шаг…")

    # ----------------------------------------------------------------- closing
    def on_close(self):
        if self._closing:
            return
        if self.running:
            if not messagebox.askyesno(
                "Выход", "Фарм ещё идёт. Остановить его и закрыть программу?", parent=self.root
            ):
                return
            self._closing = True
            self._close_deadline = time.monotonic() + 15.0
            self.stop_event.set()
            self._set_connection(YELLOW, "Останавливаю и закрываю…", "Жду, пока скрипт корректно завершит шаг…")
            self.root.after(120, self._wait_for_close)
            return
        self.root.destroy()

    def _wait_for_close(self):
        if not self.running or time.monotonic() > self._close_deadline:
            self.root.destroy()
            return
        self.root.after(120, self._wait_for_close)

    # -------------------------------------------------------------------- help
    def show_adb_help(self):
        messagebox.showinfo(
            "Как включить отладку по USB",
            "1. На телефоне: Настройки → О телефоне → 7 раз нажмите «Номер сборки».\n"
            "2. Настройки → Система → Для разработчиков → включите «Отладка по USB».\n"
            "3. Подключите телефон USB-кабелем к компьютеру (режим передачи файлов).\n"
            "4. Разблокируйте телефон и подтвердите запрос «Разрешить отладку с этого компьютера?».\n"
            "5. В программе нажмите «Проверить». Если телефон авторизован — можно играть.\n\n"
            "Если компьютер не видит телефон: попробуйте другой USB-кабель или порт, "
            "включите «Отладка по USB (настройки безопасности)» / установите драйвер производителя.",
            parent=self.root,
        )

    def show_about(self):
        messagebox.showinfo(
            "О программе",
            f"Exponential Idle — автосолвер векторной головоломки\nВерсия {APP_VERSION}\n\n"
            "OpenCV + линейная алгебра над GF(2)/GF(3) + быстрый ввод через Monkey.\n"
            "Проект не связан с Conic Games. Используйте на свой страх и риск.",
            parent=self.root,
        )


def self_check(output_path: str | None) -> int:
    """Диагностика собранного EXE: запускается как `ExponentialIdleSolver.exe --self-check report.txt`."""
    lines: list[str] = []
    exit_code = 0

    def log(text):
        lines.append(str(text))

    try:
        log(f"ExponentialIdleSolver {APP_VERSION}")
        log(f"frozen={getattr(sys, 'frozen', False)}  python={sys.version.split()[0]}")
        log(f"meipass={getattr(sys, '_MEIPASS', '')}")
        import cv2
        import numpy
        import ppadb
        log(f"numpy={numpy.__version__}  opencv={cv2.__version__}")
        log(f"icon_exists={os.path.isfile(_resource_path(os.path.join('assets', 'icon.ico')))}")

        from fast_input import _adb_path
        from device_diagnostics import adb_run

        adb_path = _adb_path()
        log(f"adb_path={adb_path}")
        log(f"adb_exists={os.path.isfile(adb_path)}")
        version = adb_run(["version"], timeout=10)
        log("adb_version=" + (version.stdout.splitlines()[0] if version.stdout else "(empty)"))

        result = diagnose_connection()
        log(f"connection={result.ok}  code={result.code}  title={result.title}")
        log(result.message.replace("\n", " | "))
        if result.ok and result.serial:
            awake = check_screen_awake(result.serial)
            log(f"screen={awake.ok}  ({awake.code})")
            installed = check_app_installed(result.serial)
            log(f"app_installed={installed.ok}  ({installed.code})")
            foreground = check_app_in_foreground(result.serial)
            log(f"game_foreground={foreground.ok}  ({foreground.code})")
        try:
            mode = preflight(log)
            log(f"preflight=OK  mode={mode}")
        except UserError as exc:
            log(f"preflight=NOT_READY  title={exc.title}")
            log(exc.message.replace("\n", " | "))
    except Exception:
        exit_code = 1
        log(traceback.format_exc())

    report = "\n".join(lines) + "\n"
    if output_path is None:
        output_path = os.path.join(os.environ.get("TEMP", os.getcwd()), "ExponentialIdleSolver_selfcheck.txt")
    try:
        with open(output_path, "w", encoding="utf-8") as handle:
            handle.write(report)
        if sys.stdout is not None:
            print(report)
    except OSError:
        if sys.stdout is not None:
            print(report)
    return exit_code


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--self-check":
        report_path = sys.argv[2] if len(sys.argv) > 2 else None
        raise SystemExit(self_check(report_path))
    if os.name == "nt":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        # На случай, если Tk вообще не смог инициализировать окно.
        if os.name == "nt":
            try:
                ctypes.windll.user32.MessageBoxW(0, f"Не удалось создать окно: {exc}", "Exponential Idle", 0x10)
            except Exception:
                pass
        return
    SolverApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
