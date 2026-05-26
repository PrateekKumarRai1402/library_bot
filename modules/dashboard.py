"""
modules/dashboard.py
=====================
Tkinter administrative dashboard for Library Bot (P07).

Layout
------
  Left panel  — Stats cards + action buttons
  Centre panel — Live camera feed (face auth / barcode scan preview)
  Right panel  — Activity log + tabbed data views (books, loans, users)

The dashboard orchestrates all hardware modules and displays
real-time feedback.
"""

from __future__ import annotations

import logging
import queue
import threading
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, simpledialog, ttk
from typing import Optional

from modules.database import DatabaseManager
from modules.transaction_manager import TransactionManager

logger = logging.getLogger("LibraryBot.Dashboard")

# ── Colour palette ────────────────────────────────────────────────────────
BG_DARK = "#0F1117"
BG_MID = "#1A1D27"
BG_CARD = "#242736"
ACCENT = "#4F8EF7"
ACCENT2 = "#38D9A9"
ACCENT3 = "#FF6B6B"
ACCENT4 = "#FFD93D"
TEXT_PRI = "#E8EAF6"
TEXT_SEC = "#8892B0"
FONT_MONO = ("Courier New", 10)
FONT_H1 = ("Segoe UI", 22, "bold")
FONT_H2 = ("Segoe UI", 13, "bold")
FONT_BODY = ("Segoe UI", 11)
FONT_SMALL = ("Segoe UI", 9)
FONT_BTN = ("Segoe UI", 10, "bold")


