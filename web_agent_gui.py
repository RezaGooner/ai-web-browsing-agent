import queue
import threading
import time
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText
from typing import Any

from config import (
    BASE_URL,
    HISTORY_FILE,
    MODEL,
    OPENAI_API_KEY,
    SEARCH_ENGINES,
)
from history_manager import HistoryManager
from web_agent import WebAgent


class WebAgentGUI:
    def __init__(self, root: tk.Tk):
        self.root = root

        self.root.title(
            "عامل هوشمند اینترنت"
        )
        self.root.geometry("1150x800")
        self.root.minsize(900, 650)

        self.history_manager = HistoryManager(
            HISTORY_FILE
        )

        self.message_queue: queue.Queue = queue.Queue()

        self.worker_thread: threading.Thread | None = None
        self.search_running = False
        self.search_started_at: float | None = None
        self.timer_after_id: str | None = None
        self.queue_after_id: str | None = None

        self.engine_var = tk.StringVar(
            value="DuckDuckGo"
        )
        self.show_browser_var = tk.BooleanVar(
            value=True
        )
        self.status_var = tk.StringVar(
            value="آماده"
        )
        self.elapsed_var = tk.StringVar(
            value="زمان اجرا: 00:00.000"
        )

        self._configure_style()
        self._create_widgets()
        self._load_history_tree()

        self.queue_after_id = self.root.after(
            100,
            self._process_message_queue,
        )

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self._on_close,
        )

    def _configure_style(self) -> None:
        style = ttk.Style()

        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "Title.TLabel",
            font=("Tahoma", 16, "bold"),
        )

        style.configure(
            "Section.TLabelframe.Label",
            font=("Tahoma", 10, "bold"),
        )

        style.configure(
            "Search.TButton",
            font=("Tahoma", 10, "bold"),
            padding=(15, 8),
        )

        style.configure(
            "Treeview",
            rowheight=28,
            font=("Tahoma", 9),
        )

        style.configure(
            "Treeview.Heading",
            font=("Tahoma", 9, "bold"),
        )

    def _create_widgets(self) -> None:
        main_frame = ttk.Frame(
            self.root,
            padding=12,
        )
        main_frame.pack(
            fill=tk.BOTH,
            expand=True,
        )

        ttk.Label(
            main_frame,
            text="عامل هوشمند اینترنت",
            style="Title.TLabel",
            anchor=tk.CENTER,
        ).pack(
            fill=tk.X,
            pady=(0, 10),
        )

        self._create_settings_section(main_frame)
        self._create_input_section(main_frame)
        self._create_action_section(main_frame)
        self._create_result_and_history(main_frame)
        self._create_status_section(main_frame)

    def _create_settings_section(
        self,
        parent: ttk.Frame,
    ) -> None:
        frame = ttk.LabelFrame(
            parent,
            text="تنظیمات جستجو",
            padding=10,
            style="Section.TLabelframe",
        )
        frame.pack(
            fill=tk.X,
            pady=(0, 10),
        )

        frame.columnconfigure(1, weight=1)

        ttk.Label(
            frame,
            text="موتور جستجو:",
        ).grid(
            row=0,
            column=0,
            padx=(8, 5),
            pady=5,
            sticky="e",
        )

        self.engine_combo = ttk.Combobox(
            frame,
            textvariable=self.engine_var,
            values=list(SEARCH_ENGINES),
            state="readonly",
            width=20,
        )
        self.engine_combo.grid(
            row=0,
            column=1,
            padx=5,
            pady=5,
            sticky="w",
        )

        self.browser_check = ttk.Checkbutton(
            frame,
            text="صفحه مرورگر نمایش داده شود",
            variable=self.show_browser_var,
        )
        self.browser_check.grid(
            row=0,
            column=2,
            padx=20,
            pady=5,
            sticky="w",
        )

        ttk.Label(
            frame,
            text=f"مدل: {MODEL}",
        ).grid(
            row=0,
            column=3,
            padx=10,
            pady=5,
            sticky="e",
        )

    def _create_input_section(
        self,
        parent: ttk.Frame,
    ) -> None:
        frame = ttk.LabelFrame(
            parent,
            text="دنبال چه هستی؟",
            padding=8,
            style="Section.TLabelframe",
        )
        frame.pack(
            fill=tk.X,
            pady=(0, 10),
        )

        self.instruction_text = ScrolledText(
            frame,
            height=5,
            wrap=tk.WORD,
            font=("Tahoma", 10),
            undo=True,
        )
        self.instruction_text.pack(
            fill=tk.X,
            expand=True,
        )

        self.instruction_text.bind(
            "<Control-Return>",
            self._on_control_enter,
        )

        self.instruction_text.focus_set()

    def _create_action_section(
        self,
        parent: ttk.Frame,
    ) -> None:
        frame = ttk.Frame(parent)
        frame.pack(
            fill=tk.X,
            pady=(0, 10),
        )

        self.search_button = ttk.Button(
            frame,
            text="شروع جستجو",
            command=self.start_search,
            style="Search.TButton",
        )
        self.search_button.pack(
            side=tk.RIGHT,
            padx=5,
        )

        ttk.Button(
            frame,
            text="پاک کردن ورودی",
            command=self._clear_input,
        ).pack(
            side=tk.RIGHT,
            padx=5,
        )

        ttk.Button(
            frame,
            text="ذخیره نتیجه در فایل",
            command=self._save_result_to_file,
        ).pack(
            side=tk.RIGHT,
            padx=5,
        )

        self.progress_bar = ttk.Progressbar(
            frame,
            mode="indeterminate",
            length=220,
        )
        self.progress_bar.pack(
            side=tk.LEFT,
            padx=5,
        )

        ttk.Label(
            frame,
            textvariable=self.elapsed_var,
        ).pack(
            side=tk.LEFT,
            padx=10,
        )

    def _create_result_and_history(
        self,
        parent: ttk.Frame,
    ) -> None:
        paned_window = ttk.Panedwindow(
            parent,
            orient=tk.VERTICAL,
        )
        paned_window.pack(
            fill=tk.BOTH,
            expand=True,
        )

        result_frame = ttk.LabelFrame(
            paned_window,
            text="نتیجه",
            padding=8,
            style="Section.TLabelframe",
        )

        self.result_text = ScrolledText(
            result_frame,
            height=12,
            wrap=tk.WORD,
            font=("Tahoma", 10),
            state=tk.DISABLED,
        )
        self.result_text.pack(
            fill=tk.BOTH,
            expand=True,
        )

        history_frame = ttk.LabelFrame(
            paned_window,
            text="سابقه جستجوها",
            padding=8,
            style="Section.TLabelframe",
        )

        self._create_history_toolbar(history_frame)
        self._create_history_tree(history_frame)

        paned_window.add(
            result_frame,
            weight=3,
        )
        paned_window.add(
            history_frame,
            weight=2,
        )

    def _create_history_toolbar(
        self,
        parent: ttk.LabelFrame,
    ) -> None:
        toolbar = ttk.Frame(parent)
        toolbar.pack(
            fill=tk.X,
            pady=(0, 6),
        )

        ttk.Button(
            toolbar,
            text="نمایش نتیجه انتخاب شده",
            command=self._show_selected_history,
        ).pack(
            side=tk.RIGHT,
            padx=4,
        )

        ttk.Button(
            toolbar,
            text="حذف انتخاب شده",
            command=self._delete_selected_history,
        ).pack(
            side=tk.RIGHT,
            padx=4,
        )

        ttk.Button(
            toolbar,
            text="پاک کردن کل سابقه",
            command=self._clear_all_history,
        ).pack(
            side=tk.RIGHT,
            padx=4,
        )

    def _create_history_tree(
        self,
        parent: ttk.LabelFrame,
    ) -> None:
        container = ttk.Frame(parent)
        container.pack(
            fill=tk.BOTH,
            expand=True,
        )

        columns = (
            "date",
            "instruction",
            "engine",
            "elapsed",
            "status",
        )

        self.history_tree = ttk.Treeview(
            container,
            columns=columns,
            show="headings",
            selectmode="browse",
        )

        headings = {
            "date": "تاریخ و زمان",
            "instruction": "درخواست",
            "engine": "موتور",
            "elapsed": "زمان اجرا",
            "status": "وضعیت",
        }

        for name, title in headings.items():
            self.history_tree.heading(
                name,
                text=title,
            )

        self.history_tree.column(
            "date",
            width=145,
            minwidth=120,
            anchor=tk.CENTER,
        )
        self.history_tree.column(
            "instruction",
            width=500,
            minwidth=250,
            anchor=tk.W,
        )
        self.history_tree.column(
            "engine",
            width=110,
            minwidth=90,
            anchor=tk.CENTER,
        )
        self.history_tree.column(
            "elapsed",
            width=100,
            minwidth=80,
            anchor=tk.CENTER,
        )
        self.history_tree.column(
            "status",
            width=90,
            minwidth=70,
            anchor=tk.CENTER,
        )

        scrollbar = ttk.Scrollbar(
            container,
            orient=tk.VERTICAL,
            command=self.history_tree.yview,
        )

        self.history_tree.configure(
            yscrollcommand=scrollbar.set
        )

        self.history_tree.pack(
            side=tk.LEFT,
            fill=tk.BOTH,
            expand=True,
        )

        scrollbar.pack(
            side=tk.RIGHT,
            fill=tk.Y,
        )

        self.history_tree.bind(
            "<Double-1>",
            lambda _event: self._show_selected_history(),
        )

    def _create_status_section(
        self,
        parent: ttk.Frame,
    ) -> None:
        frame = ttk.Frame(parent)
        frame.pack(
            fill=tk.X,
            pady=(8, 0),
        )

        ttk.Separator(
            frame,
            orient=tk.HORIZONTAL,
        ).pack(
            fill=tk.X,
            pady=(0, 5),
        )

        ttk.Label(
            frame,
            textvariable=self.status_var,
            anchor=tk.W,
        ).pack(fill=tk.X)

    def _on_control_enter(
        self,
        _event: tk.Event,
    ) -> str:
        self.start_search()
        return "break"

    def _set_result(self, text: str) -> None:
        self.result_text.configure(
            state=tk.NORMAL
        )
        self.result_text.delete(
            "1.0",
            tk.END,
        )
        self.result_text.insert(
            "1.0",
            text,
        )
        self.result_text.configure(
            state=tk.DISABLED
        )
        self.result_text.see("1.0")

    def _get_result(self) -> str:
        return self.result_text.get(
            "1.0",
            tk.END,
        ).strip()

    def start_search(self) -> None:
        if self.search_running:
            messagebox.showwarning(
                "جستجو در حال اجراست",
                "لطفا تا پایان جستجوی فعلی صبر کنید.",
            )
            return

        instruction = self.instruction_text.get(
            "1.0",
            tk.END,
        ).strip()

        if not instruction:
            messagebox.showwarning(
                "ورودی خالی",
                "لطفا مشخص کنید عامل چه کاری انجام دهد.",
            )
            self.instruction_text.focus_set()
            return

        if not OPENAI_API_KEY:
            messagebox.showerror(
                "کلید API تنظیم نشده",
                "متغیر OPENAI_API_KEY تنظیم نشده است.\n\n"
                "یک فایل .env کنار برنامه بسازید.",
            )
            return

        if not BASE_URL or BASE_URL == "YOUR_BASE_URL":
            messagebox.showerror(
                "آدرس API نامعتبر",
                "مقدار OPENAI_BASE_URL را در فایل .env "
                "به درستی تنظیم کنید.",
            )
            return

        engine = self.engine_var.get()
        browser_visible = self.show_browser_var.get()

        self.search_running = True
        self.search_started_at = time.perf_counter()

        self._set_running_state(True)
        self._set_result(
            "عامل در حال انجام درخواست است...\n"
            "لطفا تا پایان عملیات صبر کنید."
        )

        self.status_var.set(
            "در حال شروع جستجو..."
        )
        self.elapsed_var.set(
            "زمان اجرا: 00:00.000"
        )

        self._update_timer()

        self.worker_thread = threading.Thread(
            target=self._search_worker,
            args=(
                instruction,
                engine,
                browser_visible,
            ),
            daemon=True,
            name="WebAgentWorker",
        )

        self.worker_thread.start()

    def _search_worker(
        self,
        instruction: str,
        engine: str,
        browser_visible: bool,
    ) -> None:
        started_at = time.perf_counter()
        agent: WebAgent | None = None

        try:
            def status_callback(message: str) -> None:
                self.message_queue.put(
                    {
                        "type": "status",
                        "message": message,
                    }
                )

            agent = WebAgent(
                headless=not browser_visible,
                search_engine=engine,
                status_callback=status_callback,
            )

            result = agent.run_task(instruction)
            elapsed = time.perf_counter() - started_at

            self.message_queue.put(
                {
                    "type": "finished",
                    "instruction": instruction,
                    "result": result,
                    "engine": engine,
                    "browser_visible": browser_visible,
                    "elapsed": elapsed,
                    "success": True,
                }
            )

        except Exception as error:
            elapsed = time.perf_counter() - started_at

            error_result = (
                "اجرای جستجو با خطا مواجه شد.\n\n"
                f"نوع خطا: {type(error).__name__}\n"
                f"شرح خطا: {error}"
            )

            self.message_queue.put(
                {
                    "type": "finished",
                    "instruction": instruction,
                    "result": error_result,
                    "engine": engine,
                    "browser_visible": browser_visible,
                    "elapsed": elapsed,
                    "success": False,
                }
            )

        finally:
            if agent is not None:
                agent.close()

    def _process_message_queue(self) -> None:
        if not self.root.winfo_exists():
            return

        try:
            while True:
                message = self.message_queue.get_nowait()
                message_type = message.get("type")

                if message_type == "status":
                    self.status_var.set(
                        message.get("message", "")
                    )

                elif message_type == "finished":
                    self._handle_search_finished(message)

        except queue.Empty:
            pass

        try:
            self.queue_after_id = self.root.after(
                100,
                self._process_message_queue,
            )
        except tk.TclError:
            self.queue_after_id = None

    def _handle_search_finished(
        self,
        message: dict[str, Any],
    ) -> None:
        self.search_running = False

        if self.timer_after_id is not None:
            try:
                self.root.after_cancel(
                    self.timer_after_id
                )
            except tk.TclError:
                pass

            self.timer_after_id = None

        elapsed = float(
            message.get("elapsed", 0.0)
        )
        success = bool(
            message.get("success", False)
        )
        result = str(
            message.get("result", "")
        )

        self.elapsed_var.set(
            f"زمان اجرا: "
            f"{self._format_elapsed(elapsed)}"
        )

        self._set_result(result)
        self._set_running_state(False)

        if success:
            self.status_var.set(
                "جستجو با موفقیت در "
                f"{elapsed:.3f} ثانیه تمام شد."
            )
        else:
            self.status_var.set(
                "جستجو پس از "
                f"{elapsed:.3f} ثانیه با خطا تمام شد."
            )

        try:
            self.history_manager.add(
                instruction=str(
                    message.get("instruction", "")
                ),
                result=result,
                engine=str(
                    message.get(
                        "engine",
                        "DuckDuckGo",
                    )
                ),
                browser_visible=bool(
                    message.get(
                        "browser_visible",
                        False,
                    )
                ),
                elapsed_seconds=elapsed,
                success=success,
            )

            self._load_history_tree()

        except OSError as error:
            messagebox.showwarning(
                "خطا در ذخیره سابقه",
                "نتیجه نمایش داده شد، اما ذخیره "
                f"سابقه ممکن نشد:\n{error}",
            )

        if not success:
            messagebox.showerror(
                "خطا در جستجو",
                result,
            )

    def _update_timer(self) -> None:
        if (
            not self.search_running
            or self.search_started_at is None
        ):
            return

        elapsed = (
            time.perf_counter()
            - self.search_started_at
        )

        self.elapsed_var.set(
            f"زمان اجرا: "
            f"{self._format_elapsed(elapsed)}"
        )

        self.timer_after_id = self.root.after(
            50,
            self._update_timer,
        )

    @staticmethod
    def _format_elapsed(seconds: float) -> str:
        total_milliseconds = int(seconds * 1000)

        minutes = total_milliseconds // 60000
        remaining = total_milliseconds % 60000
        whole_seconds = remaining // 1000
        milliseconds = remaining % 1000

        return (
            f"{minutes:02d}:"
            f"{whole_seconds:02d}."
            f"{milliseconds:03d}"
        )

    def _set_running_state(
        self,
        running: bool,
    ) -> None:
        if running:
            self.search_button.configure(
                state=tk.DISABLED,
                text="در حال جستجو...",
            )
            self.engine_combo.configure(
                state=tk.DISABLED
            )
            self.browser_check.configure(
                state=tk.DISABLED
            )
            self.progress_bar.start(12)

        else:
            self.search_button.configure(
                state=tk.NORMAL,
                text="شروع جستجو",
            )
            self.engine_combo.configure(
                state="readonly"
            )
            self.browser_check.configure(
                state=tk.NORMAL
            )
            self.progress_bar.stop()

    def _load_history_tree(self) -> None:
        for row in self.history_tree.get_children():
            self.history_tree.delete(row)

        for item in self.history_manager.items:
            instruction = str(
                item.get("instruction", "")
            ).replace("\n", " ")

            if len(instruction) > 100:
                instruction = instruction[:97] + "..."

            elapsed = float(
                item.get("elapsed_seconds", 0.0)
            )
            success = bool(
                item.get("success", False)
            )

            item_id = str(
                item.get("id", "")
            )

            if not item_id:
                continue

            self.history_tree.insert(
                "",
                tk.END,
                iid=item_id,
                values=(
                    item.get("date", ""),
                    instruction,
                    item.get("engine", ""),
                    f"{elapsed:.3f} ثانیه",
                    "موفق" if success else "خطا",
                ),
            )

    def _get_selected_history_id(
        self,
    ) -> str | None:
        selection = self.history_tree.selection()

        if not selection:
            return None

        return selection[0]

    def _show_selected_history(self) -> None:
        item_id = self._get_selected_history_id()

        if item_id is None:
            messagebox.showinfo(
                "انتخاب سابقه",
                "ابتدا یکی از جستجوهای سابقه "
                "را انتخاب کنید.",
            )
            return

        item = self.history_manager.get_by_id(
            item_id
        )

        if item is None:
            messagebox.showerror(
                "خطا",
                "رکورد انتخاب شده در فایل "
                "سابقه پیدا نشد.",
            )
            return

        self.instruction_text.delete(
            "1.0",
            tk.END,
        )
        self.instruction_text.insert(
            "1.0",
            item.get("instruction", ""),
        )

        self._set_result(
            str(item.get("result", ""))
        )

        engine = str(
            item.get(
                "engine",
                "DuckDuckGo",
            )
        )

        if engine in SEARCH_ENGINES:
            self.engine_var.set(engine)

        self.show_browser_var.set(
            bool(
                item.get(
                    "browser_visible",
                    False,
                )
            )
        )

        elapsed = float(
            item.get("elapsed_seconds", 0.0)
        )

        self.elapsed_var.set(
            "زمان اجرای سابقه: "
            f"{self._format_elapsed(elapsed)}"
        )

        self.status_var.set(
            "نتیجه ذخیره شده مربوط به "
            f"{item.get('date', '')} نمایش داده شد."
        )

    def _delete_selected_history(self) -> None:
        item_id = self._get_selected_history_id()

        if item_id is None:
            messagebox.showinfo(
                "انتخاب سابقه",
                "ابتدا یک مورد را از سابقه انتخاب کنید.",
            )
            return

        confirmed = messagebox.askyesno(
            "حذف سابقه",
            "آیا رکورد انتخاب شده حذف شود؟",
        )

        if not confirmed:
            return

        try:
            deleted = (
                self.history_manager.delete_by_id(
                    item_id
                )
            )

            self._load_history_tree()

            if deleted:
                self.status_var.set(
                    "رکورد انتخاب شده حذف شد."
                )
            else:
                self.status_var.set(
                    "رکورد موردنظر پیدا نشد."
                )

        except OSError as error:
            messagebox.showerror(
                "خطا در حذف",
                f"حذف رکورد ممکن نشد:\n{error}",
            )

    def _clear_all_history(self) -> None:
        if not self.history_manager.items:
            messagebox.showinfo(
                "سابقه خالی",
                "سابقه جستجوها خالی است.",
            )
            return

        confirmed = messagebox.askyesno(
            "پاک کردن سابقه",
            "آیا از پاک کردن تمام سابقه "
            "جستجوها مطمئن هستید؟",
        )

        if not confirmed:
            return

        try:
            self.history_manager.clear()
            self._load_history_tree()
            self.status_var.set(
                "تمام سابقه جستجوها پاک شد."
            )

        except OSError as error:
            messagebox.showerror(
                "خطا در پاک کردن سابقه",
                "پاک کردن سابقه ممکن نشد:\n"
                f"{error}",
            )

    def _save_result_to_file(self) -> None:
        result = self._get_result()

        if not result:
            messagebox.showinfo(
                "نتیجه خالی",
                "هنوز نتیجه‌ای برای ذخیره وجود ندارد.",
            )
            return

        default_name = (
            "web_agent_result_"
            + datetime.now().strftime(
                "%Y%m%d_%H%M%S"
            )
            + ".txt"
        )

        file_path = filedialog.asksaveasfilename(
            title="ذخیره نتیجه",
            defaultextension=".txt",
            initialfile=default_name,
            filetypes=[
                ("Text file", "*.txt"),
                ("All files", "*.*"),
            ],
        )

        if not file_path:
            return

        instruction = self.instruction_text.get(
            "1.0",
            tk.END,
        ).strip()

        content = (
            "گزارش نتایج جستجو در اینترنت\n"
            "===================================\n\n"
            f"تاریخ ذخیره: "
            f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"موتور جستجو: {self.engine_var.get()}\n"
            f"{self.elapsed_var.get()}\n\n"
            f"درخواست:\n{instruction}\n\n"
            f"نتیجه:\n{result}\n"
        )

        try:
            with open(
                file_path,
                "w",
                encoding="utf-8",
            ) as file:
                file.write(content)

            self.status_var.set(
                f"نتیجه در فایل ذخیره شد: {file_path}"
            )

            messagebox.showinfo(
                "ذخیره شد",
                "نتیجه با موفقیت ذخیره شد.",
            )

        except OSError as error:
            messagebox.showerror(
                "خطا در ذخیره فایل",
                f"ذخیره نتیجه ممکن نشد:\n{error}",
            )

    def _clear_input(self) -> None:
        if self.search_running:
            return

        self.instruction_text.delete(
            "1.0",
            tk.END,
        )
        self.instruction_text.focus_set()

    def _on_close(self) -> None:
        if self.search_running:
            confirmed = messagebox.askyesno(
                "خروج از برنامه",
                "جستجو هنوز در حال اجراست.\n"
                "خروج فوری ممکن است باعث باقی ماندن "
                "مرورگر برای چند لحظه شود.\n\n"
                "آیا خارج میشوید؟",
            )

            if not confirmed:
                return

        if self.timer_after_id is not None:
            try:
                self.root.after_cancel(
                    self.timer_after_id
                )
            except tk.TclError:
                pass

        if self.queue_after_id is not None:
            try:
                self.root.after_cancel(
                    self.queue_after_id
                )
            except tk.TclError:
                pass

        self.root.destroy()
