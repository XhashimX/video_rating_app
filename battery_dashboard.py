import json
import queue
import re
import shutil
import subprocess
import threading
import time
import tkinter as tk
from collections import deque
from tkinter import ttk
import psutil

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

WINDOW_OPTIONS = {
    "15 ثانية": 15,
    "30 ثانية": 30,
    "1 دقيقة": 60,
    "3 دقائق": 180,
    "5 دقائق": 300,
    "10 دقائق": 600,
}

SORT_OPTIONS = {
    "الأكثر استهلاكاً (تقدير شامل)": "power_score",
    "ضغط المعالج (CPU %)": "cpu",
    "نشاط القرص (Disk I/O)": "io_kbps",
    "استهلاك الذاكرة (RAM)": "mem_mb",
    "عدد العمليات": "count",
}


def as_list(value):
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        return [value]
    return []


def format_duration_ar(hours):
    if hours <= 0:
        return "0 دقيقة"
    total_minutes = int(round(hours * 60))
    hrs = total_minutes // 60
    mins = total_minutes % 60
    if hrs == 0:
        return f"{mins} دقيقة"
    return f"{hrs} ساعة و {mins:02d} دقيقة"


def format_window_progress(observed_sec, target_sec):
    if target_sec < 60:
        return f"{int(round(observed_sec))} / {target_sec} ثانية"
    return f"{observed_sec / 60.0:.1f} / {target_sec // 60} دقيقة"


