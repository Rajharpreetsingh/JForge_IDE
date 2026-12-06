"""
J_Forge IDE - a simple Java IDE built with CustomTkinter.
Author: Rajharpreet Singh (Amity University Noida, MCA)

Optional files placed next to this script:
    Java.ico  - window icon (Windows only)
    lo.png    - logo on the welcome screen
"""

import os
import re
import shlex
import shutil
import platform
import subprocess
import webbrowser
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox
from tkinter.filedialog import asksaveasfilename, askopenfilename

import customtkinter as ctk
from PIL import Image

# --------------------------------------------------------------------------- #
# Constants
# --------------------------------------------------------------------------- #
APP_NAME = "J_Forge_Studio"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SYSTEM = platform.system()

if SYSTEM == "Windows":
    FONT_FAMILY = "Consolas"
elif SYSTEM == "Darwin":
    FONT_FAMILY = "Menlo"
else:
    FONT_FAMILY = "DejaVu Sans Mono"

BG_EDITOR = "#282C34"
BG_CONSOLE = "#21252B"
BORDER = "#4F575F"

ORANGE = "#CC7832"
GREEN = "#6A8759"
PURPLE = "#9876AA"
GREY = "#808080"
BLUE = "#6897BB"

KEYWORDS = set("""
    if else switch case default for while do break continue return
    try catch finally throw throws
    class interface enum extends implements new package import instanceof assert
    public private protected static final abstract synchronized volatile
    transient native strictfp
""".split())
LITERALS = {"true", "false", "null"}
PURPLE_WORDS = set("""
    this super int long float double char byte short boolean void
""".split())

# Tokenizer: comments | strings | chars | numbers | identifiers (one pass)
TOKEN_RE = re.compile(
    r"//[^\n]*"                      # line comment
    r"|/\*.*?(?:\*/|\Z)"             # block comment
    r'|"(?:\\.|[^"\\\n])*"?'         # string
    r"|'(?:\\.|[^'\\\n])*'?"         # char
    r"|\b\d+(?:\.\d+)?\b"            # number
    r"|\b[A-Za-z_]\w*\b",            # word
    re.S,
)

WORD_TAG = {}
WORD_TAG.update({w: "keyword" for w in KEYWORDS})
WORD_TAG.update({w: "literal" for w in LITERALS})
WORD_TAG.update({w: "special" for w in PURPLE_WORDS})

TAG_COLORS = {
    "keyword": ORANGE,
    "literal": GREEN,
    "special": PURPLE,
    "string": GREEN,
    "comment": GREY,
    "number": BLUE,
}

MIN_FONT, MAX_FONT = 6, 48


