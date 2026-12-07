"""
FB Downloader - télécharge des vidéos Facebook (Reels, vidéos) à partir d'une
liste d'URL, dans le dossier de votre choix.

Le programme gère lui-même son moteur de téléchargement (yt-dlp) :
- il le télécharge automatiquement au premier lancement,
- il le met à jour à chaque démarrage,
- il peut installer ffmpeg en un clic (meilleure qualité).
Fonctionne sous Windows, macOS et Linux. Les fichiers du moteur sont rangés dans :
- Windows : %LOCALAPPDATA%\\FBDownloader
- macOS   : ~/Library/Application Support/FBDownloader
- Linux   : ~/.local/share/FBDownloader
"""

import os
import platform
import re
import shutil
import ssl
import subprocess
import sys
import threading
import urllib.request
import zipfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

APP_NAME = "FBDownloader"
SYSTEM = platform.system()            # "Windows", "Darwin" (macOS) ou "Linux"
IS_WIN = SYSTEM == "Windows"
IS_MAC = SYSTEM == "Darwin"
HOME = os.path.expanduser("~")

if IS_WIN:
    _base = os.environ.get("LOCALAPPDATA") or HOME
elif IS_MAC:
    _base = os.path.join(HOME, "Library", "Application Support")
else:
    _base = os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local", "share")
DATA_DIR = os.path.join(_base, APP_NAME)

EXE = ".exe" if IS_WIN else ""
YTDLP = os.path.join(DATA_DIR, "yt-dlp" + EXE)
FFMPEG = os.path.join(DATA_DIR, "ffmpeg" + EXE)

# Version autonome de yt-dlp adaptée au système (n'a pas besoin de Python)
_YTDLP_ASSET = {"Windows": "yt-dlp.exe", "Darwin": "yt-dlp_macos"}.get(SYSTEM, "yt-dlp_linux")
YTDLP_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/" + _YTDLP_ASSET

# ffmpeg : archive(s) .zip contenant ffmpeg et ffprobe
_ARCH = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "amd64"
if IS_WIN:
    FFMPEG_ZIPS = ["https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/"
                   "ffmpeg-master-latest-win64-gpl.zip"]
else:
    _os = "macos" if IS_MAC else "linux"
    FFMPEG_ZIPS = [f"https://ffmpeg.martin-riedl.de/redirect/latest/{_os}/{_ARCH}/release/{n}.zip"
                   for n in ("ffmpeg", "ffprobe")]

# Empêche l'ouverture de fenêtres noires (console) sous Windows
NO_WINDOW = subprocess.CREATE_NO_WINDOW if IS_WIN else 0


# ---------------------------------------------------------------- apparence
# Direction artistique sombre, sobre, accent indigo / violet
BG = "#08090a"          # fond de la fenêtre
CARD = "#111214"        # fond des blocs
FIELD = "#18191c"       # champs de saisie
HOVER = "#1f2024"
BORDER = "#26282d"
TEXT = "#f7f8f8"
MUTED = "#8a8f98"
ACCENT = "#5e6ad2"      # indigo
ACCENT_HOVER = "#7079e0"
ACCENT_DARK = "#4c56b8"
ACCENT_TINT = "#1b1d33" # fond teinté (badges)
VIOLET = "#9b6dff"
PINK = "#e0679a"
TEAL = "#26b5ce"
GREEN = "#4cb782"
RED = "#eb5757"
YELLOW = "#f2c94c"
GRADIENT = (ACCENT, VIOLET, PINK)
# Police : la première disponible (Inter si installée)
FONT_CHOICES = ["Inter", "Inter Display", "SF Pro Text", "Segoe UI Variable", "Segoe UI",
                "Helvetica Neue", "DejaVu Sans"]
FONT = "Helvetica Neue" if IS_MAC else ("Segoe UI" if IS_WIN else "DejaVu Sans")
MONO = "Consolas" if IS_WIN else ("Menlo" if IS_MAC else "DejaVu Sans Mono")