class PersistentTelemetryReader:
    def __init__(self):
        self.proc = None
        self.lock = threading.Lock()

    def _start(self):
        self.close()
        try:
            self.proc = subprocess.Popen(
                ["powershell", "-NoLogo", "-NoProfile", "-Command", "-"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=CREATE_NO_WINDOW,
            )
            init_cmd = "$OutputEncoding = [Console]::OutputEncoding = [System.Text.Encoding]::UTF8\n"
            self.proc.stdin.write(init_cmd)
            self.proc.stdin.flush()
        except OSError:
            self.proc = None

    def close(self):
        if self.proc is not None:
            try:
                self.proc.terminate()
            except OSError:
                pass
            self.proc = None

    def read(self):
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                self._start()
            if self.proc is None:
                return None

            cmd = (
                "$s = @(Get-CimInstance -Namespace root\\wmi -ClassName BatteryStatus "
                "-ErrorAction SilentlyContinue | Where-Object { $_.Active });"
                "$f = @(Get-CimInstance -Namespace root\\wmi -ClassName BatteryFullChargedCapacity "
                "-ErrorAction SilentlyContinue | Where-Object { $_.Active });"
                "$d = @(Get-WmiObject -Namespace root\\wmi -Class BatteryStaticData "
                "-ErrorAction SilentlyContinue | Where-Object { $_.Active });"
                "$c = @(Get-CimInstance -Namespace root\\wmi -ClassName BatteryCycleCount "
                "-ErrorAction SilentlyContinue | Where-Object { $_.Active });"
                "$b = @(Get-CimInstance -Namespace root\\wmi -ClassName WmiMonitorBrightness "
                "-ErrorAction SilentlyContinue | Where-Object { $_.Active });"
                "$p = (powercfg /getactivescheme) -join ' ';"
                "@{ Status = $s; Full = $f; Static = $d; Cycle = $c; Bright = $b; Plan = $p } "
                "| ConvertTo-Json -Depth 4 -Compress; "
                "Write-Output '__END_OF_DATA__'\n"
            )

            try:
                self.proc.stdin.write(cmd)
                self.proc.stdin.flush()
                lines = []
                while True:
                    line = self.proc.stdout.readline()
                    if not line:
                        self.close()
                        return None
                    stripped = line.strip()
                    if stripped == "__END_OF_DATA__":
                        break
                    if stripped:
                        lines.append(stripped)
            except (OSError, ValueError):
                self.close()
                return None

        raw_json = "".join(lines).strip()
        if not raw_json:
            return None

        try:
            data = json.loads(raw_json)
        except json.JSONDecodeError:
            return None

        statuses = as_list(data.get("Status"))
        fulls = as_list(data.get("Full"))
        statics = as_list(data.get("Static"))
        cycles = as_list(data.get("Cycle"))
        brights = as_list(data.get("Bright"))
        plan_raw = str(data.get("Plan") or "")

        if not statuses:
            return None

        remaining_mwh = sum(s.get("RemainingCapacity") or 0 for s in statuses)
        full_mwh = sum(f.get("FullChargedCapacity") or 0 for f in fulls)
        designed_mwh = sum(d.get("DesignedCapacity") or 0 for d in statics)

        cycle_vals = [
            c.get("CycleCount")
            for c in cycles
            if isinstance(c.get("CycleCount"), (int, float)) and c.get("CycleCount") >= 0
        ]
        cycle_count = int(cycle_vals[0]) if cycle_vals else None

        discharging = any(bool(s.get("Discharging")) for s in statuses)
        charging = any(bool(s.get("Charging")) for s in statuses)
        power_online = any(bool(s.get("PowerOnline")) for s in statuses)

        discharge_mw = 0
        voltages = []
        for s in statuses:
            rate = s.get("DischargeRate")
            if isinstance(rate, (int, float)) and 0 < rate < 500000:
                discharge_mw += rate
            volt = s.get("Voltage")
            if isinstance(volt, (int, float)) and 0 < volt < 100000:
                voltages.append(volt)

        voltage_v = (sum(voltages) / len(voltages)) / 1000.0 if voltages else 0.0

        brightness = None
        for b in brights:
            val = b.get("CurrentBrightness")
            if isinstance(val, (int, float)):
                brightness = int(val)
                break

        plan_match = re.search(r"\(([^)]+)\)", plan_raw)
        power_plan = plan_match.group(1) if plan_match else "غير معروف"

        health_pct = (full_mwh / designed_mwh * 100.0) if designed_mwh > 0 and full_mwh > 0 else None

        return {
            "remaining_wh": remaining_mwh / 1000.0,
            "full_wh": full_mwh / 1000.0,
            "designed_wh": designed_mwh / 1000.0,
            "health_pct": health_pct,
            "cycle_count": cycle_count,
            "discharge_w": discharge_mw / 1000.0,
            "voltage_v": voltage_v,
            "discharging": discharging,
            "charging": charging,
            "power_online": power_online,
            "brightness": brightness,
            "power_plan": power_plan,
        }


def query_nvidia_gpu():
    exe = shutil.which("nvidia-smi")
    if not exe:
        return "غير موجود (كرت شاشة مدمج فقط)"
    try:
        res = subprocess.run(
            [
                exe,
                "--query-gpu=name,power.draw,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=3,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )
        out = res.stdout.strip()
        if res.returncode != 0 or not out:
            return "في وضع السكون أو غير متاح"
        lines = []
        for line in out.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 3:
                lines.append(f"{parts[0]} | {parts[1]} واط | حمل {parts[2]}%")
            else:
                lines.append(line)
        return " ; ".join(lines)
    except (subprocess.SubprocessError, OSError):
        return "تعذر الفحص"


class ProcessTracker:
    def __init__(self):
        self.cpu_count = psutil.cpu_count(logical=True) or 1
        self.cached_procs = {}
        self.prev_io = {}
        psutil.cpu_percent(interval=None)

    def sample(self):
        now = time.monotonic()
        active_keys = set()
        grouped = {}

        for proc in psutil.process_iter(["pid", "name", "create_time"]):
            try:
                pid = proc.info["pid"]
                if pid == 0:
                    continue
                name = proc.info["name"] or f"PID {pid}"
                ctime = proc.info["create_time"]
                key = (pid, ctime)
                active_keys.add(key)

                tracked = self.cached_procs.get(key)
                if tracked is None:
                    tracked = proc
                    tracked.cpu_percent(interval=None)
                    self.cached_procs[key] = tracked
                    cpu_pct = 0.0
                else:
                    cpu_pct = tracked.cpu_percent(interval=None) / self.cpu_count

                mem_mb = tracked.memory_info().rss / (1024.0 * 1024.0)

                io_kbps = 0.0
                try:
                    io = tracked.io_counters()
                    total_bytes = io.read_bytes + io.write_bytes
                    prev = self.prev_io.get(key)
                    if prev is not None:
                        dt = now - prev[0]
                        if dt > 0:
                            io_kbps = max(0.0, (total_bytes - prev[1]) / 1024.0 / dt)
                    self.prev_io[key] = (now, total_bytes)
                except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess, AttributeError, OSError):
                    pass

                gkey = name.lower()
                entry = grouped.get(gkey)
                if entry is None:
                    grouped[gkey] = {
                        "name": name,
                        "count": 1,
                        "cpu": cpu_pct,
                        "mem_mb": mem_mb,
                        "io_kbps": io_kbps,
                    }
                else:
                    entry["count"] += 1
                    entry["cpu"] += cpu_pct
                    entry["mem_mb"] += mem_mb
                    entry["io_kbps"] += io_kbps
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        stale = [k for k in self.cached_procs if k not in active_keys]
        for k in stale:
            self.cached_procs.pop(k, None)
            self.prev_io.pop(k, None)

        rows = []
        for entry in grouped.values():
            cpu_val = entry["cpu"]
            io_val = entry["io_kbps"]
            mem_val = entry["mem_mb"]
            power_score = (cpu_val * 3.0) + min(io_val / 500.0, 40.0) + (mem_val / 1024.0) * 2.0

            if cpu_val >= 15.0 or io_val >= 5000.0 or power_score >= 45.0:
                impact_ar = "مرتفع"
                tag = "High"
            elif cpu_val >= 3.0 or io_val >= 500.0 or power_score >= 12.0:
                impact_ar = "متوسط"
                tag = "Medium"
            else:
                impact_ar = "منخفض"
                tag = "Low"

            entry["power_score"] = power_score
            entry["impact"] = impact_ar
            entry["tag"] = tag
            rows.append(entry)

        total_cpu = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory()
        return {
            "total_cpu": total_cpu,
            "ram_used_gb": mem.used / (1024.0 ** 3),
            "ram_total_gb": mem.total / (1024.0 ** 3),
            "ram_pct": mem.percent,
            "processes": rows,
        }


class BatteryDashboardApp:
    def __init__(self, root):
        self.root = root
        self.root.title("محلل البطارية والاستهلاك الذكي")
        self.root.geometry("1040x770")
        self.root.minsize(900, 670)
        self.root.configure(bg="#181825")

        self.interval_seconds = 3
        self.window_label = tk.StringVar(value="30 ثانية")
        self.window_seconds = WINDOW_OPTIONS[self.window_label.get()]
        self.sort_label = tk.StringVar(value="الأكثر استهلاكاً (تقدير شامل)")
        self.watt_history = deque(maxlen=max(1, self.window_seconds // self.interval_seconds))

        self.last_payload = None
        self.last_gpu_info = "لم يتم الفحص بعد (اضغط فحص كرت NVIDIA)"
        self.explain_window = None
        self.explain_text_widget = None
        self.status_after_id = None

        self.data_queue = queue.Queue(maxsize=2)
        self.gpu_queue = queue.Queue(maxsize=2)
        self.stop_event = threading.Event()
        self.force_refresh_event = threading.Event()
        self.reader = PersistentTelemetryReader()

        self._setup_styles()
        self._build_ui()

        self.worker = threading.Thread(target=self._background_loop, daemon=True)
        self.worker.start()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(200, self._poll_queues)

    def _setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#181825")
        style.configure("Card.TFrame", background="#24273a", relief="flat")
        style.configure("TLabel", background="#24273a", foreground="#cad3f5", font=("Segoe UI", 10))
        style.configure("Header.TLabel", background="#181825", foreground="#8aadf4", font=("Segoe UI", 15, "bold"))
        style.configure("SubHeader.TLabel", background="#181825", foreground="#a6da95", font=("Segoe UI", 9))
        style.configure("CardTitle.TLabel", background="#24273a", foreground="#8aadf4", font=("Segoe UI", 11, "bold"))
        style.configure("Value.TLabel", background="#24273a", foreground="#ffffff", font=("Segoe UI", 10, "bold"))
        style.configure("Big.TLabel", background="#24273a", foreground="#a6da95", font=("Segoe UI", 17, "bold"))
        style.configure("Muted.TLabel", background="#181825", foreground="#939ab7", font=("Segoe UI", 9))
        style.configure("Toast.TLabel", background="#181825", foreground="#a6da95", font=("Segoe UI", 9, "bold"))
        style.configure(
            "Battery.Horizontal.TProgressbar",
            troughcolor="#1e2030",
            background="#a6da95",
            bordercolor="#24273a",
            lightcolor="#a6da95",
            darkcolor="#a6da95",
        )
        style.configure(
            "Treeview",
            background="#1e2030",
            foreground="#cad3f5",
            fieldbackground="#1e2030",
            rowheight=25,
            font=("Segoe UI", 9),
        )
        style.configure(
            "Treeview.Heading",
            background="#363a4f",
            foreground="#8aadf4",
            font=("Segoe UI", 9, "bold"),
        )
        style.map("Treeview", background=[("selected", "#494d64")])

    def _build_ui(self):
        top_bar = ttk.Frame(self.root)
        top_bar.pack(fill="x", padx=14, pady=(12, 8))

        title_box = ttk.Frame(top_bar)
        title_box.pack(side="right", anchor="n")
        ttk.Label(title_box, text="محلل البطارية والاستهلاك الذكي", style="Header.TLabel").pack(anchor="e")
        ttk.Label(
            title_box,
            text=f"يقرأ المستشعرات الحقيقية ويتحدث تلقائياً كل {self.interval_seconds} ثوانٍ",
            style="SubHeader.TLabel",
        ).pack(anchor="e")

        controls = ttk.Frame(top_bar)
        controls.pack(side="left", anchor="n")

        btn_row = ttk.Frame(controls)
        btn_row.pack(anchor="w", pady=(0, 6))

        refresh_btn = tk.Button(
            btn_row,
            text="تحديث الآن",
            command=self._trigger_refresh,
            bg="#8aadf4",
            fg="#181825",
            activebackground="#b7bdf8",
            activeforeground="#181825",
            relief="flat",
            padx=10,
            pady=4,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        refresh_btn.pack(side="left", padx=(0, 6))

        self.gpu_btn = tk.Button(
            btn_row,
            text="فحص كرت NVIDIA",
            command=self._trigger_gpu_check,
            bg="#363a4f",
            fg="#cad3f5",
            activebackground="#494d64",
            activeforeground="#ffffff",
            relief="flat",
            padx=10,
            pady=4,
            font=("Segoe UI", 9),
            cursor="hand2",
        )
        self.gpu_btn.pack(side="left", padx=(0, 6))

        copy_btn = tk.Button(
            btn_row,
            text="نسخ تقرير",
            command=self._copy_report,
            bg="#a6da95",
            fg="#181825",
            activebackground="#c3e8b5",
            activeforeground="#181825",
            relief="flat",
            padx=10,
            pady=4,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        copy_btn.pack(side="left", padx=(0, 6))

        explain_btn = tk.Button(
            btn_row,
            text="طباعة شرح",
            command=self._show_explanation,
            bg="#eed49f",
            fg="#181825",
            activebackground="#f5e3be",
            activeforeground="#181825",
            relief="flat",
            padx=10,
            pady=4,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        explain_btn.pack(side="left")

        opt_row = ttk.Frame(controls)
        opt_row.pack(anchor="w")

        window_box = ttk.Combobox(
            opt_row,
            values=list(WINDOW_OPTIONS.keys()),
            width=10,
            state="readonly",
            textvariable=self.window_label,
            justify="center",
        )
        window_box.pack(side="left", padx=(0, 6))
        window_box.bind("<<ComboboxSelected>>", self._on_window_change)

        tk.Label(
            opt_row,
            text=":حساب المتوسط لآخر",
            bg="#181825",
            fg="#cad3f5",
            font=("Segoe UI", 9),
        ).pack(side="left")

        cards_frame = ttk.Frame(self.root)
        cards_frame.pack(fill="x", padx=14, pady=4)
        cards_frame.columnconfigure(0, weight=1)
        cards_frame.columnconfigure(1, weight=1)

        sys_card = ttk.Frame(cards_frame, style="Card.TFrame", padding=12)
        sys_card.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        sys_card.columnconfigure(0, weight=1)

        ttk.Label(sys_card, text="أسباب استهلاك الطاقة الآن", style="CardTitle.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="e", pady=(0, 8)
        )

        self.lbl_cpu = self._add_row_ar(sys_card, 1, "ضغط المعالج الكلي:")
        self.lbl_ram = self._add_row_ar(sys_card, 2, "استهلاك الذاكرة (RAM):")
        self.lbl_bright = self._add_row_ar(sys_card, 3, "سطوع الشاشة:")
        self.lbl_plan = self._add_row_ar(sys_card, 4, "خطة طاقة ويندوز:")
        self.lbl_volt = self._add_row_ar(sys_card, 5, "جهد البطارية:")
        self.lbl_gpu = self._add_row_ar(sys_card, 6, "كرت الشاشة المنفصل:")
        self.lbl_gpu.config(text=self.last_gpu_info)

        bat_card = ttk.Frame(cards_frame, style="Card.TFrame", padding=12)
        bat_card.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        bat_card.columnconfigure(0, weight=1)

        ttk.Label(bat_card, text="حالة البطارية والوقت المتبقي", style="CardTitle.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="e", pady=(0, 8)
        )

        self.lbl_state = self._add_row_ar(bat_card, 1, "حالة الطاقة:")
        self.lbl_charge = self._add_row_ar(bat_card, 2, "الشحن الفعلي المتبقي:")
        self.progress = ttk.Progressbar(
            bat_card, style="Battery.Horizontal.TProgressbar", maximum=100, value=0
        )
        self.progress.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(2, 8))

        self.lbl_health = self._add_row_ar(bat_card, 4, "صحة البطارية:")
        self.lbl_instant = self._add_row_ar(bat_card, 5, "السحب اللحظي الآن:")
        self.lbl_avg = self._add_row_ar(bat_card, 6, "متوسط السحب الذكي:")

        self.lbl_eta = ttk.Label(bat_card, text="--", style="Big.TLabel")
        self.lbl_eta.grid(row=7, column=0, sticky="w", pady=(6, 0))
        ttk.Label(bat_card, text="الوقت المتبقي الدقيق:", style="TLabel").grid(
            row=7, column=1, sticky="e", pady=(6, 0)
        )

        chart_card = ttk.Frame(self.root, style="Card.TFrame", padding=(12, 8))
        chart_card.pack(fill="x", padx=14, pady=8)

        chart_hdr = ttk.Frame(chart_card, style="Card.TFrame")
        chart_hdr.pack(fill="x", pady=(0, 4))
        self.lbl_chart_info = ttk.Label(chart_hdr, text="بانتظار القراءات...", style="TLabel")
        self.lbl_chart_info.pack(side="left")
        ttk.Label(
            chart_hdr,
            text="الرسم البياني للسحب الحي بالواط (نقطة كل 3 ثوانٍ)",
            style="CardTitle.TLabel",
        ).pack(side="right")

        self.chart_canvas = tk.Canvas(
            chart_card, height=110, bg="#1e2030", highlightthickness=0
        )
        self.chart_canvas.pack(fill="x")
        self.chart_canvas.bind("<Configure>", lambda _e: self._draw_chart())

        proc_card = ttk.Frame(self.root, style="Card.TFrame", padding=12)
        proc_card.pack(fill="both", expand=True, padx=14, pady=(0, 6))

        proc_hdr = ttk.Frame(proc_card, style="Card.TFrame")
        proc_hdr.pack(fill="x", pady=(0, 6))

        sort_box = ttk.Combobox(
            proc_hdr,
            values=list(SORT_OPTIONS.keys()),
            width=28,
            state="readonly",
            textvariable=self.sort_label,
            justify="right",
        )
        sort_box.pack(side="left", padx=(0, 6))
        sort_box.bind("<<ComboboxSelected>>", self._on_sort_change)

        ttk.Label(proc_hdr, text=":الترتيب بحسب", style="TLabel").pack(side="left")

        ttk.Label(
            proc_hdr,
            text="أكثر البرامج استهلاكاً للموارد الآن (مجمّعة)",
            style="CardTitle.TLabel",
        ).pack(side="right")

        table_wrap = ttk.Frame(proc_card, style="Card.TFrame")
        table_wrap.pack(fill="both", expand=True)

        cols = ("impact", "io", "ram", "cpu", "count", "name")
        self.tree = ttk.Treeview(table_wrap, columns=cols, show="headings", selectmode="browse")
        self.tree.heading("impact", text="التأثير")
        self.tree.heading("io", text="القرص (KB/ث)")
        self.tree.heading("ram", text="الذاكرة (MB)")
        self.tree.heading("cpu", text="المعالج %")
        self.tree.heading("count", text="العمليات")
        self.tree.heading("name", text="اسم البرنامج")

        self.tree.column("impact", width=95, anchor="center")
        self.tree.column("io", width=120, anchor="center")
        self.tree.column("ram", width=115, anchor="center")
        self.tree.column("cpu", width=100, anchor="center")
        self.tree.column("count", width=85, anchor="center")
        self.tree.column("name", width=330, anchor="e")

        self.tree.tag_configure("High", foreground="#ed8796")
        self.tree.tag_configure("Medium", foreground="#eed49f")
        self.tree.tag_configure("Low", foreground="#cad3f5")

        scrollbar = ttk.Scrollbar(table_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        bottom_bar = ttk.Frame(self.root)
        bottom_bar.pack(fill="x", padx=14, pady=(0, 8))

        self.lbl_status = ttk.Label(bottom_bar, text="", style="Toast.TLabel")
        self.lbl_status.pack(side="left")

        ttk.Label(
            bottom_bar,
            text="الخط الأزرق = السحب كل 3 ثوانٍ | الخط الأخضر المتقطع = المتوسط الذكي",
            style="Muted.TLabel",
        ).pack(side="right")

    def _add_row_ar(self, parent, row, label_text):
        val = ttk.Label(parent, text="--", style="Value.TLabel")
        val.grid(row=row, column=0, sticky="w", pady=3)
        ttk.Label(parent, text=label_text, style="TLabel").grid(row=row, column=1, sticky="e", pady=3, padx=(10, 0))
        return val

    def _show_toast(self, message):
        self.lbl_status.config(text=message)
        if self.status_after_id is not None:
            self.root.after_cancel(self.status_after_id)
        self.status_after_id = self.root.after(5000, lambda: self.lbl_status.config(text=""))

    def _copy_to_clipboard(self, text):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()

    def _get_sorted_processes(self, rows):
        sort_key = SORT_OPTIONS.get(self.sort_label.get(), "power_score")
        return sorted(
            rows,
            key=lambda r: (r[sort_key], r["cpu"], r["io_kbps"], r["mem_mb"]),
            reverse=True,
        )

    def _on_window_change(self, _event=None):
        self.window_seconds = WINDOW_OPTIONS.get(self.window_label.get(), 30)
        new_max = max(1, self.window_seconds // self.interval_seconds)
        self.watt_history = deque(self.watt_history, maxlen=new_max)
        self._draw_chart()

    def _on_sort_change(self, _event=None):
        self._render_processes()

    def _trigger_refresh(self):
        self.force_refresh_event.set()

    def _trigger_gpu_check(self):
        self.gpu_btn.config(state="disabled", text="جاري الفحص...")
        threading.Thread(target=self._gpu_worker, daemon=True).start()

    def _gpu_worker(self):
        info = query_nvidia_gpu()
        try:
            self.gpu_queue.put_nowait(info)
        except queue.Full:
            pass

    def _background_loop(self):
        tracker = ProcessTracker()
        tracker.sample()
        time.sleep(0.5)

        while not self.stop_event.is_set():
            telemetry = self.reader.read()
            proc_data = tracker.sample()
            payload = {"telemetry": telemetry, "proc": proc_data}

            try:
                if self.data_queue.full():
                    self.data_queue.get_nowait()
                self.data_queue.put_nowait(payload)
            except (queue.Full, queue.Empty):
                pass

            self.force_refresh_event.wait(timeout=self.interval_seconds)
            self.force_refresh_event.clear()

    def _poll_queues(self):
        try:
            while True:
                payload = self.data_queue.get_nowait()
                self._update_ui(payload)
        except queue.Empty:
            pass

        try:
            while True:
                gpu_info = self.gpu_queue.get_nowait()
                self.last_gpu_info = gpu_info
                self.lbl_gpu.config(text=gpu_info)
                self.gpu_btn.config(state="normal", text="فحص كرت NVIDIA")
        except queue.Empty:
            pass

        if not self.stop_event.is_set():
            self.root.after(250, self._poll_queues)

    def _render_processes(self):
        if self.last_payload is None or self.last_payload.get("proc") is None:
            return
        rows = self._get_sorted_processes(self.last_payload["proc"]["processes"])[:25]
        for item in self.tree.get_children():
            self.tree.delete(item)
        for row in rows:
            self.tree.insert(
                "",
                "end",
                values=(
                    row["impact"],
                    f"{row['io_kbps']:.1f}",
                    f"{row['mem_mb']:.0f}",
                    f"{row['cpu']:.1f}%",
                    row["count"],
                    row["name"],
                ),
                tags=(row["tag"],),
            )

    def _update_ui(self, payload):
        self.last_payload = payload
        tel = payload["telemetry"]
        proc = payload["proc"]

        if tel is not None:
            rem_wh = tel["remaining_wh"]
            full_wh = tel["full_wh"]
            pct = (rem_wh / full_wh * 100.0) if full_wh > 0 else 0.0

            self.lbl_charge.config(text=f"{pct:.1f}% ({rem_wh:.2f} / {full_wh:.2f} واط-ساعة)")
            self.progress["value"] = max(0.0, min(100.0, pct))

            if tel["health_pct"] is not None:
                cycles_txt = f" | الدورات: {tel['cycle_count']}" if tel["cycle_count"] is not None else ""
                self.lbl_health.config(
                    text=f"{tel['health_pct']:.1f}% ({full_wh:.2f} / {tel['designed_wh']:.2f}){cycles_txt}"
                )
            else:
                self.lbl_health.config(text="غير متوفر")

            self.lbl_volt.config(text=f"{tel['voltage_v']:.2f} فولت" if tel["voltage_v"] > 0 else "--")
            self.lbl_bright.config(text=f"{tel['brightness']}%" if tel["brightness"] is not None else "شاشة خارجية")
            self.lbl_plan.config(text=tel["power_plan"])

            if tel["power_online"] or not tel["discharging"]:
                self.watt_history.clear()
                state_txt = "جاري الشحن" if tel["charging"] else "موصول بالشاحن"
                self.lbl_state.config(text=state_txt, foreground="#8aadf4")
                self.lbl_instant.config(text="على الشاحن")
                self.lbl_avg.config(text="--")
                self.lbl_eta.config(text="موصول بالشاحن", foreground="#8aadf4")
            else:
                self.lbl_state.config(text="يعمل على البطارية", foreground="#eed49f")
                inst_w = tel["discharge_w"]
                if inst_w > 0:
                    self.watt_history.append(inst_w)
                    avg_w = sum(self.watt_history) / len(self.watt_history)
                    obs_sec = len(self.watt_history) * self.interval_seconds
                    eta_inst = format_duration_ar(rem_wh / inst_w)
                    eta_smart = format_duration_ar(rem_wh / avg_w)
                    win_txt = format_window_progress(obs_sec, self.window_seconds)

                    self.lbl_instant.config(text=f"{inst_w:.2f} واط ({eta_inst})")
                    self.lbl_avg.config(text=f"{avg_w:.2f} واط ({win_txt})")
                    self.lbl_eta.config(text=eta_smart, foreground="#a6da95")
                else:
                    self.lbl_instant.config(text="جاري قراءة المستشعر...")
                    self.lbl_avg.config(text="--")
                    self.lbl_eta.config(text="--", foreground="#cad3f5")

            self._draw_chart()

        if proc is not None:
            self.lbl_cpu.config(text=f"{proc['total_cpu']:.1f}%")
            self.lbl_ram.config(
                text=f"{proc['ram_pct']:.1f}% ({proc['ram_used_gb']:.1f} / {proc['ram_total_gb']:.1f} GB)"
            )
            self._render_processes()

    def _build_raw_report(self):
        if self.last_payload is None:
            return "لا توجد بيانات جاهزة بعد. انتظر بضع ثوانٍ وحاول مجدداً."

        tel = self.last_payload.get("telemetry")
        proc = self.last_payload.get("proc")
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        lines = [f"=== تقرير حالة البطارية والاستهلاك ({timestamp}) ==="]

        if tel is not None:
            rem_wh = tel["remaining_wh"]
            full_wh = tel["full_wh"]
            pct = (rem_wh / full_wh * 100.0) if full_wh > 0 else 0.0
            lines.append(f"حالة الطاقة: {'على الشاحن' if (tel['power_online'] or not tel['discharging']) else 'يعمل على البطارية'}")
            lines.append(f"الشحن المتبقي: {pct:.1f}% ({rem_wh:.2f} / {full_wh:.2f} Wh)")
            if tel["health_pct"] is not None:
                cyc = f" | الدورات: {tel['cycle_count']}" if tel["cycle_count"] is not None else ""
                lines.append(f"صحة البطارية: {tel['health_pct']:.1f}% ({full_wh:.2f} / {tel['designed_wh']:.2f} Wh){cyc}")
            lines.append(f"جهد البطارية: {tel['voltage_v']:.2f} V")
            lines.append(f"سطوع الشاشة: {tel['brightness']}%" if tel["brightness"] is not None else "سطوع الشاشة: شاشة خارجية / غير متاح")
            lines.append(f"خطة طاقة ويندوز: {tel['power_plan']}")

            if tel["discharging"] and not tel["power_online"]:
                inst_w = tel["discharge_w"]
                lines.append(f"السحب اللحظي: {inst_w:.2f} W")
                if self.watt_history:
                    avg_w = sum(self.watt_history) / len(self.watt_history)
                    obs_sec = len(self.watt_history) * self.interval_seconds
                    lines.append(
                        f"المتوسط الذكي ({self.window_label.get()}): {avg_w:.2f} W "
                        f"| أقل: {min(self.watt_history):.2f} W | أعلى: {max(self.watt_history):.2f} W "
                        f"| المدة المقاسة: {int(obs_sec)} ثانية"
                    )
                    lines.append(f"الوقت المتبقي الدقيق (وفق المتوسط): {format_duration_ar(rem_wh / avg_w)}")
                elif inst_w > 0:
                    lines.append(f"الوقت المتبقي اللحظي: {format_duration_ar(rem_wh / inst_w)}")
        else:
            lines.append("تعذر قراءة مستشعرات البطارية.")

        lines.append(f"كرت الشاشة المنفصل (NVIDIA): {self.last_gpu_info}")

        if proc is not None:
            lines.append("")
            lines.append(
                f"ضغط المعالج الكلي: {proc['total_cpu']:.1f}% | "
                f"الذاكرة (RAM): {proc['ram_pct']:.1f}% ({proc['ram_used_gb']:.1f} / {proc['ram_total_gb']:.1f} GB)"
            )
            lines.append(f"أعلى البرامج حسب ({self.sort_label.get()}):")
            top_rows = self._get_sorted_processes(proc["processes"])[:15]
            for idx, r in enumerate(top_rows, 1):
                lines.append(
                    f"{idx}. {r['name']} (العمليات: {r['count']}) | "
                    f"معالج: {r['cpu']:.1f}% | رام: {r['mem_mb']:.0f} MB | "
                    f"قرص: {r['io_kbps']:.1f} KB/s | التأثير: {r['impact']}"
                )

        return "\n".join(lines)

    def _build_arabic_explanation(self):
        if self.last_payload is None:
            return "لا توجد بيانات كافية بعد، انتظر 3 ثوانٍ ثم اضغط زر (طباعة شرح) مرة أخرى."

        tel = self.last_payload.get("telemetry")
        proc = self.last_payload.get("proc")
        lines = ["=== الشرح والتشخيص الذكي لحالة جهازك الآن ===", ""]

        if tel is not None:
            rem_wh = tel["remaining_wh"]
            full_wh = tel["full_wh"]
            pct = (rem_wh / full_wh * 100.0) if full_wh > 0 else 0.0
            lines.append(f"1) وضع البطارية الحالي: بطاريتك مشحونة بنسبة {pct:.1f}% ({rem_wh:.2f} واط-ساعة متبقية من أصل {full_wh:.2f}).")

            if tel["health_pct"] is not None:
                hp = tel["health_pct"]
                if hp >= 80:
                    h_desc = "ممتازة وما زالت قريبة من سعة المصنع."
                elif hp >= 68:
                    h_desc = "جيدة ومتوسطة الاستهلاك (طبيعي مع مرور الوقت وعدد الدورات)."
                else:
                    h_desc = "ضعفت نسبياً مقارنة بسعة المصنع، مما يعني أن مدة بقائها الإجمالية أقل مما كانت جديدة."
                lines.append(f"2) صحة البطارية: {hp:.1f}% — حالتها {h_desc}")

            if tel["power_online"] or not tel["discharging"]:
                lines.append("3) الاستهلاك بالواط: الجهاز موصول بالشاحن حالياً، لذلك لا يوجد تفريغ لقياسه. افصل الشاحن لقياس السحب الفعلي.")
            else:
                inst_w = tel["discharge_w"]
                avg_w = (sum(self.watt_history) / len(self.watt_history)) if self.watt_history else inst_w
                ref_w = avg_w if avg_w > 0 else inst_w

                if ref_w > 0:
                    if ref_w < 12:
                        tier = "خفيف وممتاز جداً (مناسب للقراءة والتصفح البسيط ويمنحك أطول عمر بطارية)."
                    elif ref_w < 24:
                        tier = "متوسط وطبيعي جداً للعمل المكتبي وتعدد التبويبات."
                    elif ref_w < 38:
                        tier = "مرتفع نسبياً (يسحب البطارية أسرع من المعتاد بسبب برامج ثقيلة أو سطوع عالٍ أو كرت الشاشة)."
                    else:
                        tier = "مرتفع جداً وشاق (استهلاك قريب من الحد الأقصى؛ سيفرغ البطارية سريعاً خلال ساعة تقريباً)."

                    lines.append(f"3) كمية الاستهلاك الآن: السحب اللحظي هو {inst_w:.2f} واط، والمتوسط الذكي هو {avg_w:.2f} واط — هذا الاستهلاك {tier}")
                    lines.append(f"   الوقت المتوقع للبقاء بهذا المعدل: {format_duration_ar(rem_wh / ref_w)}.")

                    if abs(inst_w - avg_w) >= 4.0:
                        if inst_w < avg_w:
                            lines.append("   ملاحظة: السحب اللحظي الآن أقل من المتوسط، ما يعني أن استهلاك جهازك بدأ ينخفض للتو وسيتحسن الوقت المتوقع خلال ثوانٍ.")
                        else:
                            lines.append("   ملاحظة: السحب اللحظي الآن أعلى من المتوسط، ما يعني أن هناك برنامجاً أو مهمة بدأت تسحب طاقة إضافية للتو.")
        else:
            lines.append("تعذر قراءة مستشعرات البطارية في هذه اللحظة.")

        lines.append("")
        lines.append("4) تحليل الأسباب الرئيسية التي تسحب الطاقة الآن:")

        reasons_found = False
        if proc is not None:
            total_cpu = proc["total_cpu"]
            ram_pct = proc["ram_pct"]
            by_score = sorted(proc["processes"], key=lambda r: r["power_score"], reverse=True)
            by_cpu = sorted(proc["processes"], key=lambda r: r["cpu"], reverse=True)
            by_ram = sorted(proc["processes"], key=lambda r: r["mem_mb"], reverse=True)
            by_io = sorted(proc["processes"], key=lambda r: r["io_kbps"], reverse=True)

            if total_cpu >= 25.0:
                reasons_found = True
                top_cpu_txt = "، ".join(f"{r['name']} ({r['cpu']:.1f}%)" for r in by_cpu[:3] if r["cpu"] > 0.5)
                lines.append(f"   - ضغط المعالج مرتفع ({total_cpu:.1f}%): المعالج يبذل مجهوداً كبيراً الآن. أبرز المسببين: {top_cpu_txt}.")
            else:
                top_cpu_txt = "، ".join(f"{r['name']} ({r['cpu']:.1f}%)" for r in by_cpu[:3] if r["cpu"] > 0.3)
                if top_cpu_txt:
                    lines.append(f"   - ضغط المعالج الكلي هادئ ({total_cpu:.1f}%)، وأنشط البرامج فيه: {top_cpu_txt}.")

            if ram_pct >= 85.0:
                reasons_found = True
                top_ram_txt = "، ".join(f"{r['name']} ({r['mem_mb']:.0f} MB)" for r in by_ram[:3])
                lines.append(f"   - الذاكرة (RAM) شبه ممتلئة ({ram_pct:.1f}%): امتلاء الرام يضغط على القرص الصلب ويزيد الحرارة والسحب. الأكثر استهلاكاً: {top_ram_txt}.")

            high_io = [r for r in by_io[:3] if r["io_kbps"] >= 800.0]
            if high_io:
                reasons_found = True
                io_txt = "، ".join(f"{r['name']} ({r['io_kbps']:.0f} KB/ث)" for r in high_io)
                lines.append(f"   - نشاط قرص مرتفع: هناك قراءة/كتابة ملفات قوية تستهلك طاقة من القرص والمعالج عبر: {io_txt}.")

            if by_score:
                top3 = "، ".join(f"{r['name']}" for r in by_score[:3])
                lines.append(f"   - ترتيب أثقل البرامج الإجمالي على جهازك الآن: {top3}.")

        if tel is not None:
            if tel["brightness"] is not None and tel["brightness"] >= 65:
                reasons_found = True
                lines.append(f"   - سطوع الشاشة مرتفع ({tel['brightness']}%): خفضه إلى 40–50% يوفر عادةً 2 إلى 5 واط مباشرة.")
            if "high" in tel["power_plan"].lower() or "أداء" in tel["power_plan"]:
                reasons_found = True
                lines.append(f"   - خطة الطاقة مضبوطة على ({tel['power_plan']}): هذا يرفع تردد المعالج حتى وقت الخمول، والأفضل استخدام Balanced على البطارية.")

        if "واط" in self.last_gpu_info:
            w_match = re.search(r"([\d.]+)\s*واط", self.last_gpu_info)
            l_match = re.search(r"حمل\s*([\d.]+)%", self.last_gpu_info)
            if w_match:
                gpu_w = float(w_match.group(1))
                gpu_l = float(l_match.group(1)) if l_match else 0.0
                if gpu_w >= 3.0:
                    reasons_found = True
                    if gpu_l <= 5.0:
                        lines.append(f"   - كرت الشاشة المنفصل مستيقظ دون عمل ({gpu_w:.2f} واط عند حمل {gpu_l:.0f}%): هناك برنامج يبقيه نشطاً ويسحب طاقة بلا فائدة.")
                    else:
                        lines.append(f"   - كرت الشاشة المنفصل يعمل بنشاط ({gpu_w:.2f} واط بحمل {gpu_l:.0f}%): وهذا من أكبر أسباب استنزاف البطارية.")

        if not reasons_found:
            lines.append("   - لم يتم رصد استهلاك شاذ من برنامج واحد؛ الاستهلاك موزع بشكل طبيعي على النظام والشاشة.")

        return "\n".join(lines)

    def _copy_report(self):
        report = self._build_raw_report()
        self._copy_to_clipboard(report)
        print("\n" + report + "\n")
        self._show_toast("✓ تم نسخ التقرير للحافظة وطباعته — يمكنك لصقه وإرساله الآن")

    def _show_explanation(self):
        explanation = self._build_arabic_explanation()
        print("\n" + explanation + "\n")

        if self.explain_window is None or not self.explain_window.winfo_exists():
            win = tk.Toplevel(self.root)
            win.title("الشرح والتشخيص التفصيلي لحالة جهازك")
            win.geometry("760x520")
            win.minsize(600, 400)
            win.configure(bg="#181825")

            hdr = ttk.Frame(win)
            hdr.pack(fill="x", padx=14, pady=(12, 8))

            ttk.Label(hdr, text="شرح تفصيلي لما يحدث في بطاريتك الآن", style="Header.TLabel").pack(side="right")

            btns = ttk.Frame(hdr)
            btns.pack(side="left")

            tk.Button(
                btns,
                text="إغلاق",
                command=win.destroy,
                bg="#363a4f",
                fg="#cad3f5",
                relief="flat",
                padx=10,
                pady=4,
                font=("Segoe UI", 9),
                cursor="hand2",
            ).pack(side="left", padx=(0, 6))

            tk.Button(
                btns,
                text="نسخ الشرح",
                command=lambda: (
                    self._copy_to_clipboard(self.explain_text_widget.get("1.0", "end-1c")),
                    self._show_toast("✓ تم نسخ الشرح للحافظة"),
                ),
                bg="#a6da95",
                fg="#181825",
                relief="flat",
                padx=10,
                pady=4,
                font=("Segoe UI", 9, "bold"),
                cursor="hand2",
            ).pack(side="left")

            box = ttk.Frame(win, style="Card.TFrame", padding=10)
            box.pack(fill="both", expand=True, padx=14, pady=(0, 12))

            txt = tk.Text(
                box,
                wrap="word",
                bg="#1e2030",
                fg="#cad3f5",
                font=("Segoe UI", 11),
                relief="flat",
                padx=12,
                pady=10,
                spacing1=3,
                spacing3=4,
            )
            txt.tag_configure("ar", justify="right")
            sb = ttk.Scrollbar(box, orient="vertical", command=txt.yview)
            txt.configure(yscrollcommand=sb.set)
            txt.pack(side="left", fill="both", expand=True)
            sb.pack(side="right", fill="y")

            self.explain_window = win
            self.explain_text_widget = txt

        self.explain_text_widget.config(state="normal")
        self.explain_text_widget.delete("1.0", "end")
        self.explain_text_widget.insert("1.0", explanation, "ar")
        self.explain_text_widget.config(state="disabled")
        self.explain_window.lift()
        self.explain_window.focus_force()

    def _draw_chart(self):
        c = self.chart_canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w < 50 or h < 30:
            return

        samples = list(self.watt_history)
        if not samples:
            self.lbl_chart_info.config(text="افصل الشاحن لبدء رسم الاستهلاك")
            c.create_text(w // 2, h // 2, text="لا توجد قراءات تفريغ بعد", fill="#8087a2", font=("Segoe UI", 10))
            return

        min_w = min(samples)
        max_w = max(samples)
        avg_w = sum(samples) / len(samples)
        self.lbl_chart_info.config(text=f"أقل: {min_w:.1f} واط | المتوسط: {avg_w:.1f} واط | أعلى: {max_w:.1f} واط")

        pad_x = 12
        pad_y = 14
        low = max(0.0, min_w - 2.0)
        high = max_w + 2.0
        span = max(2.0, high - low)

        avg_y = h - pad_y - ((avg_w - low) / span) * (h - 2 * pad_y)
        c.create_line(pad_x, avg_y, w - pad_x, avg_y, fill="#a6da95", dash=(4, 4), width=1)

        if len(samples) == 1:
            y = h - pad_y - ((samples[0] - low) / span) * (h - 2 * pad_y)
            c.create_oval(w // 2 - 4, y - 4, w // 2 + 4, y + 4, fill="#8aadf4", outline="")
            return

        points = []
        step_x = (w - 2 * pad_x) / max(1, len(samples) - 1)
        for i, val in enumerate(samples):
            x = pad_x + i * step_x
            y = h - pad_y - ((val - low) / span) * (h - 2 * pad_y)
            points.extend([x, y])

        c.create_line(points, fill="#8aadf4", width=2, smooth=False)
        c.create_oval(points[-2] - 3, points[-1] - 3, points[-2] + 3, points[-1] + 3, fill="#f5a97f", outline="")

    def _on_close(self):
        self.stop_event.set()
        self.reader.close()
        self.root.destroy()


def main():
    root = tk.Tk()
    BatteryDashboardApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()