class JForgeIDE:
    def __init__(self):
        ctk.set_appearance_mode("dark")
        self.root = ctk.CTk()
        self.root.geometry("1080x700")
        self.root.minsize(800, 600)
        self.root.title("Welcome To J_Forge IDE")
        self._set_icon()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.file_path = ""
        self.font_size = 12
        self.terminal_visible = True
        self.ide_built = False
        self.line_count = 0
        self._highlight_job = None

        self.build_welcome()

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def _set_icon(self):
        ico = os.path.join(BASE_DIR, "Java.ico")
        if SYSTEM == "Windows" and os.path.exists(ico):
            try:
                self.root.iconbitmap(ico)
            except tk.TclError:
                pass

    def _font(self):
        return (FONT_FAMILY, self.font_size)

    def log(self, message):
        self.console.configure(state="normal")
        self.console.insert("end", message.rstrip("\n") + "\n")
        self.console.see("end")
        self.console.configure(state="disabled")

    def set_title(self):
        if self.file_path:
            self.root.title(f"{APP_NAME} - {self.file_path}")
        else:
            self.root.title(APP_NAME)

    # ------------------------------------------------------------------ #
    # Welcome screen
    # ------------------------------------------------------------------ #
    def build_welcome(self):
        self.welcome = ctk.CTkFrame(self.root, fg_color="#383838")
        self.welcome.pack(fill="both", expand=True)

        logo_path = os.path.join(BASE_DIR, "lo.png")
        if os.path.exists(logo_path):
            try:
                img = Image.open(logo_path)
                self.logo = ctk.CTkImage(light_image=img, dark_image=img, size=(200, 150))
                ctk.CTkLabel(self.welcome, image=self.logo, text="").pack(pady=(20, 0))
            except Exception:
                pass

        ctk.CTkLabel(self.welcome, text="J_FORGE IDE", font=("Lucida Sans", 40)).pack(pady=(20, 0))
        ctk.CTkLabel(self.welcome, text="Version:0.9", font=("Lucida Sans", 20)).pack(pady=(0, 30))

        for text, cmd in (
            ("Start New Project", self.start),
            ("Clone Repository", lambda: webbrowser.open("https://www.github.com")),
            ("About", self.about),
        ):
            ctk.CTkButton(
                self.welcome, height=50, width=400, text=text,
                font=("Lucida Sans", 15), command=cmd,
            ).pack(pady=12)

    def start(self):
        self.welcome.destroy()
        self.root.geometry("1000x700")
        self.set_title()
        self.build_ide()

    def about(self):
        messagebox.showinfo(
            "Info",
            "J Forge-ide is a simple but powerful Integrated Development Environment (IDE) "
            "specifically designed for Java development.\n"
            "Created by Rajharpreet Singh, Student of Amity University Noida, MCA Section - D.",
        )

    # ------------------------------------------------------------------ #
    # IDE screen
    # ------------------------------------------------------------------ #
    def build_ide(self):
        # ---- Toolbar
        topbar = ctk.CTkFrame(self.root, height=30, fg_color=BG_EDITOR, bg_color=BG_EDITOR)
        topbar.pack(side="top", fill="x")
        buttons = (
            ("New File", self.new_file),
            ("Open File", self.open_file),
            ("Save File", self.save_file),
            ("Compile & Run", self.run),
            ("Toggle Terminal", self.toggle_terminal),
            ("Zoom In", self.zoom_in),
            ("Zoom Out", self.zoom_out),
            ("About", self.about),
        )
        for text, cmd in buttons:
            ctk.CTkButton(
                topbar, text=text, fg_color=BG_EDITOR, border_color=BG_EDITOR,
                border_width=1, corner_radius=2, width=110, command=cmd,
            ).pack(side="left")

        # ---- Terminal panel (packed BEFORE the editor so it keeps its space)
        self.console_panel = ctk.CTkFrame(
            self.root, fg_color=BG_CONSOLE, bg_color=BG_CONSOLE,
            border_color=BORDER, border_width=1,
        )
        self.console_panel.pack(side="bottom", fill="x")
        ctk.CTkLabel(self.console_panel, text="Terminal").pack()
        self.console = ctk.CTkTextbox(
            self.console_panel, height=160, text_color="orange", font=("monospace", 14)
        )
        self.console.pack(fill="both", expand=True)
        self.console.configure(state="disabled")

        # ---- Editor area
        self.editor_frame = ctk.CTkFrame(self.root, bg_color=BG_EDITOR)
        self.editor_frame.pack(fill="both", expand=True)

        self.lines = ctk.CTkTextbox(
            self.editor_frame, fg_color=BG_EDITOR, border_color=BORDER, width=40,
            border_width=1, font=self._font(), corner_radius=0,
            activate_scrollbars=False, wrap="none",
        )
        self.lines.pack(side="left", fill="y")
        self.lines.configure(state="disabled")
        # line numbers must only move with the editor, never by themselves
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.lines.bind(seq, lambda e: "break")

        self.text = ctk.CTkTextbox(
            self.editor_frame, fg_color=BG_EDITOR, border_color=BORDER,
            border_width=1, font=self._font(), corner_radius=2,
            wrap="none", undo=True,
        )
        self.text.pack(fill="both", expand=True)
        for tag, color in TAG_COLORS.items():
            self.text.tag_config(tag, foreground=color)
        self._install_scroll_sync()

        self.text.bind("<KeyRelease>", self.on_key_release)
        self._bind_shortcuts()
        self._build_context_menu()

        self.ide_built = True
        self.refresh()
        self.text.edit_modified(False)
        self.text.focus_set()

    def _install_scroll_sync(self):
        """Keep the line-number box scrolled exactly like the editor."""
        try:
            scrollbar = self.text._y_scrollbar

            def yscroll(first, last):
                scrollbar.set(first, last)
                self.lines.yview("moveto", first)

            self.text._textbox.configure(yscrollcommand=yscroll)
        except AttributeError:
            self.text.bind("<MouseWheel>", lambda e: self.root.after_idle(self.sync_scroll))

    def sync_scroll(self):
        self.lines.yview("moveto", self.text.yview()[0])

    # ------------------------------------------------------------------ #
    # Shortcuts & context menu
    # ------------------------------------------------------------------ #
    def _bind_shortcuts(self):
        def wrap(fn):
            def handler(event=None):
                fn()
                return "break"   # stop Tk's own Ctrl+O / Ctrl+N / Ctrl+A behaviour
            return handler

        table = {
            "<Control-s>": self.save_file,
            "<Control-o>": self.open_file,
            "<Control-n>": self.new_file,
            "<Control-a>": self.select_all,
            "<Control-plus>": self.zoom_in,
            "<Control-equal>": self.zoom_in,
            "<Control-KP_Add>": self.zoom_in,
            "<Control-minus>": self.zoom_out,
            "<Control-KP_Subtract>": self.zoom_out,
            "<F5>": self.run,
        }
        for seq, fn in table.items():
            self.text.bind(seq, wrap(fn))
            self.root.bind(seq, wrap(fn))

    def _build_context_menu(self):
        self.menu = tk.Menu(self.root, tearoff=0, fg="#ffffff", bg=BG_EDITOR,
                            font=("verdana", 12))
        self.menu.add_command(label="Cut", command=self.cut)
        self.menu.add_command(label="Copy", command=self.copy)
        self.menu.add_command(label="Paste", command=self.paste)
        self.menu.add_command(label="Delete", command=self.delete_selection)
        self.menu.add_separator()
        self.menu.add_command(label="Select all", command=self.select_all)
        self.text.bind("<Button-3>", self.popup)
        if SYSTEM == "Darwin":
            self.text.bind("<Button-2>", self.popup)
            self.text.bind("<Control-Button-1>", self.popup)

    def popup(self, event):
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    # ------------------------------------------------------------------ #
    # Edit actions (safe when nothing is selected / clipboard is empty)
    # ------------------------------------------------------------------ #
    def cut(self):
        self.text._textbox.event_generate("<<Cut>>")
        self.refresh()

    def copy(self):
        self.text._textbox.event_generate("<<Copy>>")

    def paste(self):
        self.text._textbox.event_generate("<<Paste>>")
        self.refresh()

    def delete_selection(self):
        try:
            self.text.delete("sel.first", "sel.last")
        except tk.TclError:
            pass          # nothing selected
        self.refresh()

    def select_all(self):
        self.text.tag_add("sel", "1.0", "end-1c")
        self.text.mark_set("insert", "end-1c")
        self.text.see("insert")

    # ------------------------------------------------------------------ #
    # Line numbers
    # ------------------------------------------------------------------ #
    def update_line_count(self):
        total = int(self.text.index("end-1c").split(".")[0])
        if total != self.line_count:
            self.line_count = total
            self.lines.configure(state="normal")
            self.lines.delete("1.0", "end")
            self.lines.insert("1.0", "\n".join(str(i) for i in range(1, total + 1)))
            self.lines.configure(state="disabled")
            self.adjust_linearea_width(total)
        self.sync_scroll()

    def adjust_linearea_width(self, total=None):
        total = total or self.line_count
        digits = max(2, len(str(total)))
        measure = tkfont.Font(family=FONT_FAMILY, size=self.font_size)
        self.lines.configure(width=measure.measure("9" * digits) + 24)

    # ------------------------------------------------------------------ #
    # Syntax highlighting (single pass, ignores keywords inside strings/comments)
    # ------------------------------------------------------------------ #
    def highlight(self):
        self._highlight_job = None
        content = self.text.get("1.0", "end-1c")
        for tag in TAG_COLORS:
            self.text.tag_remove(tag, "1.0", "end")
        for m in TOKEN_RE.finditer(content):
            tok = m.group()
            c = tok[0]
            if c == "/":
                tag = "comment"
            elif c in "\"'":
                tag = "string"
            elif c.isdigit():
                tag = "number"
            else:
                tag = WORD_TAG.get(tok)
            if tag:
                self.text.tag_add(tag, f"1.0+{m.start()}c", f"1.0+{m.end()}c")

    def schedule_highlight(self):
        if self._highlight_job:
            self.root.after_cancel(self._highlight_job)
        self._highlight_job = self.root.after(120, self.highlight)

    def on_key_release(self, event=None):
        self.update_line_count()
        self.schedule_highlight()

    def refresh(self):
        """Update line numbers + highlighting after any programmatic change."""
        self.update_line_count()
        self.highlight()

    # ------------------------------------------------------------------ #
    # Zoom
    # ------------------------------------------------------------------ #
    def _apply_font(self):
        self.text.configure(font=self._font())
        self.lines.configure(font=self._font())
        self.adjust_linearea_width()
        self.sync_scroll()

    def zoom_in(self):
        if self.font_size < MAX_FONT:
            self.font_size += 1
            self._apply_font()

    def zoom_out(self):
        if self.font_size > MIN_FONT:
            self.font_size -= 1
            self._apply_font()

    # ------------------------------------------------------------------ #
    # File operations
    # ------------------------------------------------------------------ #
    def check_for_changes(self):
        """Return True if it is safe to discard the current buffer."""
        if self.text.edit_modified():
            answer = messagebox.askyesnocancel(
                "Save Changes", "Do you want to save changes to your code?"
            )
            if answer is None:          # Cancel
                return False
            if answer:                  # Yes
                return self.save_file()
        return True                     # No, or nothing changed

    def _write(self, path):
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(self.text.get("1.0", "end-1c"))
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save file: {e}")
            return False
        self.file_path = path
        self.text.edit_modified(False)
        self.set_title()
        self.log(f"Saved_File_path: {path}")
        return True

    def save_as(self):
        path = asksaveasfilename(
            defaultextension=".java",
            filetypes=[("Java Files", "*.java"), ("All Files", "*.*")],
        )
        if not path:
            return False
        return self._write(path)

    def save_file(self):
        if not self.file_path:
            return self.save_as()
        return self._write(self.file_path)

    def new_file(self):
        if not self.check_for_changes():
            return
        self.text.delete("1.0", "end")
        self.text.edit_reset()
        self.file_path = ""
        self.text.edit_modified(False)
        self.set_title()
        self.refresh()

    def open_file(self):
        if not self.check_for_changes():
            return
        path = askopenfilename(filetypes=[("Java Files", "*.java"), ("All Files", "*.*")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                code = f.read()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to open file: {e}")
            return
        self.text.delete("1.0", "end")
        self.text.insert("1.0", code)
        self.text.edit_reset()
        self.text.edit_modified(False)
        self.file_path = path
        self.set_title()
        self.refresh()
        self.log(f"Opened_File_path: {path}")

    # ------------------------------------------------------------------ #
    # Compile & run
    # ------------------------------------------------------------------ #
    def run(self):
        if not self.text.get("1.0", "end-1c").strip():
            messagebox.showerror("Error", "Please write some code to run.")
            return
        if not self.save_file():                 # always run what is on screen
            return
        if not (shutil.which("javac") and shutil.which("java")):
            messagebox.showerror(
                "Java not found",
                "javac / java were not found in PATH.\nInstall a JDK and add it to PATH.",
            )
            return

        directory, file_name = os.path.split(self.file_path)
        class_name = os.path.splitext(file_name)[0]

        # Use the java that lives next to javac, so both are the same version
        jdk_bin = os.path.dirname(os.path.realpath(shutil.which("javac")))
        self.log(f"Using JDK: {jdk_bin}")
        self.log(f"Compiling {file_name} ...")
        flags = subprocess.CREATE_NO_WINDOW if SYSTEM == "Windows" else 0
        try:
            result = subprocess.run(
                ["javac", file_name], cwd=directory, capture_output=True,
                text=True, timeout=60, creationflags=flags,
            )
        except subprocess.TimeoutExpired:
            self.log("Compilation timed out.")
            return
        except Exception as e:
            messagebox.showerror("Error", f"Failed to compile: {e}")
            return

        if result.returncode != 0:
            self.log(result.stderr or result.stdout or "Compilation failed.")
            return
        self.log("Compilation successful. Running ...")

        try:
            self.launch_in_terminal(directory, class_name, jdk_bin)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to run: {e}")

    def launch_in_terminal(self, directory, class_name, jdk_bin):
        """Run in an external terminal so Scanner / System.in works."""
        env = os.environ.copy()
        env["PATH"] = jdk_bin + os.pathsep + env.get("PATH", "")
        path_export = f"export PATH={shlex.quote(jdk_bin)}:$PATH; "

        if SYSTEM == "Windows":
            subprocess.Popen(
                ["cmd", "/k", "java", class_name],
                cwd=directory, env=env, creationflags=subprocess.CREATE_NEW_CONSOLE,
            )
            return

        if SYSTEM == "Darwin":
            shell = path_export + f"cd {shlex.quote(directory)} && java {shlex.quote(class_name)}"
            script = shell.replace("\\", "\\\\").replace('"', '\\"')
            subprocess.Popen([
                "osascript",
                "-e", f'tell application "Terminal" to do script "{script}"',
                "-e", 'tell application "Terminal" to activate',
            ])
            return

        shell = (path_export +
                 f"cd {shlex.quote(directory)} && java {shlex.quote(class_name)}; "
                 "echo; read -p 'Press Enter to close...' _")
        terminals = (
            ("gnome-terminal", ["--", "bash", "-c"]),
            ("konsole", ["-e", "bash", "-c"]),
            ("x-terminal-emulator", ["-e", "bash", "-c"]),
            ("xterm", ["-e", "bash", "-c"]),
        )
        for name, args in terminals:
            if shutil.which(name):
                subprocess.Popen([name, *args, shell])
                return

        # No terminal emulator available: run inside the IDE's own console
        result = subprocess.run(
            ["java", class_name], cwd=directory, capture_output=True,
            text=True, timeout=30, env=env,
        )
        self.log(result.stdout + result.stderr)

    # ------------------------------------------------------------------ #
    # Terminal show / hide
    # ------------------------------------------------------------------ #
    def toggle_terminal(self):
        if self.terminal_visible:
            self.console_panel.pack_forget()
        else:
            self.console_panel.pack(side="bottom", fill="x", before=self.editor_frame)
        self.terminal_visible = not self.terminal_visible

    # ------------------------------------------------------------------ #
    # Exit
    # ------------------------------------------------------------------ #
    def on_close(self):
        if self.ide_built and not self.check_for_changes():
            return
        self.root.destroy()

    def run_app(self):
        self.root.mainloop()


if __name__ == "__main__":
    JForgeIDE().run_app()