class LibraryBotDashboard:
    """Main Tkinter application window."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.tm = TransactionManager(db)
        self._current_user: Optional[str] = None
        self._camera_stop = threading.Event()
        self._ui_queue: queue.Queue = queue.Queue()

        # Lazy-loaded hardware modules
        self._auth_module = None
        self._scanner_module = None
        self._voice_module = None
        self._tts = None

        self._build_root()
        self._build_layout()
        self._refresh_stats()
        self._refresh_tables()

    # ------------------------------------------------------------------
    # Root window
    # ------------------------------------------------------------------

    def _build_root(self) -> None:
        self.root = tk.Tk()
        self.root.title("Library Bot (P07) — Admin Dashboard")
        self.root.geometry("1280x800")
        self.root.minsize(1100, 680)
        self.root.configure(bg=BG_DARK)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        # Process UI queue every 50 ms
        self.root.after(50, self._drain_ui_queue)

    # ------------------------------------------------------------------
    # Main layout
    # ------------------------------------------------------------------

    def _build_layout(self) -> None:
        # ── Header bar ────────────────────────────────────────────────
        header = tk.Frame(self.root, bg=BG_MID, height=56)
        header.pack(side=tk.TOP, fill=tk.X)
        header.pack_propagate(False)

        tk.Label(
            header,
            text="📚 Library Bot  P07",
            font=FONT_H1,
            bg=BG_MID,
            fg=ACCENT,
        ).pack(side=tk.LEFT, padx=20, pady=8)

        self._user_label = tk.Label(
            header,
            text="Not logged in",
            font=FONT_BODY,
            bg=BG_MID,
            fg=TEXT_SEC,
        )
        self._user_label.pack(side=tk.RIGHT, padx=20)

        tk.Label(
            header, text="●", font=("Segoe UI", 14), bg=BG_MID, fg=ACCENT2
        ).pack(side=tk.RIGHT, padx=4)

        # ── Main body (3 columns) ─────────────────────────────────────
        body = tk.Frame(self.root, bg=BG_DARK)
        body.pack(fill=tk.BOTH, expand=True, padx=0, pady=0)

        self._build_left_panel(body)
        self._build_centre_panel(body)
        self._build_right_panel(body)

    # ------------------------------------------------------------------
    # Left panel — stat cards + action buttons
    # ------------------------------------------------------------------

    def _build_left_panel(self, parent: tk.Frame) -> None:
        left = tk.Frame(parent, bg=BG_DARK, width=260)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(12, 6), pady=12)
        left.pack_propagate(False)

        # Section title
        tk.Label(left, text="SYSTEM STATS", font=FONT_SMALL, bg=BG_DARK, fg=TEXT_SEC).pack(
            anchor="w", pady=(4, 6)
        )

        # Stat cards
        self._stat_vars: dict[str, tk.StringVar] = {}
        stats_def = [
            ("total_books", "Total Books", ACCENT),
            ("available", "Available", ACCENT2),
            ("checked_out", "Checked Out", ACCENT4),
            ("active_loans", "Active Loans", ACCENT),
            ("overdue", "Overdue", ACCENT3),
            ("total_fines_collected", "Fines (₹)", ACCENT3),
        ]
        for key, label, colour in stats_def:
            var = tk.StringVar(value="—")
            self._stat_vars[key] = var
            self._stat_card(left, label, var, colour)

        # Divider
        tk.Frame(left, bg=BG_CARD, height=1).pack(fill=tk.X, pady=12)

        # Action buttons
        tk.Label(left, text="ACTIONS", font=FONT_SMALL, bg=BG_DARK, fg=TEXT_SEC).pack(
            anchor="w", pady=(0, 6)
        )
        actions = [
            ("🔒  Face Login", ACCENT, self._action_face_login),
            ("📷  Scan ISBN", ACCENT2, self._action_scan_isbn),
            ("🎙  Voice Command", ACCENT4, self._action_voice_command),
            ("📖  Issue Book", ACCENT, self._action_issue_book),
            ("↩  Return Book", ACCENT2, self._action_return_book),
            ("👤  Add User", TEXT_SEC, self._action_add_user),
            ("📚  Add Book", TEXT_SEC, self._action_add_book),
            ("🔄  Refresh", TEXT_SEC, self._refresh_all),
        ]
        for text, colour, cmd in actions:
            btn = tk.Button(
                left,
                text=text,
                font=FONT_BTN,
                bg=BG_CARD,
                fg=colour,
                activebackground=ACCENT,
                activeforeground="#fff",
                relief=tk.FLAT,
                bd=0,
                cursor="hand2",
                pady=8,
                command=cmd,
            )
            btn.pack(fill=tk.X, pady=3)

    def _stat_card(self, parent, label: str, var: tk.StringVar, colour: str) -> None:
        card = tk.Frame(parent, bg=BG_CARD, pady=8, padx=12)
        card.pack(fill=tk.X, pady=3)
        tk.Label(card, text=label, font=FONT_SMALL, bg=BG_CARD, fg=TEXT_SEC).pack(anchor="w")
        tk.Label(card, textvariable=var, font=("Segoe UI", 18, "bold"), bg=BG_CARD, fg=colour).pack(
            anchor="w"
        )

    # ------------------------------------------------------------------
    # Centre panel — camera preview
    # ------------------------------------------------------------------

    def _build_centre_panel(self, parent: tk.Frame) -> None:
        centre = tk.Frame(parent, bg=BG_DARK)
        centre.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=6, pady=12)

        tk.Label(
            centre, text="CAMERA PREVIEW", font=FONT_SMALL, bg=BG_DARK, fg=TEXT_SEC
        ).pack(anchor="w", pady=(4, 6))

        # Camera canvas
        self._cam_canvas = tk.Canvas(
            centre, bg="#000", width=480, height=360, highlightthickness=1,
            highlightbackground=BG_CARD
        )
        self._cam_canvas.pack(pady=(0, 8))

        self._cam_status = tk.StringVar(value="Camera idle — awaiting action")
        tk.Label(
            centre,
            textvariable=self._cam_status,
            font=FONT_SMALL,
            bg=BG_DARK,
            fg=TEXT_SEC,
        ).pack()

        # Last scanned ISBN label
        tk.Frame(centre, bg=BG_CARD, height=1).pack(fill=tk.X, pady=10)
        tk.Label(centre, text="LAST SCANNED ISBN", font=FONT_SMALL, bg=BG_DARK, fg=TEXT_SEC).pack(
            anchor="w"
        )
        self._isbn_var = tk.StringVar(value="—")
        tk.Label(
            centre,
            textvariable=self._isbn_var,
            font=("Courier New", 14, "bold"),
            bg=BG_DARK,
            fg=ACCENT2,
        ).pack(anchor="w", pady=4)

    # ------------------------------------------------------------------
    # Right panel — activity log + data tabs
    # ------------------------------------------------------------------

    def _build_right_panel(self, parent: tk.Frame) -> None:
        right = tk.Frame(parent, bg=BG_DARK, width=440)
        right.pack(side=tk.RIGHT, fill=tk.BOTH, padx=(6, 12), pady=12)
        right.pack_propagate(False)

        # Activity log
        tk.Label(right, text="ACTIVITY LOG", font=FONT_SMALL, bg=BG_DARK, fg=TEXT_SEC).pack(
            anchor="w", pady=(4, 4)
        )
        log_frame = tk.Frame(right, bg=BG_CARD)
        log_frame.pack(fill=tk.X)

        self._log_text = tk.Text(
            log_frame,
            height=10,
            bg=BG_CARD,
            fg=TEXT_PRI,
            font=FONT_MONO,
            relief=tk.FLAT,
            state=tk.DISABLED,
            wrap=tk.WORD,
            insertbackground=ACCENT,
        )
        log_scroll = ttk.Scrollbar(log_frame, command=self._log_text.yview)
        self._log_text.configure(yscrollcommand=log_scroll.set)
        log_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self._log_text.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        # Tag colours
        self._log_text.tag_config("info", foreground=TEXT_PRI)
        self._log_text.tag_config("success", foreground=ACCENT2)
        self._log_text.tag_config("warning", foreground=ACCENT4)
        self._log_text.tag_config("error", foreground=ACCENT3)
        self._log_text.tag_config("system", foreground=ACCENT)

        # Data tables (tabs)
        tk.Frame(right, bg=BG_CARD, height=1).pack(fill=tk.X, pady=8)
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TNotebook", background=BG_DARK, borderwidth=0)
        style.configure("TNotebook.Tab", background=BG_CARD, foreground=TEXT_SEC,
                        padding=[10, 4])
        style.map("TNotebook.Tab", background=[("selected", ACCENT)],
                  foreground=[("selected", "#fff")])
        style.configure("Treeview", background=BG_MID, foreground=TEXT_PRI,
                        fieldbackground=BG_MID, rowheight=22)
        style.configure("Treeview.Heading", background=BG_CARD, foreground=ACCENT,
                        font=FONT_SMALL)
        style.map("Treeview", background=[("selected", ACCENT)])

        nb = ttk.Notebook(right)
        nb.pack(fill=tk.BOTH, expand=True)

        self._books_tree = self._build_tree(
            nb, "Books",
            ("Title", "Author", "ISBN", "Genre", "Status"),
            (200, 110, 115, 80, 70),
        )
        self._loans_tree = self._build_tree(
            nb, "Active Loans",
            ("User", "Title", "ISBN", "Due Date"),
            (80, 180, 120, 80),
        )
        self._history_tree = self._build_tree(
            nb, "History",
            ("User", "Title", "Issued", "Returned", "Fine", "State"),
            (70, 140, 80, 80, 50, 65),
        )
        self._users_tree = self._build_tree(
            nb, "Users",
            ("ID", "Name", "Email", "Joined"),
            (30, 100, 160, 80),
        )

        self._log("Library Bot (P07) dashboard ready.", "system")
        self._log("Tip: click 'Face Login' to authenticate a user.", "info")

    def _build_tree(
        self, nb: ttk.Notebook, tab_name: str, cols: tuple, widths: tuple
    ) -> ttk.Treeview:
        frame = tk.Frame(nb, bg=BG_MID)
        nb.add(frame, text=tab_name)

        scroll_y = ttk.Scrollbar(frame, orient=tk.VERTICAL)
        scroll_x = ttk.Scrollbar(frame, orient=tk.HORIZONTAL)

        tree = ttk.Treeview(
            frame,
            columns=cols,
            show="headings",
            yscrollcommand=scroll_y.set,
            xscrollcommand=scroll_x.set,
        )
        scroll_y.config(command=tree.yview)
        scroll_x.config(command=tree.xview)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        scroll_x.pack(side=tk.BOTTOM, fill=tk.X)
        tree.pack(fill=tk.BOTH, expand=True)

        for col, w in zip(cols, widths):
            tree.heading(col, text=col)
            tree.column(col, width=w, minwidth=40)

        return tree

    # ------------------------------------------------------------------
    # Logging helper
    # ------------------------------------------------------------------

    def _log(self, message: str, level: str = "info") -> None:
        """Append *message* to the activity log widget."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        full = f"[{timestamp}] {message}\n"
        self._log_text.configure(state=tk.NORMAL)
        self._log_text.insert(tk.END, full, level)
        self._log_text.see(tk.END)
        self._log_text.configure(state=tk.DISABLED)
        logger.info("[UI] %s", message)

    # ------------------------------------------------------------------
    # UI queue (thread-safe widget updates)
    # ------------------------------------------------------------------

    def _ui_call(self, fn, *args) -> None:
        """Schedule ``fn(*args)`` on the main thread via the queue."""
        self._ui_queue.put((fn, args))

    def _drain_ui_queue(self) -> None:
        while not self._ui_queue.empty():
            fn, args = self._ui_queue.get_nowait()
            try:
                fn(*args)
            except Exception as exc:
                logger.error("UI queue error: %s", exc)
        self.root.after(50, self._drain_ui_queue)

    # ------------------------------------------------------------------
    # Camera preview helper
    # ------------------------------------------------------------------

    def _display_frame(self, frame) -> None:
        """Convert an OpenCV BGR frame and display it on the canvas."""
        try:
            from PIL import Image, ImageTk  # type: ignore
            import cv2  # type: ignore

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(rgb).resize((480, 360))
            photo = ImageTk.PhotoImage(img)
            self._cam_canvas.create_image(0, 0, anchor=tk.NW, image=photo)
            self._cam_canvas.image = photo  # prevent GC
        except Exception:
            pass  # PIL may not be installed; camera preview is optional

    def _frame_callback(self, frame) -> None:
        """Thread-safe camera frame update."""
        self._ui_call(self._display_frame, frame)

    def _clear_camera(self) -> None:
        self._cam_canvas.delete("all")
        self._cam_canvas.create_rectangle(0, 0, 480, 360, fill="#000")

    # ------------------------------------------------------------------
    # Stats & table refresh
    # ------------------------------------------------------------------

    def _refresh_stats(self) -> None:
        stats = self.db.get_stats()
        for key, var in self._stat_vars.items():
            value = stats.get(key, "—")
            if key == "total_fines_collected":
                var.set(f"₹{value:.2f}")
            else:
                var.set(str(value))

    def _refresh_tables(self) -> None:
        self._refresh_books()
        self._refresh_loans()
        self._refresh_history()
        self._refresh_users()

    def _refresh_all(self) -> None:
        self._refresh_stats()
        self._refresh_tables()
        self._log("Data refreshed.", "system")

    def _refresh_books(self) -> None:
        tree = self._books_tree
        tree.delete(*tree.get_children())
        for book in self.db.get_all_books():
            status = "✔ Available" if book["available"] else "✘ Checked Out"
            tree.insert(
                "", tk.END,
                values=(book["title"], book["author"], book["isbn"],
                        book["genre"] or "—", status),
            )

    def _refresh_loans(self) -> None:
        tree = self._loans_tree
        tree.delete(*tree.get_children())
        for loan in self.db.get_active_loans():
            tree.insert(
                "", tk.END,
                values=(loan["name"], loan["title"], loan["isbn"], loan["due_date"]),
            )

    def _refresh_history(self) -> None:
        tree = self._history_tree
        tree.delete(*tree.get_children())
        for tx in self.db.get_all_transactions():
            tree.insert(
                "", tk.END,
                values=(
                    tx["name"], tx["title"],
                    tx["issue_date"], tx["return_date"] or "—",
                    f"₹{tx['fine_amount']:.2f}", tx["status"],
                ),
            )

    def _refresh_users(self) -> None:
        tree = self._users_tree
        tree.delete(*tree.get_children())
        for user in self.db.get_all_users():
            tree.insert(
                "", tk.END,
                values=(user["user_id"], user["name"],
                        user["email"] or "—", user["joined_on"]),
            )

    # ------------------------------------------------------------------
    # Action — Face Login
    # ------------------------------------------------------------------

    def _action_face_login(self) -> None:
        from modules.biometric_auth import FaceAuthenticator
        if self._auth_module is None:
            self._auth_module = FaceAuthenticator()

        self._camera_stop.clear()
        self._cam_status.set("🔒 Face authentication in progress…")
        self._log("Face authentication started.", "system")

        def _success(name: str) -> None:
            self._ui_call(self._on_auth_success, name)

        def _failure() -> None:
            self._ui_call(self._on_auth_failure)

        t = threading.Thread(
            target=self._auth_module.authenticate,
            kwargs=dict(
                on_success=_success,
                on_failure=_failure,
                on_frame=self._frame_callback,
                stop_event=self._camera_stop,
            ),
            daemon=True,
        )
        t.start()

    def _on_auth_success(self, name: str) -> None:
        self._current_user = name
        self._user_label.config(text=f"👤  {name}", fg=ACCENT2)
        self._cam_status.set(f"✔ Logged in as {name}")
        self._log(f"Face ID success — Welcome, {name}!", "success")
        self._speak(f"Welcome, {name}! How can I help you today?")
        self._clear_camera()
        self._refresh_all()

    def _on_auth_failure(self) -> None:
        self._cam_status.set("✘ Face not recognised — try again")
        self._log("Face authentication failed or timed out.", "warning")
        self._speak("Sorry, I couldn't recognise your face. Please try again.")
        self._clear_camera()

    # ------------------------------------------------------------------
    # Action — Scan ISBN
    # ------------------------------------------------------------------

    def _action_scan_isbn(self) -> None:
        from modules.barcode_scanner import BarcodeScanner
        if self._scanner_module is None:
            self._scanner_module = BarcodeScanner()

        self._camera_stop.clear()
        self._cam_status.set("📷 Barcode scanner active — show ISBN to camera")
        self._log("Barcode scanner started.", "system")
        self._speak("Please hold the book's barcode in front of the camera.")

        def _on_result(isbn: Optional[str]) -> None:
            self._ui_call(self._on_isbn_scanned, isbn)

        self._scanner_module.scan_async(
            on_result=_on_result,
            on_frame=self._frame_callback,
            stop_event=self._camera_stop,
        )

    def _on_isbn_scanned(self, isbn: Optional[str]) -> None:
        self._clear_camera()
        if isbn:
            self._isbn_var.set(isbn)
            self._cam_status.set(f"✔ ISBN scanned: {isbn}")
            self._log(f"ISBN scanned: {isbn}", "success")
            book = self.db.get_book_by_isbn(isbn)
            if book:
                info = f"Book found: '{book['title']}' by {book['author']}."
                self._log(info, "info")
                self._speak(info)
            else:
                self._log("ISBN not in catalogue.", "warning")
                self._speak("That ISBN is not in the catalogue.")
        else:
            self._cam_status.set("✘ No barcode found — timed out")
            self._log("Barcode scan timed out or failed.", "warning")

    # ------------------------------------------------------------------
    # Action — Voice Command
    # ------------------------------------------------------------------

    def _action_voice_command(self) -> None:
        from modules.voice_nlp import SpeechListener
        if self._voice_module is None:
            self._voice_module = SpeechListener()
            self._tts = self._voice_module.tts

        self._log("Voice command activated — speak now.", "system")
        self._cam_status.set("🎙 Listening…")
        self._speak("I'm listening. Please say your command.")

        def _listen() -> None:
            text = self._voice_module.listen_once(
                prompt="", timeout=6, phrase_limit=12
            )
            if text:
                intent = self._voice_module.parse_intent(text)
                self._ui_call(self._handle_intent, intent, text)
            else:
                self._ui_call(self._log, "No speech detected.", "warning")
                self._ui_call(self._cam_status.set, "Voice command — no input detected")

        threading.Thread(target=_listen, daemon=True).start()

    def _handle_intent(self, intent, raw: str) -> None:
        self._log(f"Heard: \"{raw}\"", "info")
        self._log(f"Intent: {intent.name}", "system")
        self._cam_status.set(f"Intent: {intent.name}")

        if intent.name == "SEARCH_BOOK":
            query = intent.params.get("query", raw)
            result = self.tm.search_books(query)
            self._log(result, "info")
            self._speak(result)

        elif intent.name == "ISSUE_BOOK":
            if not self._current_user:
                self._log("Please face-login before issuing a book.", "warning")
                self._speak("Please authenticate first. Press Face Login.")
                return
            isbn = self._isbn_var.get()
            if isbn == "—":
                self._log("Scan a barcode first, then say 'issue this book'.", "warning")
                self._speak("Please scan the book's barcode first.")
                return
            result = self.tm.issue_book_by_isbn(self._current_user, isbn)
            self._log(result, "success")
            self._speak(result)
            self._refresh_all()

        elif intent.name == "RETURN_BOOK":
            if not self._current_user:
                self._log("Please face-login before returning a book.", "warning")
                self._speak("Please authenticate first.")
                return
            isbn = self._isbn_var.get()
            if isbn == "—":
                self._log("Scan the book's barcode first, then say 'return this book'.", "warning")
                self._speak("Please scan the barcode first.")
                return
            result = self.tm.return_book_by_isbn(self._current_user, isbn)
            self._log(result, "success")
            self._speak(result)
            self._refresh_all()

        elif intent.name == "CHECK_STATUS":
            if not self._current_user:
                self._speak("Please authenticate first.")
                return
            result = self.tm.get_user_status(self._current_user)
            self._log(result, "info")
            self._speak(result)

        elif intent.name == "HELP":
            help_text = (
                "Available commands: Search for a book, Issue this book, "
                "Return this book, What books do I have, or Quit."
            )
            self._log(help_text, "info")
            self._speak(help_text)

        elif intent.name == "QUIT":
            self._speak("Goodbye!")
            self.root.after(1500, self._on_close)

        else:
            msg = f"Sorry, I didn't understand: '{raw}'"
            self._log(msg, "warning")
            self._speak(msg)

    # ------------------------------------------------------------------
    # Action — Manual Issue (dialog)
    # ------------------------------------------------------------------

    def _action_issue_book(self) -> None:
        if not self._current_user:
            messagebox.showwarning("Not Logged In", "Please face-authenticate first.")
            return
        isbn = self._isbn_var.get()
        if isbn == "—":
            isbn = simpledialog.askstring("Issue Book", "Enter ISBN:")
            if not isbn:
                return
        result = self.tm.issue_book_by_isbn(self._current_user, isbn)
        self._log(result, "success" if "issued" in result.lower() else "warning")
        self._speak(result)
        self._refresh_all()

    # ------------------------------------------------------------------
    # Action — Manual Return (dialog)
    # ------------------------------------------------------------------

    def _action_return_book(self) -> None:
        if not self._current_user:
            messagebox.showwarning("Not Logged In", "Please face-authenticate first.")
            return
        isbn = self._isbn_var.get()
        if isbn == "—":
            isbn = simpledialog.askstring("Return Book", "Enter ISBN:")
            if not isbn:
                return
        result = self.tm.return_book_by_isbn(self._current_user, isbn)
        self._log(result, "success" if "returned" in result.lower() else "warning")
        self._speak(result)
        self._refresh_all()

    # ------------------------------------------------------------------
    # Action — Add User
    # ------------------------------------------------------------------

    def _action_add_user(self) -> None:
        name = simpledialog.askstring("Add User", "Enter user's full name:")
        if not name:
            return
        email = simpledialog.askstring("Add User", f"Enter email for {name} (optional):")
        uid = self.db.add_user(name, email=email or "")
        self._log(f"User '{name}' added (ID={uid}).", "success")
        self._refresh_users()
        self._refresh_stats()

    # ------------------------------------------------------------------
    # Action — Add Book
    # ------------------------------------------------------------------

    def _action_add_book(self) -> None:
        isbn = simpledialog.askstring("Add Book", "Enter ISBN:")
        if not isbn:
            return
        title = simpledialog.askstring("Add Book", "Enter title:")
        if not title:
            return
        author = simpledialog.askstring("Add Book", "Enter author:")
        genre = simpledialog.askstring("Add Book", "Enter genre (optional):")
        bid = self.db.add_book(isbn, title, author or "", genre or "")
        self._log(f"Book '{title}' added (ID={bid}).", "success")
        self._refresh_books()
        self._refresh_stats()

    # ------------------------------------------------------------------
    # TTS wrapper (lazy-loaded)
    # ------------------------------------------------------------------

    def _speak(self, text: str) -> None:
        if self._tts is None:
            from modules.voice_nlp import TextToSpeech
            self._tts = TextToSpeech()
        self._tts.speak_async(text)

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def _on_close(self) -> None:
        logger.info("Dashboard closing — releasing resources.")
        self._camera_stop.set()
        self.root.destroy()

    def run(self) -> None:
        """Enter the Tkinter main loop."""
        self.root.mainloop()