def _hex(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def gradient_color(t, stops=GRADIENT):
    """Couleur à la position t (0..1) d'un dégradé multi-couleurs."""
    t = max(0.0, min(1.0, t))
    seg = min(int(t * (len(stops) - 1)), len(stops) - 2)
    lt = t * (len(stops) - 1) - seg
    a, b = _hex(stops[seg]), _hex(stops[seg + 1])
    return "#%02x%02x%02x" % tuple(round(a[i] + (b[i] - a[i]) * lt) for i in range(3))


# ---------------------------------------------------------------- utilitaires
def ssl_context():
    """Certificats HTTPS : ceux de certifi (embarqués dans l'app) sinon ceux du système."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


SSL_CTX = ssl_context()


def download_file(url, dest, on_progress=None):
    """Télécharge url -> dest (via un fichier .part pour ne jamais laisser un fichier cassé)."""
    tmp = dest + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": APP_NAME})
    with urllib.request.urlopen(req, timeout=60, context=SSL_CTX) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if on_progress and total:
                on_progress(done * 100 / total)
    os.replace(tmp, dest)
    if not IS_WIN:
        os.chmod(dest, 0o755)


def run(cmd):
    """Lance une commande, renvoie (code, sortie)."""
    p = subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    out = (p.stdout + p.stderr).decode("utf-8", errors="replace")
    return p.returncode, out.strip()


def extract_urls(text):
    """Récupère toutes les URL du texte collé (puces, espaces, etc. ignorés)."""
    return re.findall(r"https?://\S+", text)


# ---------------------------------------------------------------- interface
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("FB Downloader")
        self.configure(bg=BG)
        self.busy = False
        os.makedirs(DATA_DIR, exist_ok=True)
        self.setup_style()

        # Fin liseré en dégradé tout en haut
        self.topbar = tk.Canvas(self, height=3, highlightthickness=0, bd=0, bg=BG)
        self.topbar.pack(fill="x")
        self.topbar.bind("<Configure>", self.draw_topbar)

        root = ttk.Frame(self, style="App.TFrame", padding=(24, 20, 24, 20))
        root.pack(fill="both", expand=True)

        # ----- En-tête
        head = ttk.Frame(root, style="App.TFrame")
        head.pack(fill="x", pady=(0, 18))
        logo = tk.Canvas(head, width=44, height=44, highlightthickness=0, bd=0, bg=BG)
        logo.pack(side="left", padx=(0, 14))
        self.draw_logo(logo, 44)
        titles = ttk.Frame(head, style="App.TFrame")
        titles.pack(side="left")
        ttk.Label(titles, text="FB Downloader", style="Title.TLabel").pack(anchor="w")
        ttk.Label(titles, text="Collez vos liens, choisissez un dossier, c'est parti.",
                  style="Sub.TLabel").pack(anchor="w", pady=(2, 0))
        self.ffmpeg_btn = ttk.Button(head, text="Installer ffmpeg (HD)",
                                     style="Ghost.TButton", command=self.install_ffmpeg)
        self.ffmpeg_btn.pack(side="right")
        self.update_btn = ttk.Button(head, text="↻  Mettre à jour",
                                     style="Ghost.TButton", command=self.update_engine)
        self.update_btn.pack(side="right", padx=8)

        # ----- Carte : liens
        card = self.card(root, "Liens des vidéos", ACCENT,
                         "Un lien par ligne. Les puces et le texte autour sont ignorés.")
        self.count_lbl = ttk.Label(card.head, text="0 lien", style="Badge.TLabel")
        self.count_lbl.pack(side="right")
        self.urls_box = self.textbox(card, height=6)
        self.urls_box.bind("<<Modified>>", self.on_urls_changed)

        # ----- Carte : destination + options
        card = self.card(root, "Enregistrer dans", VIOLET)
        row = ttk.Frame(card, style="Card.TFrame")
        row.pack(fill="x")
        default_dir = os.path.join(HOME, "Movies" if IS_MAC else "Videos")
        self.folder = tk.StringVar(value=default_dir if os.path.isdir(default_dir) else HOME)
        ttk.Entry(row, textvariable=self.folder, font=(FONT, 12)).pack(
            side="left", fill="x", expand=True, ipady=4)
        ttk.Button(row, text="Parcourir…", style="Ghost.TButton",
                   command=self.choose_folder).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="Ouvrir", style="Ghost.TButton",
                   command=self.open_folder).pack(side="left", padx=(8, 0))

        row = ttk.Frame(card, style="Card.TFrame")
        row.pack(fill="x", pady=(12, 0))
        ttk.Label(row, text="Cookies du navigateur", style="Card.TLabel").pack(side="left")
        ttk.Label(row, text="  (uniquement si une vidéo refuse de se télécharger)",
                  style="CardMuted.TLabel").pack(side="left")
        self.browser = tk.StringVar(value="aucun")
        ttk.Combobox(row, textvariable=self.browser, state="readonly", width=10,
                     font=(FONT, 12),
                     values=["aucun", "firefox", "chrome", "edge", "brave", "opera"]
                     + (["safari"] if IS_MAC else [])).pack(side="right")

        # ----- Action
        self.dl_btn = ttk.Button(root, text="⬇   Télécharger les vidéos",
                                 style="Accent.TButton", command=self.start_download)
        self.dl_btn.pack(fill="x", pady=(4, 12), ipady=6)
        prow = ttk.Frame(root, style="App.TFrame")
        prow.pack(fill="x", pady=(0, 14))
        self.progress = ttk.Progressbar(prow, mode="determinate", maximum=100,
                                        style="Accent.Horizontal.TProgressbar")
        self.progress.pack(side="left", fill="x", expand=True)
        self.status = ttk.Label(prow, text="", width=22, anchor="e", style="Sub.TLabel")
        self.status.pack(side="left", padx=(12, 0))

        # ----- Carte : journal
        card = self.card(root, "Journal", TEAL, expand=True)
        self.log_box = self.textbox(card, height=5, mono=True)
        self.log_box.configure(state="disabled")
        for tag, color in (("ok", GREEN), ("err", RED), ("warn", YELLOW), ("info", MUTED)):
            self.log_box.tag_configure(tag, foreground=color)

        self.refresh_ffmpeg_btn()
        self.fit_window()
        self.in_background(self.task_prepare_engine)

    def fit_window(self):
        """Taille minimale = place réellement nécessaire (tout reste visible, journal compris).
        Taille de départ un peu plus grande, sans dépasser l'écran."""
        self.update_idletasks()
        min_w = max(self.winfo_reqwidth(), 680)
        min_h = self.winfo_reqheight()
        screen_w, screen_h = self.winfo_screenwidth(), self.winfo_screenheight() - 80
        min_w, min_h = min(min_w, screen_w), min(min_h, screen_h)
        self.minsize(min_w, min_h)
        w = min(max(min_w, 800), screen_w)
        h = min(min_h + 140, screen_h)
        x = max((self.winfo_screenwidth() - w) // 2, 0)
        y = max((screen_h - h) // 3, 0)
        self.geometry(f"{w}x{h}+{x}+{y}")

    # ---------- apparence
    def setup_style(self):
        global FONT
        from tkinter import font as tkfont
        available = set(tkfont.families(self))
        FONT = next((f for f in FONT_CHOICES if f in available), FONT)
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=TEXT, font=(FONT, 12),
                    bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
                    troughcolor=FIELD, focuscolor=ACCENT, insertcolor=TEXT)
        s.configure("App.TFrame", background=BG)
        s.configure("Card.TFrame", background=CARD)
        s.configure("Title.TLabel", background=BG, foreground=TEXT, font=(FONT, 22, "bold"))
        s.configure("Sub.TLabel", background=BG, foreground=MUTED, font=(FONT, 12))
        s.configure("Card.TLabel", background=CARD, foreground=TEXT, font=(FONT, 12))
        s.configure("CardTitle.TLabel", background=CARD, foreground=TEXT, font=(FONT, 13, "bold"))
        s.configure("CardMuted.TLabel", background=CARD, foreground=MUTED, font=(FONT, 11))
        s.configure("Badge.TLabel", background=ACCENT_TINT, foreground="#a5adff",
                    font=(FONT, 11, "bold"), padding=(10, 3))

        s.configure("Accent.TButton", background=ACCENT, foreground="white",
                    font=(FONT, 14, "bold"), borderwidth=0, padding=(16, 8),
                    bordercolor=ACCENT, lightcolor=ACCENT, darkcolor=ACCENT)
        s.map("Accent.TButton",
              background=[("disabled", BORDER), ("pressed", ACCENT_DARK), ("active", ACCENT_HOVER)],
              foreground=[("disabled", MUTED)],
              bordercolor=[("disabled", BORDER)], lightcolor=[("disabled", BORDER)],
              darkcolor=[("disabled", BORDER)])
        s.configure("Ghost.TButton", background=CARD, foreground=TEXT, font=(FONT, 12),
                    padding=(12, 6), bordercolor=BORDER, lightcolor=CARD, darkcolor=CARD)
        s.map("Ghost.TButton",
              background=[("disabled", BG), ("pressed", FIELD), ("active", HOVER)],
              foreground=[("disabled", MUTED)])

        s.configure("TEntry", fieldbackground=FIELD, foreground=TEXT, bordercolor=BORDER,
                    lightcolor=FIELD, darkcolor=FIELD, padding=6)
        s.map("TEntry", bordercolor=[("focus", ACCENT)])
        s.configure("TCombobox", fieldbackground=FIELD, background=CARD, foreground=TEXT,
                    arrowcolor=TEXT, bordercolor=BORDER, lightcolor=FIELD, darkcolor=FIELD,
                    padding=4)
        s.map("TCombobox", fieldbackground=[("readonly", FIELD)],
              foreground=[("readonly", TEXT)], selectbackground=[("readonly", FIELD)],
              selectforeground=[("readonly", TEXT)])
        self.option_add("*TCombobox*Listbox.background", FIELD)
        self.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.option_add("*TCombobox*Listbox.font", (FONT, 12))

        s.configure("Accent.Horizontal.TProgressbar", background=ACCENT, troughcolor=FIELD,
                    bordercolor=FIELD, lightcolor=ACCENT, darkcolor=ACCENT, thickness=8)

    def card(self, parent, title, color, subtitle=None, expand=False):
        """Bloc à fond légèrement plus clair, fine bordure, pastille de couleur et titre."""
        border = tk.Frame(parent, bg=BORDER)          # bordure 1 px
        border.pack(fill="both" if expand else "x", expand=expand, pady=(0, 14))
        c = ttk.Frame(border, style="Card.TFrame", padding=16)
        c.pack(fill="both", expand=True, padx=1, pady=1)
        c.head = ttk.Frame(c, style="Card.TFrame")
        c.head.pack(fill="x", pady=(0, 10))
        dot = tk.Canvas(c.head, width=10, height=10, highlightthickness=0, bd=0, bg=CARD)
        dot.create_oval(1, 1, 9, 9, fill=color, outline="")
        dot.pack(side="left", padx=(0, 8))
        texts = ttk.Frame(c.head, style="Card.TFrame")
        texts.pack(side="left")
        ttk.Label(texts, text=title, style="CardTitle.TLabel").pack(anchor="w")
        if subtitle:
            ttk.Label(texts, text=subtitle, style="CardMuted.TLabel").pack(anchor="w", pady=(2, 0))
        return c

    def draw_topbar(self, event):
        c = self.topbar
        c.delete("all")
        w = max(event.width, 1)
        step = 4
        for x in range(0, w, step):
            c.create_rectangle(x, 0, x + step, 3, fill=gradient_color(x / w), outline="")

    def draw_logo(self, c, size):
        """Petit logo : carré en dégradé diagonal + flèche de téléchargement."""
        for i in range(size * 2):
            col = gradient_color(i / (size * 2))
            c.create_line(i, 0, 0, i, fill=col, width=2) if i < size else \
                c.create_line(size, i - size, i - size, size, fill=col, width=2)
        # coins arrondis : on masque l'extérieur de chaque quart de cercle avec le fond
        import math
        r = 10
        corners = (((0, 0), (r, r), math.pi), ((size, 0), (size - r, r), 1.5 * math.pi),
                   ((size, size), (size - r, size - r), 0), ((0, size), (r, size - r), 0.5 * math.pi))
        for (cx, cy), (ox, oy), a0 in corners:
            pts = [cx, cy]
            for k in range(11):
                a = a0 + (math.pi / 2) * k / 10
                pts += [ox + r * math.cos(a), oy + r * math.sin(a)]
            c.create_polygon(pts, fill=BG, outline=BG)
        m = size / 2
        c.create_line(m, 12, m, 28, fill="white", width=3, capstyle="round")
        c.create_line(m - 7, 22, m, 29, m + 7, 22, fill="white", width=3,
                      capstyle="round", joinstyle="round")
        c.create_line(m - 10, 34, m + 10, 34, fill="white", width=3, capstyle="round")

    def textbox(self, parent, height, mono=False):
        t = ScrolledText(parent, height=height, wrap="none", relief="flat", borderwidth=0,
                         bg=FIELD, fg=TEXT, insertbackground=TEXT,
                         selectbackground=ACCENT, selectforeground="white",
                         highlightthickness=1, highlightbackground=BORDER,
                         highlightcolor=ACCENT, padx=10, pady=8,
                         font=(MONO, 11) if mono else (FONT, 12))
        t.pack(fill="both", expand=True)
        return t

    def on_urls_changed(self, _event=None):
        n = len(extract_urls(self.urls_box.get("1.0", "end")))
        self.count_lbl.configure(text=f"{n} lien" + ("s" if n > 1 else ""))
        self.urls_box.edit_modified(False)

    def open_folder(self):
        path = self.folder.get().strip()
        if not os.path.isdir(path):
            return
        if IS_WIN:
            os.startfile(path)
        else:
            subprocess.Popen(["open" if IS_MAC else "xdg-open", path])

    # ---------- helpers thread-safe
    def log(self, msg):
        s = msg.strip()
        tag = ("ok" if s.startswith("✔") else "err" if s.startswith("✘")
               else "warn" if s.startswith("⚠") else None if s.startswith("[") else "info")
        def _do():
            self.log_box.configure(state="normal")
            self.log_box.insert("end", msg + "\n", *([tag] if tag else []))
            self.log_box.see("end")
            self.log_box.configure(state="disabled")
        self.after(0, _do)

    def set_progress(self, value, text=""):
        self.after(0, lambda: (self.progress.configure(value=value),
                               self.status.configure(text=text)))

    def set_busy(self, busy):
        self.busy = busy
        state = "disabled" if busy else "normal"
        def _do():
            for b in (self.dl_btn, self.update_btn):
                b.configure(state=state)
            self.refresh_ffmpeg_btn()
        self.after(0, _do)

    def refresh_ffmpeg_btn(self):
        if os.path.isfile(FFMPEG):
            self.ffmpeg_btn.configure(text="ffmpeg installé ✔", state="disabled")
        else:
            self.ffmpeg_btn.configure(state="disabled" if self.busy else "normal")

    def in_background(self, fn, *args):
        if self.busy:
            return
        self.set_busy(True)
        def _wrap():
            try:
                fn(*args)
            except Exception as e:
                self.log(f"✘ Erreur : {e}")
            finally:
                self.set_busy(False)
        threading.Thread(target=_wrap, daemon=True).start()

    def choose_folder(self):
        d = filedialog.askdirectory(initialdir=self.folder.get())
        if d:
            self.folder.set(d)

    # ---------- moteur (yt-dlp) : installation + mise à jour automatique
    def task_prepare_engine(self):
        if not os.path.isfile(YTDLP):
            self.log("Premier lancement : téléchargement du moteur (yt-dlp)…")
            download_file(YTDLP_URL, YTDLP,
                          lambda p: self.set_progress(p, f"Moteur {p:.0f} %"))
            self.set_progress(100, "Prêt")
            code, out = run([YTDLP, "--version"])
            self.log(f"✔ Moteur installé (version {out.splitlines()[-1] if out else '?'}).")
        else:
            self.task_update_engine()
        if os.path.isfile(FFMPEG):
            self.log("ffmpeg présent : qualité maximale.")
        else:
            self.log("Astuce : cliquez sur « Installer ffmpeg » pour la meilleure qualité.")

    def task_update_engine(self):
        self.set_progress(0, "Mise à jour…")
        self.log("Recherche de mise à jour du moteur…")
        code, out = run([YTDLP, "-U"])
        last = out.splitlines()[-1] if out else ""
        if code == 0:
            self.log(f"✔ {last}")
        else:
            self.log(f"⚠ Mise à jour impossible pour l'instant ({last[:200]}). "
                     "Le programme reste utilisable.")
        self.set_progress(0, "Prêt")

    def update_engine(self):
        self.in_background(self.task_update_engine)

    # ---------- ffmpeg
    def install_ffmpeg(self):
        self.in_background(self.task_install_ffmpeg)

    def task_install_ffmpeg(self):
        self.log("Téléchargement de ffmpeg (une seule fois, quelques dizaines de Mo)…")
        wanted = ("ffmpeg" + EXE, "ffprobe" + EXE)
        for n, url in enumerate(FFMPEG_ZIPS, 1):
            zpath = os.path.join(DATA_DIR, f"ffmpeg_{n}.zip")
            download_file(url, zpath, lambda p, n=n: self.set_progress(
                p, f"ffmpeg {n}/{len(FFMPEG_ZIPS)} – {p:.0f} %"))
            self.set_progress(100, "Extraction…")
            with zipfile.ZipFile(zpath) as zf:
                for name in zf.namelist():
                    base = os.path.basename(name)
                    if base in wanted:
                        dest = os.path.join(DATA_DIR, base)
                        with zf.open(name) as src, open(dest, "wb") as dst:
                            shutil.copyfileobj(src, dst)
                        if not IS_WIN:
                            os.chmod(dest, 0o755)
            os.remove(zpath)
        self.set_progress(0, "Prêt")
        self.log("✔ ffmpeg installé : les vidéos seront en qualité maximale.")

    # ---------- téléchargement des vidéos
    def start_download(self):
        urls = extract_urls(self.urls_box.get("1.0", "end"))
        if not urls:
            messagebox.showwarning("FB Downloader", "Aucune URL trouvée.")
            return
        folder = self.folder.get().strip()
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError as e:
            messagebox.showerror("FB Downloader", f"Dossier invalide :\n{e}")
            return
        if not os.path.isfile(YTDLP):
            messagebox.showwarning("FB Downloader", "Le moteur n'est pas encore installé.\n"
                                   "Vérifiez votre connexion puis cliquez sur « Mettre à jour ».")
            return
        self.in_background(self.task_download, urls, folder)

    def build_cmd(self, url, folder):
        cmd = [YTDLP, url,
               "-P", folder,
               "-o", "%(title).80B [%(id)s].%(ext)s",
               "--no-playlist", "--windows-filenames",
               "--encoding", "utf-8", "--color", "never",
               "--newline", "--progress",
               "--progress-template", "download:PROGRESS %(progress._percent_str)s",
               "--print", "after_move:SAVED %(filepath)s"]
        if os.path.isfile(FFMPEG):
            cmd += ["-f", "bv*+ba/b", "--merge-output-format", "mp4",
                    "--ffmpeg-location", DATA_DIR]
        else:
            cmd += ["-f", "b"]
        if self.browser.get() != "aucun":
            cmd += ["--cookies-from-browser", self.browser.get()]
        return cmd

    def task_download(self, urls, folder):
        ok = ko = 0
        for i, url in enumerate(urls, 1):
            self.log(f"[{i}/{len(urls)}] {url}")
            self.set_progress(0, f"Vidéo {i}/{len(urls)}")
            p = subprocess.Popen(self.build_cmd(url, folder),
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 creationflags=NO_WINDOW,
                                 env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            saved, errors = None, []
            for raw in p.stdout:
                line = raw.decode("utf-8", errors="replace").strip()
                if line.startswith("PROGRESS"):
                    m = re.search(r"([\d.]+)%", line)
                    if m:
                        pct = float(m.group(1))
                        self.set_progress(pct, f"Vidéo {i}/{len(urls)} – {pct:.0f} %")
                elif line.startswith("SAVED "):
                    saved = line[6:]
                elif "ERROR" in line:
                    errors.append(line)
            p.wait()
            if p.returncode == 0:
                ok += 1
                self.log(f"   ✔ {os.path.basename(saved) if saved else 'OK'}")
            else:
                ko += 1
                self.log(f"   ✘ {(errors[-1] if errors else 'Erreur inconnue')[:300]}")
        self.set_progress(100 if ko == 0 else 0, "Terminé")
        self.log(f"Terminé : {ok} réussie(s), {ko} échec(s). Dossier : {folder}")
        if ko:
            self.log("Si des vidéos échouent : essayez « Mettre à jour », "
                     "ou choisissez votre navigateur dans « Cookies ».")


if __name__ == "__main__":
    App().mainloop()
