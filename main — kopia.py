# -*- coding: utf-8 -*-
"""
Subiekt GT - Ewidencja Finansowa  |  wersja 2.1

WAŻNE: plik bazy (budzet.db), nazwy tabel i kolumn oraz folder załączników (zalaczniki)
pozostają BEZ ZMIAN - program czyta i zapisuje te same dane co wersje 1.0 i 2.0.
Zmieniła się tylko lokalizacja folderu z danymi (patrz DATA_DIR) oraz interfejs.
"""
import sys
import os
import csv
import re
import sqlite3
import shutil
import html as htmllib
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QTableWidget, QTableWidgetItem, QLabel, QLineEdit,
    QComboBox, QFileDialog, QMessageBox, QHeaderView, QDateEdit,
    QGroupBox, QFrame, QStackedWidget, QDialog, QFormLayout, QAbstractItemView,
    QDoubleSpinBox, QSpinBox, QListWidget, QListWidgetItem, QRadioButton,
    QTreeWidget, QTreeWidgetItem, QTabWidget, QTextEdit, QMenu, QScrollArea,
    QGraphicsDropShadowEffect
)
from PyQt6.QtCore import QDate, Qt, QUrl, QMarginsF, QRectF, QByteArray, pyqtSignal
from PyQt6.QtGui import (
    QColor, QIcon, QPixmap, QTextDocument, QPainter, QDesktopServices,
    QShortcut, QKeySequence, QFont, QPageLayout, QPen
)
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtPrintSupport import QPrinter, QPrintDialog, QPrintPreviewDialog

APP_VERSION = "2.1"

# ----------------------------------------------------------------------------
#  ŚCIEŻKI
# ----------------------------------------------------------------------------
# Folder programu (tu mogła leżeć stara baza - używany tylko do jednorazowej migracji)
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
# Docelowy folder wszystkich danych (baza, załączniki, kopie, eksporty, log błędów)
DATA_DIR = str(Path(r"C:\Users\godap\OneDrive\Desktop\SubiektGT"))
BASE_DIR = DATA_DIR
DB_NAME = os.path.join(DATA_DIR, "budzet.db")
ATTACHMENTS_DIR = os.path.join(DATA_DIR, "zalaczniki")
BACKUP_DIR = os.path.join(DATA_DIR, "kopie_zapasowe")
BACKUP_KEEP = 15

MONTHS = ["(dowolny)", "Styczeń", "Luty", "Marzec", "Kwiecień", "Maj", "Czerwiec",
          "Lipiec", "Sierpień", "Wrzesień", "Październik", "Listopad", "Grudzień"]
MONTHS_SHORT = ["sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru"]

ROW_KEYS = ["id", "symbol", "data", "status", "typ", "kategoria", "ilosc",
            "cena_jedn", "kwota", "opis", "sciezka_pliku"]

# ----------------------------------------------------------------------------
#  MOTYWY
# ----------------------------------------------------------------------------
THEMES = {
    "light": {
        "bg": "#f4f6fb", "surface": "#ffffff", "alt": "#f8f9fd", "border": "#e2e6f0",
        "border_strong": "#c5cce0", "grid": "#eef0f7", "text": "#111827", "text2": "#374151",
        "muted": "#6b7280", "accent": "#4f46e5", "accent_dark": "#4338ca",
        "accent_soft": "#eef2ff", "header_bg": "#f1f3fa", "btn_bg": "#ffffff",
        "sel_text": "#ffffff", "pending_bg": "#fff7ed", "pending_fg": "#c2410c",
        "pos": "#059669", "neg": "#dc2626",
        "side_bg": "#111827", "side_text": "#cbd5e1", "side_muted": "#6b7280", "side_hover": "#1f2937",
    },
    "dark": {
        "bg": "#0b0f1a", "surface": "#131a2a", "alt": "#10162a", "border": "#232d45",
        "border_strong": "#37425f", "grid": "#1c2540", "text": "#e5e7eb", "text2": "#cbd5e1",
        "muted": "#9ca3af", "accent": "#818cf8", "accent_dark": "#a5b4fc",
        "accent_soft": "#1e2547", "header_bg": "#19213a", "btn_bg": "#18203a",
        "sel_text": "#0b0f1a", "pending_bg": "#33200f", "pending_fg": "#fb923c",
        "pos": "#34d399", "neg": "#f87171",
        "side_bg": "#080b14", "side_text": "#cbd5e1", "side_muted": "#6b7280", "side_hover": "#141b2e",
    },
}
CURRENT_THEME = "light"
ICON_COLOR = "#6366f1"   # kolor ikon - czytelny w obu motywach
SIDE_ICON = "#94a3b8"    # ikony w ciemnym menu bocznym


def T(key):
    return THEMES[CURRENT_THEME][key]


QSS_TEMPLATE = """
    QMainWindow, QDialog { background-color: @bg@; }
    QWidget { color: @text@; font-family: 'Segoe UI Variable Text', 'Segoe UI', 'Roboto', sans-serif; font-size: 12px; background-color: @surface@; }
    QWidget#PageBg { background-color: @bg@; }
    QLabel, QRadioButton, QCheckBox { background-color: transparent; }
    QLabel#Muted { color: @muted@; }
    QLabel#Accent { color: @accent@; font-weight: bold; }
    QLabel#Error { color: @neg@; font-weight: 600; }
    QLabel#Crumb { color: @muted@; font-size: 11px; }
    QLabel#PageTitle { font-size: 19px; font-weight: 700; }
    QLabel#DialogTitle { font-size: 16px; font-weight: 700; padding-bottom: 6px; }
    QLabel#CardTitle { color: @muted@; font-size: 11px; font-weight: 600; }
    QToolTip { background-color: @surface@; color: @text@; border: 1px solid @border_strong@; padding: 4px; }
    QStatusBar { background-color: @surface@; border-top: 1px solid @border@; }
    QStatusBar QLabel { color: @muted@; }
    QScrollArea { border: none; background-color: transparent; }

    #Sidebar { background-color: @side_bg@; border-radius: 12px; }
    #Sidebar QWidget { background-color: @side_bg@; }
    #Sidebar QLabel { background-color: transparent; }
    #Sidebar QLabel#SideBrand { color: #ffffff; font-size: 14px; font-weight: 700; }
    #Sidebar QLabel#SideSub { color: @side_muted@; font-size: 11px; }
    #Sidebar QLabel#SideVersion { color: @side_muted@; font-size: 11px; }
    #Sidebar QLabel#Logo { background-color: @accent@; color: @sel_text@; border-radius: 9px; font-size: 16px; font-weight: 800; }
    #Sidebar QTreeWidget { background-color: @side_bg@; border: none; font-size: 13px; outline: none; }
    #Sidebar QTreeWidget::item { padding: 8px 10px; border-radius: 7px; color: @side_text@; margin: 1px 0; }
    #Sidebar QTreeWidget::item:disabled { color: @side_muted@; font-weight: 700; padding-top: 12px; }
    #Sidebar QTreeWidget::item:hover:!disabled { background-color: @side_hover@; color: #ffffff; }
    #Sidebar QTreeWidget::item:selected { background-color: @accent@; color: @sel_text@; font-weight: 700; }
    #Sidebar QPushButton#PendingBtn { background-color: @side_hover@; border: 1px solid #2a3350; border-radius: 9px; padding: 9px 12px; text-align: left; font-weight: 600; }
    #Sidebar QPushButton#PendingBtn:hover { border-color: @accent@; }

    #SubtleHeader { background-color: @surface@; border: 1px solid @border@; border-radius: 12px; }
    #SubtleHeader QLabel { background-color: transparent; }

    #TableActionBar { background-color: @surface@; border: 1px solid @border@; border-bottom: none; border-top-left-radius: 12px; border-top-right-radius: 12px; }
    #SummaryBox { background-color: @surface@; border: 1px solid @border@; border-top: none; border-bottom-left-radius: 12px; border-bottom-right-radius: 12px; }
    #Card { background-color: @surface@; border: 1px solid @border@; border-radius: 12px; }
    #Card QLabel { background-color: transparent; }
    QFrame#VSep { background-color: @border@; }

    QPushButton { background-color: @btn_bg@; border: 1px solid @border_strong@; border-radius: 6px; padding: 6px 12px; font-weight: 600; color: @text@; }
    QPushButton:hover { background-color: @accent_soft@; border-color: @accent@; color: @accent@; }
    QPushButton:pressed { background-color: @header_bg@; }
    QPushButton:focus { border-color: @accent@; }
    QPushButton:disabled { color: @muted@; }
    QPushButton#PrimaryBtn { background-color: @accent@; color: @sel_text@; border: 1px solid @accent@; padding: 7px 16px; font-weight: bold; }
    QPushButton#PrimaryBtn:hover { background-color: @accent_dark@; border-color: @accent_dark@; color: @sel_text@; }
    QPushButton#DangerBtn { color: @neg@; }

    QTableWidget, QListWidget { background-color: @surface@; alternate-background-color: @alt@; border: 1px solid @border@; gridline-color: @grid@; font-size: 12px; selection-background-color: @accent@; selection-color: @sel_text@; }
    QHeaderView::section { background-color: @header_bg@; color: @text2@; padding: 8px 8px; font-weight: bold; border: none; border-right: 1px solid @border@; border-bottom: 1px solid @border@; }
    QHeaderView::section:vertical { background-color: @bg@; border-right: 1px solid @border@; border-bottom: 1px solid @border@; width: 22px; color: @accent@; }
    QTableCornerButton::section { background-color: @header_bg@; border: none; }

    QLineEdit, QComboBox, QDateEdit, QSpinBox, QDoubleSpinBox, QTextEdit { background-color: @surface@; color: @text@; border: 1px solid @border_strong@; border-radius: 6px; padding: 6px 10px; font-size: 12px; }
    QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus { border-color: @accent@; border-width: 1.5px; }
    QComboBox QAbstractItemView { background-color: @surface@; color: @text@; selection-background-color: @accent@; selection-color: @sel_text@; border: 1px solid @border_strong@; }

    QGroupBox { font-weight: bold; border: 1px solid @border@; border-radius: 12px; margin-top: 12px; padding-top: 20px; background-color: @surface@; color: @text2@; }
    QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 6px; color: @accent@; background-color: @surface@; }

    QTabWidget::pane { border: none; background: transparent; }
    QTabBar::tab { background: @header_bg@; border: 1px solid @border@; padding: 8px 18px; margin-right: 4px; margin-bottom: 6px; border-radius: 16px; font-weight: 600; color: @muted@; }
    QTabBar::tab:selected { background: @accent@; border-color: @accent@; color: @sel_text@; }
    QTabBar::tab:hover:!selected { background: @accent_soft@; color: @accent@; }

    QMenu { background-color: @surface@; border: 1px solid @border_strong@; padding: 4px; border-radius: 8px; }
    QMenu::item { padding: 7px 26px 7px 12px; border-radius: 5px; }
    QMenu::item:selected { background-color: @accent@; color: @sel_text@; }
    QMenu::separator { height: 1px; background: @border@; margin: 4px 8px; }

    QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
    QScrollBar::handle:vertical { background: @border_strong@; border-radius: 5px; min-height: 24px; }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
    QScrollBar:horizontal { background: transparent; height: 10px; margin: 0; }
    QScrollBar::handle:horizontal { background: @border_strong@; border-radius: 5px; min-width: 24px; }
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: transparent; }
"""


def build_stylesheet(name):
    qss = QSS_TEMPLATE
    for k, v in THEMES[name].items():
        qss = qss.replace(f"@{k}@", v)
    return qss


def apply_theme(app, name):
    global CURRENT_THEME
    if name not in THEMES:
        name = "light"
    CURRENT_THEME = name
    app.setStyleSheet(build_stylesheet(name))


# ----------------------------------------------------------------------------
#  IKONY
# ----------------------------------------------------------------------------
def make_svg_icon(svg_str, color="#6366f1", size=16):
    svg_data = svg_str.replace("COLOR", color).encode('utf-8')
    renderer = QSvgRenderer(svg_data)
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap)


ICON_ADD = """<svg viewBox="0 0 24 24" fill="none" stroke="COLOR" stroke-width="2.5"><path d="M12 5v14M5 12h14"/></svg>"""
ICON_COPY = """<svg viewBox="0 0 24 24" fill="none" stroke="COLOR" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>"""
ICON_EDIT = """<svg viewBox="0 0 24 24" fill="none" stroke="COLOR" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>"""
ICON_DELETE = """<svg viewBox="0 0 24 24" fill="none" stroke="#ef4444" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>"""
ICON_PRINT = """<svg viewBox="0 0 24 24" fill="none" stroke="COLOR" stroke-width="2"><polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="8"/></svg>"""
ICON_PREVIEW = """<svg viewBox="0 0 24 24" fill="none" stroke="COLOR" stroke-width="2"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>"""
ICON_LIST = """<svg viewBox="0 0 24 24" fill="none" stroke="COLOR" stroke-width="2"><line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><line x1="3" y1="6" x2="3.01" y2="6"/><line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/></svg>"""
ICON_INCOME = """<svg viewBox="0 0 24 24" fill="none" stroke="#10b981" stroke-width="2.5"><polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/></svg>"""
ICON_EXPENSE = """<svg viewBox="0 0 24 24" fill="none" stroke="#ef4444" stroke-width="2.5"><polyline points="23 18 13.5 8.5 8.5 13.5 1 6"/><polyline points="17 18 23 18 23 12"/></svg>"""
ICON_SETTINGS = """<svg viewBox="0 0 24 24" fill="none" stroke="COLOR" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>"""
ICON_FOLDER = """<svg viewBox="0 0 24 24" fill="none" stroke="COLOR" stroke-width="2"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>"""
ICON_CHECK = """<svg viewBox="0 0 24 24" fill="none" stroke="COLOR" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>"""
ICON_ASSET = """<svg viewBox="0 0 24 24" fill="none" stroke="COLOR" stroke-width="2"><rect x="2" y="7" width="20" height="14" rx="2" ry="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/></svg>"""
ICON_DASH = """<svg viewBox="0 0 24 24" fill="none" stroke="COLOR" stroke-width="2"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></svg>"""
ICON_UNDO = """<svg viewBox="0 0 24 24" fill="none" stroke="COLOR" stroke-width="2"><polyline points="1 4 1 10 7 10"/><path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"/></svg>"""
ICON_EXPORT = """<svg viewBox="0 0 24 24" fill="none" stroke="COLOR" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>"""
ICON_CLIP = """<svg viewBox="0 0 24 24" fill="none" stroke="COLOR" stroke-width="2"><path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48"/></svg>"""
ICON_INFO = """<svg viewBox="0 0 24 24" fill="none" stroke="COLOR" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>"""
ICON_DB = """<svg viewBox="0 0 24 24" fill="none" stroke="COLOR" stroke-width="2"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/></svg>"""
ICON_CLEAR = """<svg viewBox="0 0 24 24" fill="none" stroke="COLOR" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>"""


def icon(svg, color=ICON_COLOR):
    return make_svg_icon(svg, color)


# ----------------------------------------------------------------------------
#  BAZA DANYCH (struktura identyczna jak w wersji 1.0 / 2.0)
# ----------------------------------------------------------------------------
@contextmanager
def db():
    conn = sqlite3.connect(DB_NAME, timeout=10)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()      # błąd w trakcie zapisu nie zostawia połowicznych danych
        raise
    finally:
        conn.close()


def init_db():
    if not os.path.exists(ATTACHMENTS_DIR):
        os.makedirs(ATTACHMENTS_DIR)

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transakcje (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data TEXT NOT NULL,
            typ TEXT NOT NULL,
            kategoria TEXT NOT NULL,
            kwota REAL NOT NULL,
            opis TEXT,
            sciezka_pliku TEXT
        )
    ''')

    cursor.execute("PRAGMA table_info(transakcje)")
    columns = [column[1] for column in cursor.fetchall()]

    if "symbol" not in columns:
        cursor.execute("ALTER TABLE transakcje ADD COLUMN symbol TEXT")
    if "ilosc" not in columns:
        cursor.execute("ALTER TABLE transakcje ADD COLUMN ilosc INTEGER DEFAULT 1")
    if "cena_jedn" not in columns:
        cursor.execute("ALTER TABLE transakcje ADD COLUMN cena_jedn REAL DEFAULT 0.0")
    if "status" not in columns:
        cursor.execute("ALTER TABLE transakcje ADD COLUMN status TEXT DEFAULT 'Niezaksięgowana'")

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS kategorie (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nazwa TEXT NOT NULL,
            typ TEXT NOT NULL
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS historia_raportow (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data_wydruku TEXT NOT NULL,
            okres TEXT NOT NULL,
            liczba_pozycji INTEGER NOT NULL
        )
    ''')

    cursor.execute("SELECT COUNT(*) FROM kategorie")
    if cursor.fetchone()[0] == 0:
        default_cats = [
            ("Sprzedaż", "PRZYCHÓD"), ("Wynagrodzenie", "PRZYCHÓD"),
            ("Usługi", "PRZYCHÓD"), ("Zwrot", "PRZYCHÓD"), ("Inne", "PRZYCHÓD"),
            ("Paliwo", "WYDATEK"), ("Zakupy", "WYDATEK"),
            ("Rachunki/Opłaty", "WYDATEK"), ("Towar", "WYDATEK"),
            ("Amortyzacja liniowa", "AMORTYZACJA"), ("Amortyzacja jednorazowa", "AMORTYZACJA")
        ]
        cursor.executemany("INSERT INTO kategorie (nazwa, typ) VALUES (?, ?)", default_cats)

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ustawienia (
            key TEXT PRIMARY KEY,
            val TEXT
        )
    ''')

    conn.commit()
    conn.close()


def get_setting(key, default=""):
    try:
        with db() as conn:
            row = conn.execute("SELECT val FROM ustawienia WHERE key = ?", (key,)).fetchone()
        return row[0] if row else default
    except sqlite3.Error:
        return default


def set_setting(key, val):
    with db() as conn:
        conn.execute("INSERT OR REPLACE INTO ustawienia (key, val) VALUES (?, ?)", (key, str(val)))


# ---- kopie zapasowe --------------------------------------------------------
def create_backup(prefix, stamp):
    """Bezpieczna kopia bazy (API backup SQLite) do folderu kopie_zapasowe."""
    if not os.path.exists(DB_NAME):
        return None
    os.makedirs(BACKUP_DIR, exist_ok=True)
    dest = os.path.join(BACKUP_DIR, f"budzet_{prefix}_{stamp}.db")
    src = sqlite3.connect(DB_NAME)
    dst = sqlite3.connect(dest)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    return dest


def auto_backup():
    """Jedna automatyczna kopia dziennie, zachowuje ostatnie BACKUP_KEEP."""
    try:
        if not os.path.exists(DB_NAME):
            return
        stamp = datetime.now().strftime("%Y%m%d")
        target = os.path.join(BACKUP_DIR, f"budzet_auto_{stamp}.db")
        if os.path.exists(target):
            return
        create_backup("auto", stamp)
        autos = sorted(f for f in os.listdir(BACKUP_DIR) if f.startswith("budzet_auto_") and f.endswith(".db"))
        for old in autos[:-BACKUP_KEEP]:
            try:
                os.remove(os.path.join(BACKUP_DIR, old))
            except OSError:
                pass
    except Exception:
        pass   # kopia nigdy nie może zablokować uruchomienia programu


# ---- symbole ---------------------------------------------------------------
def generate_symbol(date_obj, mode=None, tag=None, sep=None):
    mode = mode or get_setting("symbol_mode", "MONTH")
    tag = tag or get_setting("symbol_tag", "MAG")
    sep = sep or get_setting("symbol_sep", "/")

    day_str = f"{date_obj.day():02d}"
    month_str = f"{date_obj.month():02d}"
    year_str = str(date_obj.year())

    def build(n):
        if mode == "DAY":
            return f"{n}{sep}{day_str}{sep}{month_str}{sep}{year_str}{sep}{tag}"
        if mode == "YEAR":
            return f"{n}{sep}{year_str}{sep}{tag}"
        return f"{n}{sep}{month_str}{sep}{year_str}{sep}{tag}"

    with db() as conn:
        cursor = conn.cursor()
        if mode == "DAY":
            cursor.execute("SELECT COUNT(*) FROM transakcje WHERE data = ?", (date_obj.toString("yyyy-MM-dd"),))
        elif mode == "YEAR":
            cursor.execute("SELECT COUNT(*) FROM transakcje WHERE strftime('%Y', data) = ?", (year_str,))
        else:
            cursor.execute("SELECT COUNT(*) FROM transakcje WHERE strftime('%m', data) = ? AND strftime('%Y', data) = ?",
                           (month_str, year_str))
        count = cursor.fetchone()[0] + 1
        # numer musi być unikalny (np. po usunięciu pozycji)
        while cursor.execute("SELECT 1 FROM transakcje WHERE symbol = ? LIMIT 1", (build(count),)).fetchone():
            count += 1
    return build(count)


def next_asset_symbol():
    prefix = f"ST/{datetime.now().year}/"
    with db() as conn:
        cursor = conn.cursor()
        n = cursor.execute("SELECT COUNT(*) FROM transakcje WHERE typ = 'AMORTYZACJA' AND symbol LIKE ?",
                           (prefix + "%",)).fetchone()[0] + 1
        while cursor.execute("SELECT 1 FROM transakcje WHERE symbol = ? LIMIT 1", (f"{prefix}{n:03d}",)).fetchone():
            n += 1
    return f"{prefix}{n:03d}"


def fetch_row(item_id):
    with db() as conn:
        r = conn.execute(
            "SELECT id, symbol, data, status, typ, kategoria, ilosc, cena_jedn, kwota, opis, sciezka_pliku "
            "FROM transakcje WHERE id = ?", (item_id,)).fetchone()
    return dict(zip(ROW_KEYS, r)) if r else None


# ----------------------------------------------------------------------------
#  NARZĘDZIA UI
# ----------------------------------------------------------------------------
def fmt(v):
    try:
        return f"{float(v):,.2f}".replace(",", "\u00a0").replace(".", ",")
    except (TypeError, ValueError):
        return "0,00"


def add_shadow(widget):
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setBlurRadius(18)
    shadow.setXOffset(0)
    shadow.setYOffset(3)
    shadow.setColor(QColor(0, 0, 0, 22))
    widget.setGraphicsEffect(shadow)


def vsep():
    s = QFrame()
    s.setObjectName("VSep")
    s.setFixedSize(1, 22)
    return s


class SortItem(QTableWidgetItem):
    """Element tabeli sortowany liczbowo (UserRole) zamiast alfabetycznie."""
    def __lt__(self, other):
        a = self.data(Qt.ItemDataRole.UserRole)
        b = other.data(Qt.ItemDataRole.UserRole)
        if a is not None and b is not None:
            try:
                return float(a) < float(b)
            except (TypeError, ValueError):
                pass
        return super().__lt__(other)


def num_item(value, text=None, color=None):
    item = SortItem(text if text is not None else str(value))
    item.setData(Qt.ItemDataRole.UserRole, float(value))
    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    if color:
        item.setForeground(QColor(color))
    return item


def make_ro_table(headers):
    t = QTableWidget()
    t.setColumnCount(len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
    t.setAlternatingRowColors(True)
    t.verticalHeader().setVisible(False)
    t.verticalHeader().setDefaultSectionSize(28)
    t.horizontalHeader().setStretchLastSection(True)
    return t


class ClickableCard(QFrame):
    """Karta pulpitu, którą można kliknąć (np. przejście do niezaksięgowanych)."""
    clicked = pyqtSignal()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class BarChart(QWidget):
    """Prosty wykres słupkowy: przychody vs wydatki z ostatnich miesięcy."""
    def __init__(self):
        super().__init__()
        self.data = []
        self.setMinimumHeight(190)

    def set_data(self, data):
        self.data = data
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(T("surface")))
        w, h = self.width(), self.height()
        left, right, top, bottom = 12, 12, 26, 26
        max_v = max([max(i, e) for _, i, e in self.data] + [0])
        if not self.data or max_v <= 0:
            p.setPen(QColor(T("muted")))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Brak danych do wyświetlenia")
            p.end()
            return

        base = h - bottom
        ch = base - top
        n = len(self.data)
        slot = (w - left - right) / n
        bw = min(30.0, slot * 0.3)

        p.setPen(QPen(QColor(T("border")), 1))
        p.drawLine(left, base, w - right, base)

        for i, (label, inc, exp) in enumerate(self.data):
            cx = left + slot * i + slot / 2
            hi = ch * inc / max_v
            he = ch * exp / max_v
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(T("pos")))
            p.drawRoundedRect(QRectF(cx - bw - 2, base - hi, bw, hi), 3, 3)
            p.setBrush(QColor(T("neg")))
            p.drawRoundedRect(QRectF(cx + 2, base - he, bw, he), 3, 3)
            p.setPen(QColor(T("muted")))
            p.drawText(QRectF(cx - slot / 2, base + 4, slot, 18), Qt.AlignmentFlag.AlignCenter, label)

        # legenda
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(T("pos")))
        p.drawRoundedRect(QRectF(left, 6, 10, 10), 2, 2)
        p.setBrush(QColor(T("neg")))
        p.drawRoundedRect(QRectF(left + 90, 6, 10, 10), 2, 2)
        p.setPen(QColor(T("text2")))
        p.drawText(QRectF(left + 14, 3, 76, 16), Qt.AlignmentFlag.AlignVCenter, "Przychody")
        p.drawText(QRectF(left + 104, 3, 120, 16), Qt.AlignmentFlag.AlignVCenter, "Wydatki / amort.")
        p.end()


# ----------------------------------------------------------------------------
#  CO NOWEGO (zakładka patchy)
# ----------------------------------------------------------------------------
CHANGELOG = [
    {
        "version": "2.1",
        "date": "2026-12-01",
        "title": "Nowy interfejs, nowy folder danych, szybsza praca z klawiatury i większa stabilność",
        "sections": [
            ("Nowy wygląd", [
                "<b>Całkowicie odświeżony interfejs</b> – nowa paleta (indygo), większa i czytelniejsza czcionka, zaokrąglone karty, "
                "wyższe wiersze tabel, spójne odstępy i wyraźna hierarchia elementów.",
                "<b>Ciemne menu boczne</b> z logo, pogrupowanymi sekcjami (nagłówki grup nie są klikalne) i wyraźnym podświetleniem aktywnego widoku.",
                "<b>Nowy nagłówek strony</b> – ścieżka nawigacji (okruszki) nad dużym tytułem widoku oraz stały przycisk "
                "<b>„+ Nowa operacja”</b> dostępny na każdej stronie.",
                "<b>Pasek narzędzi tabel</b> uporządkowany w grupy (edycja / księgowanie / dokumenty i eksport), główny przycisk „Dodaj” wyróżniony kolorem.",
                "<b>Zakładki księgowania</b> w formie nowoczesnych „pigułek”.",
                "<b>Karty pulpitu</b> z kolorowym akcentem. Karta „Niezaksięgowane pozycje” jest klikalna i przenosi od razu do listy do zaksięgowania.",
                "<b>Licznik w menu bocznym</b> – zawsze widać, ile pozycji czeka na zaksięgowanie; kliknięcie otwiera właściwą listę.",
                "Komunikat „Brak pozycji” z podpowiedzią, gdy filtry nic nie zwracają.",
                "<b>Walidacja w oknach dodawania/edycji</b> – błędy (brak symbolu, numeru, nazwy) pokazywane są czerwonym komunikatem w oknie, bez zbędnych wyskakujących okienek.",
            ]),
            ("Nawigacja i skróty", [
                "<b>Ctrl+1…9</b> – szybkie przełączanie widoków, <b>Ctrl+N</b> – nowa operacja, <b>F5</b> – odśwież, <b>Ctrl+D</b> – zmiana motywu "
                "(oprócz dotychczasowych Ctrl+F, Delete i dwukliku).",
                "<b>Przycisk „Ten miesiąc”</b> – jedno kliknięcie ustawia filtr na bieżący miesiąc i rok.",
                "<b>Suma zaznaczenia</b> – po zaznaczeniu wierszy pasek statusu pokazuje liczbę pozycji i ich łączną wartość.",
                "<b>Zapamiętywanie okna</b> – rozmiar i położenie okna są przywracane przy następnym uruchomieniu.",
            ]),
            ("Dane i lokalizacja", [
                "<b>Nowa lokalizacja danych</b> – baza, załączniki, kopie zapasowe, eksporty CSV i log błędów znajdują się w folderze "
                "<i>C:\\Users\\godap\\OneDrive\\Desktop\\SubiektGT</i>.",
                "<b>Bezpieczny start</b> – program sprawdza, czy folder istnieje, czy można w nim zapisywać i czy jest w nim plik "
                "<b>budzet.db</b>. W razie braku wyświetla czytelny komunikat i <b>nie tworzy po cichu pustej bazy</b>.",
                "<b>Jednorazowa migracja</b> – jeśli w nowym folderze nie ma bazy, a stara leży obok programu, program zaproponuje jej "
                "<b>skopiowanie</b> (razem z załącznikami). Oryginały pozostają nietknięte.",
                "Struktura bazy (<b>budzet.db</b>, tabele, kolumny) i format zapisu – <b>bez zmian</b>. Załączniki ze starymi ścieżkami "
                "są nadal odnajdywane po nazwie pliku w folderze <i>zalaczniki</i>.",
            ]),
            ("Stabilność", [
                "Każdy zapis do bazy jest wycofywany w razie błędu (brak połowicznych zapisów).",
                "Nieobsłużone wyjątki nie zamykają programu bez śladu – wyświetlany jest komunikat, a szczegóły trafiają do pliku <b>blad.log</b>.",
                "Zwiększony limit oczekiwania na bazę (przydatne przy synchronizacji OneDrive).",
            ]),
        ],
    },
    {
        "version": "2.0",
        "date": "2026-12-01",
        "title": "Duża aktualizacja: pulpit, motyw ciemny, bezpieczeństwo danych",
        "sections": [
            ("Nowości", [
                "<b>Pulpit startowy</b> – karty z podsumowaniem miesiąca i roku, wykres przychodów i wydatków z 6 miesięcy, największe kategorie wydatków oraz ostatnie operacje.",
                "<b>Motyw ciemny</b> – przełącznik „Motyw” w nagłówku oraz w Ustawieniach (wybór jest zapamiętywany).",
                "<b>Kopie zapasowe bazy</b> – automatyczna kopia raz dziennie przy starcie (ostatnie 15) oraz ręczna kopia w Ustawieniach. Kopie trafiają do folderu <i>kopie_zapasowe</i>.",
                "<b>Eksport do CSV</b> – przycisk „CSV” zapisuje aktualny widok tabeli (format gotowy do Excela).",
                "<b>Cofnij księgowanie</b> oraz <b>Otwórz załącznik</b> – nowe przyciski na pasku narzędzi.",
                "<b>Zaznaczanie wielu pozycji</b> – można hurtowo księgować, cofać księgowanie i usuwać.",
                "<b>Menu prawego przycisku myszy</b>, dwuklik = edycja, klawisz Delete = usuń, Ctrl+F = szukaj.",
                "<b>Wybór typu operacji</b> (Przychód / Wydatek) przy dodawaniu z list „Wszystkie operacje” i „Księgowanie”.",
                "Przycisk „Wyczyść filtry”, licznik pozycji pod tabelą, pasek statusu z informacją o bazie.",
                "Polski format kwot (1 234,56 zł) i daty w formularzach (dd.mm.rrrr).",
                "Walidacja formularzy: pusty symbol, kwota 0, powtórzony symbol (z możliwością potwierdzenia).",
                "Kategorie: blokada duplikatów i ostrzeżenie przy usuwaniu kategorii używanej w operacjach.",
                "Ta zakładka – <b>Co nowego (patche)</b>.",
            ]),
            ("Poprawki błędów", [
                "<b>Edycja pozycji zachowuje oryginalną datę</b> (wcześniej formularz podstawiał dzisiejszą datę).",
                "<b>Edycja środka trwałego nie kasuje już załącznika</b> i poprawnie odtwarza datę, metodę, nazwę, lokalizację i osobę.",
                "Edycja starych wpisów bez ceny jednostkowej nie zeruje już kwoty (cena jest wyliczana z wartości).",
                "Sortowanie kolumn ID, Szt., Cena i Wartość działa liczbowo (wcześniej 10 było przed 2).",
                "Symbole operacji są zawsze unikalne, także po usunięciu pozycji.",
                "Podgląd symbolu w Ustawieniach nie zapisuje już ustawień „po cichu” – zapis tylko przyciskiem.",
                "Historia raportów: wpis powstaje tylko przy faktycznym wydruku, a nie przy każdym odświeżeniu podglądu.",
                "„Drukuj” i „Podgląd” na liście używają filtrów tej listy (a nie ustawień ze strony Raporty).",
                "Wydruk: automatyczny podział na strony, powtarzany nagłówek tabeli, bezpieczne wyświetlanie znaków specjalnych w opisach.",
                "Komórki tabel nie wchodzą już w tryb edycji po dwukliku.",
                "Zestawienie miesięczne w Raportach odświeża się po każdej zmianie danych.",
                "Kategoria usunięta z listy nie zmienia się po cichu przy edycji starej pozycji.",
            ]),
            ("Dane i zgodność", [
                "Plik <b>budzet.db</b>, nazwy tabel, kolumn i folder <b>zalaczniki</b> – <b>bez zmian</b>. Wersja 2.0 odczytuje wszystkie dotychczasowe zapisy.",
                "Opis środka trwałego zawiera teraz dodatkowo stawkę (np. „Stawka: 20%”). Stare opisy są nadal poprawnie odczytywane.",
            ]),
        ],
    },
    {
        "version": "1.0",
        "date": "—",
        "title": "Wersja bazowa",
        "sections": [
            ("Funkcje", [
                "Ewidencja przychodów, wydatków i środków trwałych, księgowanie, kategorie, numeracja symboli, raporty i wydruki.",
            ]),
        ],
    },
]


def build_changelog_html():
    parts = [f"<h2 style='color:{ICON_COLOR}; margin-bottom:2px;'>Subiekt GT – Ewidencja Finansowa</h2>"
             f"<p style='margin-top:0;'>Aktualna wersja: <b>{APP_VERSION}</b></p>"]
    for rel in CHANGELOG:
        parts.append(f"<h3 style='color:{ICON_COLOR}; margin-bottom:2px;'>Wersja {rel['version']} "
                     f"<span style='font-weight:normal;'>({rel['date']})</span></h3>")
        parts.append(f"<p style='margin-top:0;'><i>{rel['title']}</i></p>")
        for name, items in rel["sections"]:
            parts.append(f"<p style='margin-bottom:2px;'><b>{name}</b></p><ul style='margin-top:0;'>")
            parts.extend(f"<li style='margin-bottom:3px;'>{i}</li>" for i in items)
            parts.append("</ul>")
        parts.append("<hr/>")
    return "".join(parts)


# ----------------------------------------------------------------------------
#  OKNA DIALOGOWE
# ----------------------------------------------------------------------------
class TransactionDialog(QDialog):
    def __init__(self, parent=None, transaction_type="PRZYCHÓD", is_edit=False,
                 initial_data=None, is_copy=False, choose_type=False):
        super().__init__(parent)
        self.transaction_type = transaction_type
        self.selected_file_path = ""
        self.is_edit = is_edit
        self.is_copy = is_copy
        self.initial_data = initial_data
        self.choose_type = choose_type and not is_edit and not is_copy

        if is_copy:
            title = f"Powiel pozycję -> Nowy {transaction_type}"
        elif is_edit:
            title = "Edycja Pozycji"
        else:
            title = f"Dodaj Pozycję - {transaction_type}"

        self.setWindowTitle(title)
        self.setMinimumWidth(500)

        self.init_ui()
        if self.initial_data:
            self.fill_data()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)

        head = QLabel(self.windowTitle())
        head.setObjectName("DialogTitle")
        layout.addWidget(head)

        form = QFormLayout()
        form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.type_input = None
        if self.choose_type:
            self.type_input = QComboBox()
            self.type_input.addItems(["WYDATEK", "PRZYCHÓD"])
            self.type_input.setCurrentText(self.transaction_type)
            self.type_input.currentTextChanged.connect(self.on_type_changed)

        self.symbol_input = QLineEdit()
        self.date_input = QDateEdit()
        self.date_input.setDisplayFormat("dd.MM.yyyy")
        self.date_input.setDate(QDate.currentDate())
        self.date_input.setCalendarPopup(True)
        self.date_input.dateChanged.connect(self.update_auto_symbol)

        if not self.is_edit or self.is_copy:
            self.symbol_input.setText(generate_symbol(self.date_input.date()))

        self.status_input = QComboBox()
        self.status_input.addItems(["Niezaksięgowana", "Zaksięgowana"])

        self.category_input = QComboBox()
        self.load_categories()

        self.qty_input = QSpinBox()
        self.qty_input.setRange(1, 99999)
        self.qty_input.setValue(1)
        self.qty_input.valueChanged.connect(self.calculate_total)

        self.unit_price_input = QDoubleSpinBox()
        self.unit_price_input.setRange(0.00, 999999.00)
        self.unit_price_input.setDecimals(2)
        self.unit_price_input.setSuffix(" zł")
        self.unit_price_input.valueChanged.connect(self.calculate_total)

        self.total_amount_label = QLabel("0,00 zł")
        self.total_amount_label.setObjectName("Accent")
        self.total_amount_label.setStyleSheet("font-size: 15px;")

        self.desc_input = QLineEdit()
        self.desc_input.setPlaceholderText("Nazwa / Kontrahent / Opis")

        self.btn_file = QPushButton("Wybierz plik...")
        self.btn_file.setIcon(icon(ICON_CLIP))
        self.btn_file.clicked.connect(self.select_file)
        self.file_label = QLabel("Brak")
        self.file_label.setObjectName("Muted")

        file_layout = QHBoxLayout()
        file_layout.addWidget(self.btn_file)
        file_layout.addWidget(self.file_label)
        file_layout.addStretch()

        if self.type_input:
            form.addRow("Typ operacji:", self.type_input)
        form.addRow("Symbol operacji:", self.symbol_input)
        form.addRow("Data:", self.date_input)
        form.addRow("Status:", self.status_input)
        form.addRow("Kategoria:", self.category_input)
        form.addRow("Ilość (szt.):", self.qty_input)
        form.addRow("Cena jedn. (zł):", self.unit_price_input)
        form.addRow("Wartość razem:", self.total_amount_label)
        form.addRow("Opis / Nazwa:", self.desc_input)
        form.addRow("Załącznik:", file_layout)

        layout.addLayout(form)
        layout.addSpacing(8)

        self.error_label = QLabel("")
        self.error_label.setObjectName("Error")
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        layout.addWidget(self.error_label)
        layout.addSpacing(8)

        btn_box = QHBoxLayout()
        self.btn_save = QPushButton("Zatwierdź i Zapisz")
        self.btn_save.setObjectName("PrimaryBtn")
        self.btn_save.setDefault(True)
        self.btn_save.clicked.connect(self.accept)

        btn_cancel = QPushButton("Anuluj")
        btn_cancel.clicked.connect(self.reject)

        btn_box.addStretch()
        btn_box.addWidget(btn_cancel)
        btn_box.addWidget(self.btn_save)
        layout.addLayout(btn_box)

    def show_error(self, text):
        self.error_label.setText("⚠ " + text)
        self.error_label.show()

    def on_type_changed(self, text):
        self.transaction_type = text
        self.load_categories()

    def load_categories(self):
        self.category_input.clear()
        with db() as conn:
            rows = conn.execute("SELECT nazwa FROM kategorie WHERE typ = ? ORDER BY nazwa ASC",
                                (self.transaction_type,)).fetchall()
        for r in rows:
            self.category_input.addItem(r[0])
        if self.category_input.count() == 0:
            self.category_input.addItem("Inne")

    def update_auto_symbol(self, qdate):
        if not self.is_edit or self.is_copy:
            self.symbol_input.setText(generate_symbol(qdate))

    def calculate_total(self):
        total = self.qty_input.value() * self.unit_price_input.value()
        self.total_amount_label.setText(f"{fmt(total)} zł")

    def fill_data(self):
        d = self.initial_data
        if not self.is_copy:
            self.symbol_input.setText(d.get("symbol") or "")
            qd = QDate.fromString(str(d.get("data") or ""), "yyyy-MM-dd")
            if qd.isValid():
                self.date_input.setDate(qd)   # zachowaj oryginalną datę przy edycji
        self.status_input.setCurrentText(d.get("status") or "Niezaksięgowana")

        cat = d.get("kategoria") or ""
        if cat and self.category_input.findText(cat) < 0:
            self.category_input.addItem(cat)   # kategoria mogła zostać usunięta z listy
        if cat:
            self.category_input.setCurrentText(cat)

        qty = int(d.get("ilosc") or 1)
        price = float(d.get("cena_jedn") or 0.0)
        kwota = float(d.get("kwota") or 0.0)
        if price == 0.0 and kwota > 0:       # stare wpisy bez ceny jednostkowej
            price = kwota / max(qty, 1)
        self.qty_input.setValue(qty)
        self.unit_price_input.setValue(price)
        self.calculate_total()
        self.desc_input.setText(d.get("opis") or "")
        if d.get("sciezka_pliku") and not self.is_copy:
            self.selected_file_path = d["sciezka_pliku"]
            self.file_label.setText(os.path.basename(self.selected_file_path))

    def select_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Wybierz plik", "", "Pliki (*.png *.jpg *.jpeg *.pdf)")
        if file_path:
            self.selected_file_path = file_path
            self.file_label.setText(os.path.basename(file_path))

    def accept(self):
        symbol = self.symbol_input.text().strip()
        if not symbol:
            self.show_error("Podaj symbol operacji.")
            self.symbol_input.setFocus()
            return
        if self.unit_price_input.value() <= 0:
            r = QMessageBox.question(self, "Kwota 0", "Cena jednostkowa wynosi 0,00 zł. Zapisać mimo to?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if r != QMessageBox.StandardButton.Yes:
                return
        exclude = self.initial_data.get("id") if (self.is_edit and self.initial_data) else None
        with db() as conn:
            if exclude:
                cnt = conn.execute("SELECT COUNT(*) FROM transakcje WHERE symbol = ? AND id != ?",
                                   (symbol, exclude)).fetchone()[0]
            else:
                cnt = conn.execute("SELECT COUNT(*) FROM transakcje WHERE symbol = ?", (symbol,)).fetchone()[0]
        if cnt:
            r = QMessageBox.question(self, "Powtórzony symbol",
                                     f"Symbol „{symbol}” już istnieje w ewidencji. Zapisać mimo to?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if r != QMessageBox.StandardButton.Yes:
                return
        super().accept()

    def get_data(self):
        qty = self.qty_input.value()
        price = self.unit_price_input.value()
        return {
            "symbol": self.symbol_input.text().strip(),
            "data": self.date_input.date().toString("yyyy-MM-dd"),
            "status": self.status_input.currentText(),
            "typ": self.transaction_type,
            "kategoria": self.category_input.currentText(),
            "ilosc": qty,
            "cena_jedn": price,
            "kwota": qty * price,
            "opis": self.desc_input.text(),
            "sciezka_pliku": self.selected_file_path
        }


ASSET_DESC_RE = re.compile(
    r"^(.*?)\s*\(Lokalizacja:\s*(.*?),\s*Odp:\s*(.*?)(?:,\s*Stawka:\s*([\d.,]+)\s*%)?\)\s*$", re.S)


class AssetDialog(QDialog):
    def __init__(self, parent=None, is_edit=False, initial_data=None, is_copy=False):
        super().__init__(parent)
        self.is_edit = is_edit
        self.is_copy = is_copy
        self.initial_data = initial_data
        self.selected_file_path = ""

        if is_copy:
            title = "Powiel Środek Trwały"
        elif is_edit:
            title = "Edycja Środka Trwałego (Amortyzacja)"
        else:
            title = "Nowy Środek Trwały / Amortyzacja"

        self.setWindowTitle(title)
        self.setMinimumWidth(540)

        self.init_ui()
        if self.initial_data:
            self.fill_data()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(24, 22, 24, 20)

        header_lbl = QLabel("Karta Środka Trwałego i Amortyzacji")
        header_lbl.setObjectName("DialogTitle")
        main_layout.addWidget(header_lbl)

        form = QFormLayout()
        form.setSpacing(11)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.inv_num_input = QLineEdit()
        self.inv_num_input.setText(next_asset_symbol())

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("np. Krzesło biurowe / Komputer")

        self.date_input = QDateEdit()
        self.date_input.setDisplayFormat("dd.MM.yyyy")
        self.date_input.setDate(QDate.currentDate())
        self.date_input.setCalendarPopup(True)

        self.method_input = QComboBox()
        self.method_input.addItems(["Amortyzacja liniowa", "Amortyzacja degresywna", "Jednorazowa (nisko-cenne)"])

        self.rate_input = QDoubleSpinBox()
        self.rate_input.setRange(0.0, 100.0)
        self.rate_input.setValue(20.0)
        self.rate_input.setSuffix(" %")

        self.val_input = QDoubleSpinBox()
        self.val_input.setRange(0.0, 999999.0)
        self.val_input.setDecimals(2)
        self.val_input.setSuffix(" zł")
        self.val_input.setValue(1500.0)

        self.location_input = QLineEdit()
        self.location_input.setPlaceholderText("np. Biuro / Magazyn")

        self.person_input = QLineEdit()
        self.person_input.setPlaceholderText("Osoba odpowiedzialna")

        self.btn_file = QPushButton("Wybierz dokument...")
        self.btn_file.setIcon(icon(ICON_CLIP))
        self.btn_file.clicked.connect(self.select_file)
        self.file_label = QLabel("Brak pliku")
        self.file_label.setObjectName("Muted")

        file_layout = QHBoxLayout()
        file_layout.addWidget(self.btn_file)
        file_layout.addWidget(self.file_label)
        file_layout.addStretch()

        form.addRow("Nr inwentarzowy:", self.inv_num_input)
        form.addRow("Nazwa środka:", self.name_input)
        form.addRow("Data przyjęcia:", self.date_input)
        form.addRow("Metoda amortyzacji:", self.method_input)
        form.addRow("Stawka roczna:", self.rate_input)
        form.addRow("Wartość początkowa:", self.val_input)
        form.addRow("Lokalizacja:", self.location_input)
        form.addRow("Osoba odpowiedzialna:", self.person_input)
        form.addRow("Dokument zakupu:", file_layout)

        main_layout.addLayout(form)
        main_layout.addSpacing(8)

        self.error_label = QLabel("")
        self.error_label.setObjectName("Error")
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        main_layout.addWidget(self.error_label)
        main_layout.addSpacing(8)

        btn_box = QHBoxLayout()
        self.btn_save = QPushButton("Zatwierdź i Zapisz")
        self.btn_save.setObjectName("PrimaryBtn")
        self.btn_save.setDefault(True)
        self.btn_save.clicked.connect(self.accept)

        btn_cancel = QPushButton("Anuluj")
        btn_cancel.clicked.connect(self.reject)

        btn_box.addStretch()
        btn_box.addWidget(btn_cancel)
        btn_box.addWidget(self.btn_save)
        main_layout.addLayout(btn_box)

    def show_error(self, text):
        self.error_label.setText("⚠ " + text)
        self.error_label.show()

    def select_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Wybierz dokument", "", "Pliki (*.png *.jpg *.jpeg *.pdf)")
        if file_path:
            self.selected_file_path = file_path
            self.file_label.setText(os.path.basename(file_path))

    def fill_data(self):
        d = self.initial_data
        if not self.is_copy:
            self.inv_num_input.setText(d.get("symbol") or "")
            qd = QDate.fromString(str(d.get("data") or ""), "yyyy-MM-dd")
            if qd.isValid():
                self.date_input.setDate(qd)

        method = d.get("kategoria") or ""
        if method and self.method_input.findText(method) < 0:
            self.method_input.addItem(method)
        if method:
            self.method_input.setCurrentText(method)

        self.val_input.setValue(float(d.get("kwota") or 0.0))

        opis = d.get("opis") or ""
        m = ASSET_DESC_RE.match(opis)
        if m:
            self.name_input.setText(m.group(1).strip())
            self.location_input.setText(m.group(2).strip())
            self.person_input.setText(m.group(3).strip())
            if m.group(4):
                try:
                    self.rate_input.setValue(float(m.group(4).replace(",", ".")))
                except ValueError:
                    pass
        else:
            self.name_input.setText(opis)

        if d.get("sciezka_pliku") and not self.is_copy:
            self.selected_file_path = d["sciezka_pliku"]
            self.file_label.setText(os.path.basename(self.selected_file_path))

    def accept(self):
        if not self.inv_num_input.text().strip():
            self.show_error("Podaj numer inwentarzowy.")
            self.inv_num_input.setFocus()
            return
        if not self.name_input.text().strip():
            self.show_error("Podaj nazwę środka trwałego.")
            self.name_input.setFocus()
            return
        if self.val_input.value() <= 0:
            r = QMessageBox.question(self, "Wartość 0", "Wartość początkowa wynosi 0,00 zł. Zapisać mimo to?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if r != QMessageBox.StandardButton.Yes:
                return
        super().accept()

    def get_data(self):
        status = "Zaksięgowana"
        if self.is_edit and self.initial_data and self.initial_data.get("status"):
            status = self.initial_data["status"]   # edycja nie zmienia statusu księgowania
        opis = (f"{self.name_input.text().strip()} (Lokalizacja: {self.location_input.text()}, "
                f"Odp: {self.person_input.text()}, Stawka: {self.rate_input.value():g}%)")
        return {
            "symbol": self.inv_num_input.text().strip(),
            "data": self.date_input.date().toString("yyyy-MM-dd"),
            "status": status,
            "typ": "AMORTYZACJA",
            "kategoria": self.method_input.currentText(),
            "ilosc": 1,
            "cena_jedn": self.val_input.value(),
            "kwota": self.val_input.value(),
            "opis": opis,
            "sciezka_pliku": self.selected_file_path
        }


# ----------------------------------------------------------------------------
#  GŁÓWNE OKNO
# ----------------------------------------------------------------------------
class BudgetApp(QMainWindow):
    NAV_ORDER = ["dashboard", "all", "income", "expense", "asset", "accounting",
                 "reports", "printed", "settings", "categories", "changelog"]

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"Subiekt GT – Ewidencja Finansowa  v{APP_VERSION}")
        self.resize(1440, 880)
        self.setMinimumSize(1100, 680)
        self.pages = {}
        self.current_page_key = "dashboard"

        self.init_ui()
        self.load_all_data()
        self.refresh_extra()
        self.tree.setCurrentItem(self.item_dashboard)
        self.show_page("dashboard", "Przegląd > Pulpit")

        QShortcut(QKeySequence("Ctrl+F"), self).activated.connect(self.focus_search)
        self.setup_shortcuts()
        self.restore_window_state()

    # ------------------------------------------------------------------ UI
    def add_group(self, text):
        node = QTreeWidgetItem(self.tree, [text.upper()])
        node.setFlags(Qt.ItemFlag.NoItemFlags)    # nagłówek grupy - nieklikalny
        f = node.font(0)
        f.setPointSizeF(8.5)
        f.setBold(True)
        node.setFont(0, f)
        return node

    def add_node(self, parent, text, svg, color, key=None, path=None):
        node = QTreeWidgetItem(parent, [text])
        node.setIcon(0, make_svg_icon(svg, color))
        if key:
            node.setData(0, Qt.ItemDataRole.UserRole, (key, path))
        return node

    def init_ui(self):
        main_widget = QWidget()
        main_widget.setObjectName("PageBg")
        self.setCentralWidget(main_widget)
        main_layout = QHBoxLayout(main_widget)
        main_layout.setContentsMargins(12, 12, 12, 8)
        main_layout.setSpacing(12)

        # ---------------- menu boczne
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(264)

        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(12, 16, 12, 14)
        sidebar_layout.setSpacing(10)

        brand = QHBoxLayout()
        brand.setSpacing(10)
        logo = QLabel("S")
        logo.setObjectName("Logo")
        logo.setFixedSize(36, 36)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        name = QLabel("Subiekt GT")
        name.setObjectName("SideBrand")
        sub = QLabel("Ewidencja finansowa")
        sub.setObjectName("SideSub")
        brand_text.addWidget(name)
        brand_text.addWidget(sub)
        brand.addWidget(logo)
        brand.addLayout(brand_text)
        brand.addStretch()
        sidebar_layout.addLayout(brand)
        sidebar_layout.addSpacing(6)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setRootIsDecorated(False)
        self.tree.setIndentation(8)

        cat_overview = self.add_group("Przegląd")
        self.item_dashboard = self.add_node(cat_overview, "Pulpit", ICON_DASH, SIDE_ICON,
                                            "dashboard", "Przegląd > Pulpit")

        cat_finance = self.add_group("Finanse i Rozrachunki")
        self.add_node(cat_finance, "Wszystkie operacje", ICON_LIST, SIDE_ICON,
                      "all", "Finanse i Rozrachunki > Wszystkie operacje")
        self.add_node(cat_finance, "Przychody (Wpłaty)", ICON_INCOME, "#10b981",
                      "income", "Finanse i Rozrachunki > Przychody (Wpłaty)")
        self.add_node(cat_finance, "Rozchody (Wypłaty)", ICON_EXPENSE, "#ef4444",
                      "expense", "Finanse i Rozrachunki > Rozchody (Wypłaty)")
        self.add_node(cat_finance, "Amortyzacja (Środki Trwałe)", ICON_ASSET, SIDE_ICON,
                      "asset", "Finanse i Rozrachunki > Amortyzacja (Środki Trwałe)")
        self.add_node(cat_finance, "Księgowanie", ICON_CHECK, SIDE_ICON,
                      "accounting", "Finanse i Rozrachunki > Księgowanie")

        cat_reports = self.add_group("Raporty")
        self.add_node(cat_reports, "Drukowanie raportów", ICON_PRINT, SIDE_ICON,
                      "reports", "Raporty > Drukowanie raportów")
        self.add_node(cat_reports, "Wydrukowane raporty", ICON_FOLDER, SIDE_ICON,
                      "printed", "Raporty > Wydrukowane raporty")

        cat_settings = self.add_group("Ustawienia Systemowe")
        self.add_node(cat_settings, "Symbole / Numeracja / Kopie", ICON_SETTINGS, SIDE_ICON,
                      "settings", "Ustawienia Systemowe > Symbole / Numeracja / Kopie")
        self.add_node(cat_settings, "Kategorie i Typy", ICON_FOLDER, SIDE_ICON,
                      "categories", "Ustawienia Systemowe > Kategorie i Typy")

        cat_info = self.add_group("Informacje")
        self.add_node(cat_info, "Co nowego (patche)", ICON_INFO, SIDE_ICON,
                      "changelog", "Informacje > Co nowego (patche)")

        self.tree.expandAll()
        self.tree.itemClicked.connect(self.on_tree_item_clicked)
        sidebar_layout.addWidget(self.tree, 1)

        self.btn_pending = QPushButton("")
        self.btn_pending.setObjectName("PendingBtn")
        self.btn_pending.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_pending.setToolTip("Przejdź do listy niezaksięgowanych pozycji")
        self.btn_pending.clicked.connect(self.go_pending)
        sidebar_layout.addWidget(self.btn_pending)

        ver_lbl = QLabel(f"Wersja {APP_VERSION}   •   Ctrl+1…9 – szybka nawigacja")
        ver_lbl.setObjectName("SideVersion")
        ver_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sidebar_layout.addWidget(ver_lbl)
        main_layout.addWidget(sidebar)

        # ---------------- prawa część
        right_container = QWidget()
        right_container.setObjectName("PageBg")
        right_layout = QVBoxLayout(right_container)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(12)

        self.subtle_header = QFrame()
        self.subtle_header.setObjectName("SubtleHeader")
        add_shadow(self.subtle_header)

        header_layout = QHBoxLayout(self.subtle_header)
        header_layout.setContentsMargins(18, 10, 14, 10)
        header_layout.setSpacing(8)

        titles = QVBoxLayout()
        titles.setSpacing(0)
        self.header_crumb = QLabel("")
        self.header_crumb.setObjectName("Crumb")
        self.header_title = QLabel("")
        self.header_title.setObjectName("PageTitle")
        titles.addWidget(self.header_crumb)
        titles.addWidget(self.header_title)

        self.btn_quick_add = QPushButton("+  Nowa operacja")
        self.btn_quick_add.setObjectName("PrimaryBtn")
        self.btn_quick_add.setToolTip("Dodaj nową pozycję (Ctrl+N)")
        self.btn_quick_add.clicked.connect(self.quick_add)

        self.btn_theme = QPushButton("◐ Motyw")
        self.btn_theme.setToolTip("Przełącz motyw jasny / ciemny (Ctrl+D)")
        self.btn_theme.clicked.connect(lambda: self.set_theme("dark" if CURRENT_THEME == "light" else "light"))

        header_layout.addLayout(titles)
        header_layout.addStretch()
        header_layout.addWidget(self.btn_theme)
        header_layout.addWidget(self.btn_quick_add)

        right_layout.addWidget(self.subtle_header)

        self.content_area = QStackedWidget()

        # --- strony tabelaryczne
        self.page_all = QWidget()
        self.page_income = QWidget()
        self.page_expense = QWidget()
        self.page_asset = QWidget()
        self.page_accounting_container = QWidget()

        self.setup_table_page(self.page_all, "ALL", "ALL")
        self.setup_table_page(self.page_income, "PRZYCHÓD", "ALL")
        self.setup_table_page(self.page_expense, "WYDATEK", "ALL")
        self.setup_table_page(self.page_asset, "AMORTYZACJA", "ALL")

        acc_layout = QVBoxLayout(self.page_accounting_container)
        acc_layout.setContentsMargins(0, 0, 0, 0)
        self.acc_tabs = QTabWidget()
        self.acc_tabs.setDocumentMode(True)

        self.tab_acc_all = QWidget()
        self.tab_acc_ok = QWidget()
        self.tab_acc_pending = QWidget()

        self.setup_table_page(self.tab_acc_all, "ALL", "ALL")
        self.setup_table_page(self.tab_acc_ok, "ALL", "Zaksięgowana")
        self.setup_table_page(self.tab_acc_pending, "ALL", "Niezaksięgowana")

        self.acc_tabs.addTab(self.tab_acc_all, "Wszystkie wpisy")
        self.acc_tabs.addTab(self.tab_acc_ok, "Zaksięgowane")
        self.acc_tabs.addTab(self.tab_acc_pending, "Niezaksięgowane")
        self.acc_tabs.currentChanged.connect(self.on_accounting_tab_changed)
        acc_layout.addWidget(self.acc_tabs)

        # --- pozostałe strony
        self.page_dashboard = QWidget()
        self.page_reports = QWidget()
        self.page_printed_reports = QWidget()
        self.page_settings = QWidget()
        self.page_categories = QWidget()
        self.page_changelog = QWidget()
        for p in (self.page_dashboard, self.page_reports, self.page_printed_reports,
                  self.page_settings, self.page_categories, self.page_changelog):
            p.setObjectName("PageBg")

        self.setup_dashboard_page(self.page_dashboard)
        self.setup_reports_page(self.page_reports)
        self.setup_printed_reports_page(self.page_printed_reports)
        self.setup_settings_page(self.page_settings)
        self.setup_categories_page(self.page_categories)
        self.setup_changelog_page(self.page_changelog)

        self.pages = {
            "dashboard": self.page_dashboard, "all": self.page_all, "income": self.page_income,
            "expense": self.page_expense, "asset": self.page_asset,
            "accounting": self.page_accounting_container, "reports": self.page_reports,
            "printed": self.page_printed_reports, "settings": self.page_settings,
            "categories": self.page_categories, "changelog": self.page_changelog,
        }
        for w in self.pages.values():
            self.content_area.addWidget(w)

        right_layout.addWidget(self.content_area, 1)
        main_layout.addWidget(right_container, 1)

        # pasek statusu
        self.statusBar().showMessage("Gotowe", 3000)
        info = QLabel(f"Baza: {DB_NAME}   |   v{APP_VERSION}")
        self.statusBar().addPermanentWidget(info)

    # ------------------------------------------------------------ nawigacja
    ACC_TITLES = [
        "Finanse i Rozrachunki > Księgowanie > Wszystkie wpisy",
        "Finanse i Rozrachunki > Księgowanie > Zaksięgowane",
        "Finanse i Rozrachunki > Księgowanie > Niezaksięgowane",
    ]

    def set_header(self, path):
        parts = [p.strip() for p in path.split(">")]
        self.header_title.setText(parts[-1])
        self.header_crumb.setText("  ›  ".join(parts[:-1]))

    def on_accounting_tab_changed(self, index):
        if self.current_page_key == "accounting":
            self.set_header(self.ACC_TITLES[index])
        self.load_all_data()

    def on_tree_item_clicked(self, item, column):
        data = item.data(0, Qt.ItemDataRole.UserRole)
        if data is not None:
            key, path = data
            self.show_page(key, path)

    def show_page(self, key, path):
        self.current_page_key = key
        self.content_area.setCurrentWidget(self.pages[key])
        if key == "accounting":
            self.set_header(self.ACC_TITLES[self.acc_tabs.currentIndex()])
        else:
            self.set_header(path)

        if key in ("all", "income", "expense", "asset", "accounting"):
            self.load_all_data()
        elif key == "printed":
            self.load_printed_reports()
        elif key == "dashboard":
            self.refresh_dashboard()
        elif key == "reports":
            self.load_monthly_summaries()
        elif key == "settings":
            self.refresh_settings_info()

    def go_to(self, key):
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            for j in range(top.childCount()):
                child = top.child(j)
                data = child.data(0, Qt.ItemDataRole.UserRole)
                if data and data[0] == key:
                    self.tree.setCurrentItem(child)
                    self.show_page(*data)
                    return

    def go_pending(self):
        self.acc_tabs.setCurrentIndex(2)
        self.go_to("accounting")

    def current_controls(self):
        w = self.content_area.currentWidget()
        if w is self.page_accounting_container:
            w = self.acc_tabs.currentWidget()
        return getattr(w, "controls", None)

    def focus_search(self):
        ctrls = self.current_controls()
        if ctrls:
            ctrls["search"].setFocus()
            ctrls["search"].selectAll()

    def quick_add(self):
        ctrls = self.current_controls()
        if ctrls and ctrls.get("btn_add"):
            ctrls["btn_add"].click()
        else:
            self.open_add_dialog("WYDATEK", True)

    def setup_shortcuts(self):
        for i, key in enumerate(self.NAV_ORDER[:9], start=1):
            QShortcut(QKeySequence(f"Ctrl+{i}"), self).activated.connect(lambda k=key: self.go_to(k))
        QShortcut(QKeySequence("Ctrl+N"), self).activated.connect(self.quick_add)
        QShortcut(QKeySequence("F5"), self).activated.connect(self.refresh_all)
        QShortcut(QKeySequence("Ctrl+D"), self).activated.connect(
            lambda: self.set_theme("dark" if CURRENT_THEME == "light" else "light"))

    def set_current_month(self, page_widget):
        c = page_widget.controls
        today = QDate.currentDate()
        for w in (c["month"], c["year"]):
            w.blockSignals(True)
        c["month"].setCurrentIndex(today.month())
        c["year"].setCurrentText(str(today.year()))
        for w in (c["month"], c["year"]):
            w.blockSignals(False)
        self.load_all_data()

    def restore_window_state(self):
        try:
            geo = get_setting("window_geometry", "")
            if geo:
                self.restoreGeometry(QByteArray.fromHex(geo.encode("ascii")))
        except Exception:
            pass

    def closeEvent(self, event):
        try:
            set_setting("window_geometry", bytes(self.saveGeometry().toHex()).decode("ascii"))
        except Exception:
            pass
        super().closeEvent(event)

    def set_theme(self, name):
        if name == CURRENT_THEME:
            return
        set_setting("theme", name)
        apply_theme(QApplication.instance(), name)
        self.theme_combo.blockSignals(True)
        idx = self.theme_combo.findData(name)
        if idx >= 0:
            self.theme_combo.setCurrentIndex(idx)
        self.theme_combo.blockSignals(False)
        self.refresh_all()

    def notify(self, text):
        self.statusBar().showMessage(text, 5000)

    # --------------------------------------------------------------- PULPIT
    def make_card(self, title, color, target=None):
        card = ClickableCard()
        card.setObjectName("Card")
        card.setStyleSheet(f"#Card {{ border-left: 4px solid {color}; }}")
        add_shadow(card)
        if target:
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            card.setToolTip("Kliknij, aby przejść do listy")
            card.clicked.connect(target)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(2)
        t = QLabel(title)
        t.setObjectName("CardTitle")
        v = QLabel("0,00 zł")
        v.setStyleSheet("font-size: 22px; font-weight: bold;")
        s = QLabel("")
        s.setObjectName("Muted")
        lay.addWidget(t)
        lay.addWidget(v)
        lay.addWidget(s)
        return card, v, s

    def setup_dashboard_page(self, page):
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self.dash = {}
        row1 = QHBoxLayout()
        row1.setSpacing(12)
        row2 = QHBoxLayout()
        row2.setSpacing(12)
        defs1 = [("m_inc", "Przychody – bieżący miesiąc", "#10b981", None),
                 ("m_exp", "Wydatki i amortyzacja – bieżący miesiąc", "#ef4444", None),
                 ("m_bal", "Bilans – bieżący miesiąc", "#6366f1", None),
                 ("pending", "Niezaksięgowane pozycje", "#f59e0b", self.go_pending)]
        defs2 = [("y_inc", "Przychody – bieżący rok", "#10b981", None),
                 ("y_exp", "Wydatki i amortyzacja – bieżący rok", "#ef4444", None),
                 ("y_bal", "Bilans – bieżący rok", "#6366f1", None),
                 ("y_cnt", "Liczba operacji w roku", "#94a3b8", None)]
        for row, defs in ((row1, defs1), (row2, defs2)):
            for key, title, color, target in defs:
                card, v, s = self.make_card(title, color, target)
                self.dash[key] = (v, s)
                row.addWidget(card)
        layout.addLayout(row1)
        layout.addLayout(row2)

        mid = QHBoxLayout()
        mid.setSpacing(12)

        box_chart = QGroupBox("Ostatnie 6 miesięcy")
        bl = QVBoxLayout(box_chart)
        self.chart = BarChart()
        bl.addWidget(self.chart)
        mid.addWidget(box_chart, 3)

        box_top = QGroupBox("Największe kategorie wydatków (bieżący rok)")
        tl = QVBoxLayout(box_top)
        self.dash_top_table = make_ro_table(["Kategoria", "Suma (zł)"])
        tl.addWidget(self.dash_top_table)
        mid.addWidget(box_top, 2)
        layout.addLayout(mid, 3)

        box_recent = QGroupBox("Ostatnie operacje")
        rl = QVBoxLayout(box_recent)
        self.dash_recent_table = make_ro_table(["Data", "Symbol", "Typ", "Kategoria", "Kwota (zł)", "Opis"])
        self.dash_recent_table.setColumnWidth(0, 90)
        self.dash_recent_table.setColumnWidth(1, 120)
        self.dash_recent_table.setColumnWidth(2, 100)
        self.dash_recent_table.setColumnWidth(3, 140)
        self.dash_recent_table.setColumnWidth(4, 100)
        rl.addWidget(self.dash_recent_table)
        layout.addWidget(box_recent, 3)

    def refresh_dashboard(self):
        today = QDate.currentDate()
        ym = today.toString("yyyy-MM")
        y = today.toString("yyyy")
        first = today.addMonths(-5)
        start = f"{first.year():04d}-{first.month():02d}"

        with db() as conn:
            cur = conn.cursor()
            month_rows = cur.execute(
                "SELECT typ, COALESCE(SUM(kwota),0), COUNT(*) FROM transakcje "
                "WHERE strftime('%Y-%m', data) = ? GROUP BY typ", (ym,)).fetchall()
            year_rows = cur.execute(
                "SELECT typ, COALESCE(SUM(kwota),0), COUNT(*) FROM transakcje "
                "WHERE strftime('%Y', data) = ? GROUP BY typ", (y,)).fetchall()
            pend = cur.execute(
                "SELECT COUNT(*), COALESCE(SUM(kwota),0) FROM transakcje WHERE status = 'Niezaksięgowana'").fetchone()
            hist = cur.execute(
                "SELECT strftime('%Y-%m', data), typ, COALESCE(SUM(kwota),0) FROM transakcje "
                "WHERE strftime('%Y-%m', data) >= ? GROUP BY 1, 2", (start,)).fetchall()
            top = cur.execute(
                "SELECT kategoria, SUM(kwota) FROM transakcje WHERE strftime('%Y', data) = ? "
                "AND typ IN ('WYDATEK','AMORTYZACJA') GROUP BY kategoria ORDER BY 2 DESC LIMIT 6", (y,)).fetchall()
            recent = cur.execute(
                "SELECT data, symbol, typ, kategoria, kwota, opis FROM transakcje "
                "ORDER BY data DESC, id DESC LIMIT 7").fetchall()

        def split(rows):
            inc = sum(r[1] for r in rows if r[0] == "PRZYCHÓD")
            exp = sum(r[1] for r in rows if r[0] != "PRZYCHÓD")
            cnt = sum(r[2] for r in rows)
            return inc, exp, cnt

        m_inc, m_exp, m_cnt = split(month_rows)
        y_inc, y_exp, y_cnt = split(year_rows)

        def put(key, text, color=None, sub=""):
            v, s = self.dash[key]
            v.setText(text)
            v.setStyleSheet(f"font-size: 22px; font-weight: bold; color: {color or T('text')};")
            s.setText(sub)

        put("m_inc", f"{fmt(m_inc)} zł", T("pos"), MONTHS[today.month()])
        put("m_exp", f"{fmt(m_exp)} zł", T("neg"), MONTHS[today.month()])
        put("m_bal", f"{fmt(m_inc - m_exp)} zł", T("pos") if m_inc - m_exp >= 0 else T("neg"), f"Operacji: {m_cnt}")
        put("pending", f"{pend[0]}", T("pending_fg") if pend[0] else T("text"), f"Wartość: {fmt(pend[1])} zł")
        put("y_inc", f"{fmt(y_inc)} zł", T("pos"), f"Rok {y}")
        put("y_exp", f"{fmt(y_exp)} zł", T("neg"), f"Rok {y}")
        put("y_bal", f"{fmt(y_inc - y_exp)} zł", T("pos") if y_inc - y_exp >= 0 else T("neg"), f"Rok {y}")
        put("y_cnt", f"{y_cnt}", None, f"Rok {y}")

        # licznik w menu bocznym
        if pend[0]:
            self.btn_pending.setText(f"●  {pend[0]} do zaksięgowania")
            self.btn_pending.setStyleSheet("color: #fbbf24;")
        else:
            self.btn_pending.setText("✓  Wszystko zaksięgowane")
            self.btn_pending.setStyleSheet("color: #34d399;")

        agg = {}
        for k, typ, s in hist:
            d = agg.setdefault(k, [0.0, 0.0])
            d[0 if typ == "PRZYCHÓD" else 1] += s
        chart = []
        for i in range(5, -1, -1):
            d = today.addMonths(-i)
            k = f"{d.year():04d}-{d.month():02d}"
            vals = agg.get(k, [0.0, 0.0])
            chart.append((f"{MONTHS_SHORT[d.month() - 1]} {str(d.year())[2:]}", vals[0], vals[1]))
        self.chart.set_data(chart)

        t = self.dash_top_table
        t.setRowCount(0)
        for i, (cat, s) in enumerate(top):
            t.insertRow(i)
            t.setItem(i, 0, QTableWidgetItem(str(cat)))
            t.setItem(i, 1, num_item(s, fmt(s), T("neg")))

        t = self.dash_recent_table
        t.setRowCount(0)
        for i, (data, symbol, typ, kat, kwota, opis) in enumerate(recent):
            t.insertRow(i)
            t.setItem(i, 0, QTableWidgetItem(str(data)))
            t.setItem(i, 1, QTableWidgetItem(symbol or ""))
            t.setItem(i, 2, QTableWidgetItem(typ))
            t.setItem(i, 3, QTableWidgetItem(kat))
            t.setItem(i, 4, num_item(kwota, fmt(kwota), T("pos") if typ == "PRZYCHÓD" else T("neg")))
            t.setItem(i, 5, QTableWidgetItem(opis or ""))

    # --------------------------------------------------------- CO NOWEGO
    def setup_changelog_page(self, page):
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        box = QGroupBox("Historia zmian i patche")
        bl = QVBoxLayout(box)
        self.changelog_view = QTextEdit()
        self.changelog_view.setReadOnly(True)
        self.changelog_view.setHtml(build_changelog_html())
        bl.addWidget(self.changelog_view)
        layout.addWidget(box)

    # ------------------------------------------------------ STRONY TABEL
    def setup_table_page(self, page_widget, filter_type, filter_status="ALL"):
        layout = QVBoxLayout(page_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        action_bar = QFrame()
        action_bar.setObjectName("TableActionBar")
        bar_layout = QVBoxLayout(action_bar)
        bar_layout.setContentsMargins(12, 10, 12, 10)
        bar_layout.setSpacing(8)

        row1 = QHBoxLayout()
        row1.setSpacing(6)

        def mk(text, svg, color=ICON_COLOR, tip=""):
            b = QPushButton(" " + text)
            b.setIcon(make_svg_icon(svg, color))
            if tip:
                b.setToolTip(tip)
            return b

        btn_add = QPushButton("+  Dodaj")
        btn_add.setObjectName("PrimaryBtn")
        btn_add.setToolTip("Dodaj nową pozycję (Ctrl+N)")
        btn_copy = mk("Powiel", ICON_COPY, tip="Utwórz nową pozycję na bazie zaznaczonej")
        btn_edit = mk("Popraw", ICON_EDIT, tip="Edytuj zaznaczoną pozycję (dwuklik)")
        btn_delete = mk("Usuń", ICON_DELETE, "#ef4444", tip="Usuń zaznaczone pozycje (Delete)")
        btn_post = mk("Zaksięguj", ICON_CHECK, "#10b981", tip="Oznacz zaznaczone pozycje jako zaksięgowane")
        btn_unpost = mk("Cofnij księg.", ICON_UNDO, tip="Cofnij księgowanie zaznaczonych pozycji")
        btn_attach = mk("Załącznik", ICON_CLIP, tip="Otwórz załączony plik")
        btn_preview = mk("Podgląd", ICON_PREVIEW)
        btn_print = mk("Drukuj", ICON_PRINT)
        btn_export = mk("CSV", ICON_EXPORT, tip="Eksportuj widok do pliku CSV (Excel)")

        groups = [
            (btn_add, btn_copy, btn_edit, btn_delete),
            (btn_post, btn_unpost),
            (btn_attach, btn_preview, btn_print, btn_export),
        ]
        for gi, grp in enumerate(groups):
            if gi:
                row1.addSpacing(4)
                row1.addWidget(vsep())
                row1.addSpacing(4)
            for b in grp:
                row1.addWidget(b)
        row1.addStretch()
        bar_layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(8)
        lbl_m = QLabel("Miesiąc:")
        lbl_m.setObjectName("Muted")
        row2.addWidget(lbl_m)
        month_filter = QComboBox()
        month_filter.addItems(MONTHS)
        month_filter.setCurrentIndex(0)
        row2.addWidget(month_filter)

        lbl_y = QLabel("Rok:")
        lbl_y.setObjectName("Muted")
        row2.addWidget(lbl_y)
        year_filter = QComboBox()
        year_filter.addItem("(dowolny)")
        curr_year = QDate.currentDate().year()
        for y in range(curr_year - 3, curr_year + 3):
            year_filter.addItem(str(y))
        year_filter.setCurrentText("(dowolny)")
        row2.addWidget(year_filter)

        btn_now = mk("Ten miesiąc", ICON_DASH, tip="Ustaw filtr na bieżący miesiąc i rok")
        btn_now.clicked.connect(lambda: self.set_current_month(page_widget))
        row2.addWidget(btn_now)

        search_input = QLineEdit()
        search_input.setPlaceholderText("🔍  Szukaj w symbolu, kategorii, opisie... (Ctrl+F)")
        search_input.setMinimumWidth(280)
        search_input.setClearButtonEnabled(True)
        row2.addWidget(search_input, 1)

        btn_reset = mk("Wyczyść filtry", ICON_CLEAR)
        row2.addWidget(btn_reset)
        bar_layout.addLayout(row2)

        layout.addWidget(action_bar)

        table = QTableWidget()
        table.setColumnCount(10)
        table.setHorizontalHeaderLabels(["ID", "Symbol / Nr", "Data", "Status", "Typ", "Kategoria",
                                         "Szt.", "Cena jedn.", "Wartość (zł)", "Opis / Szczegóły"])
        table.setSortingEnabled(True)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setAlternatingRowColors(True)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        table.verticalHeader().setDefaultSectionSize(30)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        table.horizontalHeader().setStretchLastSection(True)
        table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

        for col, w in enumerate([50, 130, 95, 120, 110, 130, 55, 100, 115]):
            table.setColumnWidth(col, w)

        layout.addWidget(table, 1)

        summary_box = QFrame()
        summary_box.setObjectName("SummaryBox")
        summary_layout = QHBoxLayout(summary_box)
        summary_layout.setContentsMargins(14, 8, 14, 8)

        lbl_inc = QLabel("Przychody: 0,00 zł")
        lbl_exp = QLabel("Rozchody: 0,00 zł")
        lbl_bal = QLabel("Bilans: 0,00 zł")
        lbl_cnt = QLabel("Pozycji: 0")
        lbl_cnt.setObjectName("Muted")
        for lbl in (lbl_inc, lbl_exp, lbl_bal):
            lbl.setStyleSheet("font-weight: bold; font-size: 13px;")

        summary_layout.addWidget(lbl_inc)
        summary_layout.addSpacing(24)
        summary_layout.addWidget(lbl_exp)
        summary_layout.addSpacing(24)
        summary_layout.addWidget(lbl_bal)
        summary_layout.addStretch()
        summary_layout.addWidget(lbl_cnt)

        layout.addWidget(summary_box)

        page_widget.controls = {
            "month": month_filter, "year": year_filter, "search": search_input,
            "table": table, "lbl_inc": lbl_inc, "lbl_exp": lbl_exp, "lbl_bal": lbl_bal,
            "lbl_cnt": lbl_cnt, "filter_type": filter_type, "filter_status": filter_status,
            "btn_add": btn_add
        }

        if filter_type == "AMORTYZACJA":
            btn_add.clicked.connect(lambda: self.open_add_asset_dialog())
        else:
            default_t = filter_type if filter_type != "ALL" else "WYDATEK"
            choose = (filter_type == "ALL")
            btn_add.clicked.connect(lambda: self.open_add_dialog(default_t, choose))

        btn_copy.clicked.connect(lambda: self.copy_item(table))
        btn_edit.clicked.connect(lambda: self.edit_item(table))
        btn_delete.clicked.connect(lambda: self.delete_transactions(table))
        btn_post.clicked.connect(lambda: self.set_status(table, "Zaksięgowana"))
        btn_unpost.clicked.connect(lambda: self.set_status(table, "Niezaksięgowana"))
        btn_attach.clicked.connect(lambda: self.open_attachment(table))
        btn_export.clicked.connect(lambda: self.export_csv(table))
        btn_preview.clicked.connect(lambda: self.show_print_preview(
            month_filter.currentText(), year_filter.currentText(), filter_type, filter_status))
        btn_print.clicked.connect(lambda: self.print_report(
            month_filter.currentText(), year_filter.currentText(), filter_type, filter_status))
        btn_reset.clicked.connect(lambda: self.reset_filters(page_widget))

        month_filter.currentIndexChanged.connect(self.load_all_data)
        year_filter.currentIndexChanged.connect(self.load_all_data)
        search_input.textChanged.connect(self.load_all_data)
        table.itemSelectionChanged.connect(lambda: self.update_row_pointers(table))
        table.doubleClicked.connect(lambda *_: self.edit_item(table))
        table.customContextMenuRequested.connect(lambda pos: self.show_context_menu(table, pos))

        sc = QShortcut(QKeySequence("Delete"), table)
        sc.setContext(Qt.ShortcutContext.WidgetShortcut)
        sc.activated.connect(lambda: self.delete_transactions(table))

    def reset_filters(self, page_widget):
        c = page_widget.controls
        for w in (c["month"], c["year"], c["search"]):
            w.blockSignals(True)
        c["month"].setCurrentIndex(0)
        c["year"].setCurrentText("(dowolny)")
        c["search"].clear()
        for w in (c["month"], c["year"], c["search"]):
            w.blockSignals(False)
        self.load_all_data()

    def show_context_menu(self, table, pos):
        item = table.itemAt(pos)
        if item is None:
            return
        if not item.isSelected():
            table.selectRow(item.row())
        menu = QMenu(self)
        a_edit = menu.addAction(icon(ICON_EDIT), "Popraw")
        a_copy = menu.addAction(icon(ICON_COPY), "Powiel")
        menu.addSeparator()
        a_post = menu.addAction(icon(ICON_CHECK, "#10b981"), "Zaksięguj")
        a_unpost = menu.addAction(icon(ICON_UNDO), "Cofnij księgowanie")
        a_attach = menu.addAction(icon(ICON_CLIP), "Otwórz załącznik")
        menu.addSeparator()
        a_del = menu.addAction(icon(ICON_DELETE, "#ef4444"), "Usuń")
        chosen = menu.exec(table.viewport().mapToGlobal(pos))
        if chosen == a_edit:
            self.edit_item(table)
        elif chosen == a_copy:
            self.copy_item(table)
        elif chosen == a_post:
            self.set_status(table, "Zaksięgowana")
        elif chosen == a_unpost:
            self.set_status(table, "Niezaksięgowana")
        elif chosen == a_attach:
            self.open_attachment(table)
        elif chosen == a_del:
            self.delete_transactions(table)

    def update_row_pointers(self, table):
        selected_rows = table.selectionModel().selectedRows()
        selected = {r.row() for r in selected_rows}
        for r in range(table.rowCount()):
            item = QTableWidgetItem()
            item.setText("▶" if r in selected else "")
            table.setVerticalHeaderItem(r, item)
        if selected:
            total = 0.0
            for r in selected:
                it = table.item(r, 8)
                v = it.data(Qt.ItemDataRole.UserRole) if it else None
                total += float(v) if v is not None else 0.0
            self.statusBar().showMessage(
                f"Zaznaczono: {len(selected)}   |   Suma wartości: {fmt(total)} zł", 0)

    # -------------------------------------------------- operacje na danych
    def selected_ids(self, table, msg=None):
        ids = []
        for idx in table.selectionModel().selectedRows():
            it = table.item(idx.row(), 0)
            if it:
                try:
                    ids.append(int(it.text()))
                except ValueError:
                    pass
        if not ids and msg:
            QMessageBox.information(self, "Informacja", msg)
        return ids

    def store_attachment(self, path):
        if not path:
            return ""
        if os.path.normcase(os.path.abspath(path)).startswith(os.path.normcase(os.path.abspath(ATTACHMENTS_DIR))):
            return path
        os.makedirs(ATTACHMENTS_DIR, exist_ok=True)
        filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{os.path.basename(path)}"
        dest = os.path.join(ATTACHMENTS_DIR, filename)
        shutil.copy(path, dest)
        return dest

    def insert_transaction(self, data, saved_path):
        with db() as conn:
            conn.execute('''
                INSERT INTO transakcje (symbol, data, status, typ, kategoria, ilosc, cena_jedn, kwota, opis, sciezka_pliku)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (data["symbol"], data["data"], data["status"], data["typ"], data["kategoria"], data["ilosc"],
                  data["cena_jedn"], data["kwota"], data["opis"], saved_path))

    def open_add_dialog(self, default_type, choose_type=False):
        dialog = TransactionDialog(self, default_type, choose_type=choose_type)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            data = dialog.get_data()
            self.insert_transaction(data, self.store_attachment(data["sciezka_pliku"]))
            self.refresh_all()
            self.notify("Dodano pozycję.")

    def open_add_asset_dialog(self):
        dialog = AssetDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            data = dialog.get_data()
            self.insert_transaction(data, self.store_attachment(data["sciezka_pliku"]))
            self.refresh_all()
            self.notify("Dodano środek trwały.")

    def make_dialog(self, row, is_edit=False, is_copy=False):
        if row["typ"] == "AMORTYZACJA":
            return AssetDialog(self, is_edit=is_edit, initial_data=row, is_copy=is_copy)
        return TransactionDialog(self, transaction_type=row["typ"], is_edit=is_edit,
                                 initial_data=row, is_copy=is_copy)

    def copy_item(self, table):
        ids = self.selected_ids(table, "Wskaż pozycję do powielenia.")
        if not ids:
            return
        row = fetch_row(ids[0])
        if not row:
            return
        dialog = self.make_dialog(row, is_edit=False, is_copy=True)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            data = dialog.get_data()
            self.insert_transaction(data, self.store_attachment(data["sciezka_pliku"]))
            self.refresh_all()
            self.notify("Powielono pozycję.")

    def edit_item(self, table):
        ids = self.selected_ids(table, "Wskaż pozycję do edycji.")
        if not ids:
            return
        item_id = ids[0]
        row = fetch_row(item_id)
        if not row:
            return
        dialog = self.make_dialog(row, is_edit=True)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            data = dialog.get_data()
            saved_path = self.store_attachment(data["sciezka_pliku"])
            with db() as conn:
                conn.execute('''
                    UPDATE transakcje
                    SET symbol=?, data=?, status=?, kategoria=?, ilosc=?, cena_jedn=?, kwota=?, opis=?, sciezka_pliku=?
                    WHERE id=?
                ''', (data["symbol"], data["data"], data["status"], data["kategoria"], data["ilosc"],
                      data["cena_jedn"], data["kwota"], data["opis"], saved_path, item_id))
            self.refresh_all()
            self.notify(f"Zapisano zmiany (id {item_id}).")

    def set_status(self, table, status):
        ids = self.selected_ids(table, "Wskaż pozycję." if status == "Niezaksięgowana"
                                else "Wskaż pozycję do zaksięgowania.")
        if not ids:
            return
        with db() as conn:
            conn.executemany("UPDATE transakcje SET status = ? WHERE id = ?", [(status, i) for i in ids])
        self.refresh_all()
        self.notify(f"{'Zaksięgowano' if status == 'Zaksięgowana' else 'Cofnięto księgowanie'}: {len(ids)} poz.")

    def delete_transactions(self, table):
        ids = self.selected_ids(table, "Wskaż pozycję do usunięcia.")
        if not ids:
            return
        text = f"Czy usunąć pozycję id {ids[0]}?" if len(ids) == 1 else f"Czy usunąć zaznaczone pozycje ({len(ids)})?"
        reply = QMessageBox.question(self, "Usuwanie", text,
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            with db() as conn:
                conn.executemany("DELETE FROM transakcje WHERE id = ?", [(i,) for i in ids])
            self.refresh_all()
            self.notify(f"Usunięto pozycji: {len(ids)}.")

    def open_attachment(self, table):
        ids = self.selected_ids(table, "Wskaż pozycję z załącznikiem.")
        if not ids:
            return
        row = fetch_row(ids[0])
        path = (row or {}).get("sciezka_pliku") or ""
        if not path:
            QMessageBox.information(self, "Załącznik", "Ta pozycja nie ma załącznika.")
            return
        if not os.path.exists(path):
            alt = os.path.join(ATTACHMENTS_DIR, os.path.basename(path))
            if os.path.exists(alt):
                path = alt
            else:
                QMessageBox.warning(self, "Załącznik", f"Nie znaleziono pliku:\n{path}")
                return
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def export_csv(self, table):
        if table.rowCount() == 0:
            QMessageBox.information(self, "Eksport", "Brak danych do eksportu.")
            return
        default = os.path.join(BASE_DIR, f"eksport_{datetime.now().strftime('%Y%m%d_%H%M')}.csv")
        path, _ = QFileDialog.getSaveFileName(self, "Zapisz CSV", default, "Pliki CSV (*.csv)")
        if not path:
            return
        headers = [table.horizontalHeaderItem(c).text() for c in range(table.columnCount())]
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f, delimiter=";")
                w.writerow(headers)
                for r in range(table.rowCount()):
                    out = []
                    for c in range(table.columnCount()):
                        it = table.item(r, c)
                        if it is None:
                            out.append("")
                            continue
                        v = it.data(Qt.ItemDataRole.UserRole)
                        if v is not None and c in (0, 6):
                            out.append(str(int(float(v))))
                        elif v is not None:
                            out.append(f"{float(v):.2f}".replace(".", ","))
                        else:
                            out.append(it.text())
                    w.writerow(out)
            self.notify(f"Wyeksportowano {table.rowCount()} wierszy: {path}")
        except OSError as e:
            QMessageBox.warning(self, "Eksport", f"Nie udało się zapisać pliku:\n{e}")

    # ---------------------------------------------------- ładowanie tabel
    def refresh_all(self):
        self.load_all_data()
        self.refresh_extra()

    def refresh_extra(self):
        self.refresh_dashboard()
        self.load_monthly_summaries()
        self.load_printed_reports()

    def load_all_data(self):
        pages = [self.page_all, self.page_income, self.page_expense, self.page_asset,
                 self.tab_acc_all, self.tab_acc_ok, self.tab_acc_pending]
        for p in pages:
            if hasattr(p, 'controls'):
                self.load_page_data(p.controls)

    def load_page_data(self, ctrls):
        month_idx = ctrls["month"].currentIndex()
        year = ctrls["year"].currentText()
        search = ctrls["search"].text().lower().strip()
        filter_type = ctrls["filter_type"]
        filter_status = ctrls["filter_status"]

        query = "SELECT id, symbol, data, status, typ, kategoria, ilosc, cena_jedn, kwota, opis FROM transakcje WHERE 1=1"
        params = []

        if filter_type != "ALL":
            query += " AND typ = ?"
            params.append(filter_type)
        if filter_status != "ALL":
            query += " AND status = ?"
            params.append(filter_status)
        if month_idx > 0:
            query += " AND strftime('%m', data) = ?"
            params.append(f"{month_idx:02d}")
        if year != "(dowolny)":
            query += " AND strftime('%Y', data) = ?"
            params.append(year)
        query += " ORDER BY data DESC, id DESC"

        with db() as conn:
            rows = conn.execute(query, params).fetchall()

        table = ctrls["table"]
        table.setSortingEnabled(False)
        table.setRowCount(0)
        total_income = 0.0
        total_expense = 0.0
        shown = 0

        for row_data in rows:
            opis = str(row_data[9]).lower() if row_data[9] else ""
            kategoria = str(row_data[5]).lower()
            symbol = str(row_data[1]).lower() if row_data[1] else ""
            status = row_data[3] or ""

            if search and (search not in opis and search not in kategoria
                           and search not in symbol and search not in status.lower()):
                continue

            row_idx = table.rowCount()
            table.insertRow(row_idx)
            shown += 1

            typ = row_data[4]
            kwota = row_data[8] or 0.0

            if typ == "PRZYCHÓD":
                total_income += kwota
            elif typ in ("WYDATEK", "AMORTYZACJA"):
                total_expense += kwota

            is_pending = (status == "Niezaksięgowana")

            for col_idx, value in enumerate(row_data):
                if col_idx in (0, 6):
                    item = num_item(value or 0, str(value if value is not None else ""))
                elif col_idx in (7, 8):
                    item = num_item(value or 0, fmt(value or 0))
                else:
                    item = QTableWidgetItem(str(value) if value is not None else "")
                    item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

                if is_pending:
                    item.setForeground(QColor(T("pending_fg")))
                    item.setBackground(QColor(T("pending_bg")))
                else:
                    if col_idx == 8:
                        item.setForeground(QColor(T("pos")) if typ == "PRZYCHÓD" else QColor(T("neg")))
                    elif col_idx == 3:
                        item.setForeground(QColor(T("pos")))

                table.setItem(row_idx, col_idx, item)

        table.setSortingEnabled(True)

        balance = total_income - total_expense
        ctrls["lbl_inc"].setText(f"Przychody: {fmt(total_income)} zł")
        ctrls["lbl_inc"].setStyleSheet(f"font-weight: bold; font-size: 13px; color: {T('pos')};")
        ctrls["lbl_exp"].setText(f"Rozchody / Amortyzacja: {fmt(total_expense)} zł")
        ctrls["lbl_exp"].setStyleSheet(f"font-weight: bold; font-size: 13px; color: {T('neg')};")
        ctrls["lbl_bal"].setText(f"Bilans: {fmt(balance)} zł")
        ctrls["lbl_bal"].setStyleSheet(
            f"font-weight: bold; font-size: 13px; color: {T('pos') if balance >= 0 else T('neg')};")
        if shown:
            ctrls["lbl_cnt"].setText(f"Pozycji: {shown}")
        else:
            ctrls["lbl_cnt"].setText("Brak pozycji – zmień filtry lub dodaj nową (Ctrl+N)")

        self.update_row_pointers(table)

    # ------------------------------------------------------------- RAPORTY
    def setup_printed_reports_page(self, page_widget):
        layout = QVBoxLayout(page_widget)
        layout.setContentsMargins(0, 0, 0, 0)

        box = QGroupBox("Rejestr Wydrukowanych Raportów")
        box_layout = QVBoxLayout()
        box_layout.setContentsMargins(12, 12, 12, 12)

        self.printed_reports_table = QTableWidget()
        self.printed_reports_table.setColumnCount(4)
        self.printed_reports_table.setHorizontalHeaderLabels(["ID", "Data Wydruku", "Okres / Zakres", "Liczba Pozycji"])
        self.printed_reports_table.setSortingEnabled(True)
        self.printed_reports_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.printed_reports_table.setAlternatingRowColors(True)
        self.printed_reports_table.verticalHeader().setDefaultSectionSize(30)
        self.printed_reports_table.horizontalHeader().setStretchLastSection(True)

        box_layout.addWidget(self.printed_reports_table)
        box.setLayout(box_layout)
        layout.addWidget(box)

    def load_printed_reports(self):
        with db() as conn:
            rows = conn.execute("SELECT id, data_wydruku, okres, liczba_pozycji FROM historia_raportow "
                                "ORDER BY id DESC").fetchall()

        t = self.printed_reports_table
        t.setSortingEnabled(False)
        t.setRowCount(0)
        for row_idx, r in enumerate(rows):
            t.insertRow(row_idx)
            for c_idx, val in enumerate(r):
                if c_idx in (0, 3):
                    item = num_item(val, str(val))
                else:
                    item = QTableWidgetItem(str(val))
                t.setItem(row_idx, c_idx, item)
        t.setSortingEnabled(True)

    def setup_reports_page(self, page_widget):
        layout = QVBoxLayout(page_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        box = QGroupBox("Drukuj zestawienie zbiorcze / raport")
        box_layout = QVBoxLayout()
        box_layout.setContentsMargins(16, 16, 16, 16)
        box_layout.setSpacing(10)

        type_row = QHBoxLayout()
        type_row.addWidget(QLabel("Rodzaj raportu:"))
        self.report_type_combo = QComboBox()
        self.report_type_combo.addItem("Całe raporty (WSZ)", "ALL")
        self.report_type_combo.addItem("Tylko Amortyzacja (AMOR)", "AMORTYZACJA")
        self.report_type_combo.addItem("Tylko Przychody (PRZ)", "PRZYCHÓD")
        self.report_type_combo.addItem("Tylko Rozchody (ROZ)", "WYDATEK")
        self.report_type_combo.addItem("Księgowanie (KSIG)", "KSIG")
        type_row.addWidget(self.report_type_combo)
        type_row.addStretch()
        box_layout.addLayout(type_row)

        ctrl_layout = QHBoxLayout()
        ctrl_layout.setSpacing(8)
        ctrl_layout.addWidget(QLabel("Miesiąc:"))
        self.report_month = QComboBox()
        self.report_month.addItems(MONTHS)
        self.report_month.setCurrentIndex(0)
        ctrl_layout.addWidget(self.report_month)

        ctrl_layout.addWidget(QLabel("Rok:"))
        self.report_year = QComboBox()
        self.report_year.addItem("(dowolny)")
        curr_year = QDate.currentDate().year()
        for y in range(curr_year - 3, curr_year + 3):
            self.report_year.addItem(str(y))
        self.report_year.setCurrentText("(dowolny)")
        ctrl_layout.addWidget(self.report_year)

        btn_preview = QPushButton(" Podgląd Wydruku")
        btn_preview.setIcon(icon(ICON_PREVIEW))
        btn_preview.clicked.connect(self.trigger_print_preview)

        btn_generate = QPushButton(" Drukuj Zestawienie")
        btn_generate.setObjectName("PrimaryBtn")
        btn_generate.setIcon(icon(ICON_PRINT, T("sel_text")))
        btn_generate.clicked.connect(self.trigger_print)

        ctrl_layout.addWidget(btn_preview)
        ctrl_layout.addWidget(btn_generate)
        ctrl_layout.addStretch()

        box_layout.addLayout(ctrl_layout)
        box.setLayout(box_layout)
        layout.addWidget(box)

        box_summaries = QGroupBox("Zestawienia bilansowe miesięczne (Wydatki / Przychody / Bilans)")
        sum_layout = QVBoxLayout()
        sum_layout.setContentsMargins(12, 12, 12, 12)

        self.summary_table = QTableWidget()
        self.summary_table.setColumnCount(4)
        self.summary_table.setHorizontalHeaderLabels(["Miesiąc / Rok", "Przychody (zł)", "Wydatki/Amortyzacja (zł)", "Bilans (zł)"])
        self.summary_table.setSortingEnabled(True)
        self.summary_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.summary_table.setAlternatingRowColors(True)
        self.summary_table.verticalHeader().setDefaultSectionSize(30)
        self.summary_table.horizontalHeader().setStretchLastSection(True)

        sum_layout.addWidget(self.summary_table)
        box_summaries.setLayout(sum_layout)
        layout.addWidget(box_summaries, 1)

        self.load_monthly_summaries()

    def load_monthly_summaries(self):
        with db() as conn:
            rows = conn.execute("""
                SELECT strftime('%Y-%m', data) as ym, typ, SUM(kwota)
                FROM transakcje
                GROUP BY ym, typ
                ORDER BY ym DESC
            """).fetchall()

        data_dict = {}
        for ym, typ, sum_val in rows:
            if ym not in data_dict:
                data_dict[ym] = {"PRZ": 0.0, "WYD": 0.0}
            if typ == "PRZYCHÓD":
                data_dict[ym]["PRZ"] += sum_val or 0
            else:
                data_dict[ym]["WYD"] += sum_val or 0

        t = self.summary_table
        t.setSortingEnabled(False)
        t.setRowCount(0)
        for row_idx, (ym, vals) in enumerate(sorted(data_dict.items(), reverse=True)):
            t.insertRow(row_idx)
            bal = vals['PRZ'] - vals['WYD']
            t.setItem(row_idx, 0, QTableWidgetItem(str(ym)))
            t.setItem(row_idx, 1, num_item(vals['PRZ'], fmt(vals['PRZ']), T("pos")))
            t.setItem(row_idx, 2, num_item(vals['WYD'], fmt(vals['WYD']), T("neg")))
            t.setItem(row_idx, 3, num_item(bal, fmt(bal), T("pos") if bal >= 0 else T("neg")))
        t.setSortingEnabled(True)

    def trigger_print_preview(self):
        self.show_print_preview(self.report_month.currentText(), self.report_year.currentText(),
                                self.report_type_combo.currentData(), "ALL")

    def trigger_print(self):
        self.print_report(self.report_month.currentText(), self.report_year.currentText(),
                          self.report_type_combo.currentData(), "ALL")

    # ------------------------------------------------------------- WYDRUKI
    def fetch_report_rows(self, month_name, year, filter_type, filter_status="ALL"):
        month_idx = MONTHS.index(month_name) if month_name in MONTHS else 0

        query = "SELECT id, symbol, data, status, typ, kategoria, ilosc, cena_jedn, kwota, opis FROM transakcje WHERE 1=1"
        params = []

        if filter_type not in ("KSIG", "ALL"):
            query += " AND typ = ?"
            params.append(filter_type)
        if filter_status != "ALL":
            query += " AND status = ?"
            params.append(filter_status)
        if month_idx > 0:
            query += " AND strftime('%m', data) = ?"
            params.append(f"{month_idx:02d}")
        if year != "(dowolny)":
            query += " AND strftime('%Y', data) = ?"
            params.append(year)
        query += " ORDER BY data ASC, id ASC"

        with db() as conn:
            return conn.execute(query, params).fetchall()

    def build_report_html(self, rows, month_name, year, filter_type, filter_status="ALL"):
        esc = htmllib.escape
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M')
        type_names = {"ALL": "Wszystkie operacje", "PRZYCHÓD": "Przychody", "WYDATEK": "Rozchody",
                      "AMORTYZACJA": "Amortyzacja (środki trwałe)", "KSIG": "Księgowanie"}
        type_label = type_names.get(filter_type, filter_type)
        if filter_status != "ALL":
            type_label += f" – {filter_status.lower()}"
        month_txt = month_name if month_name != "(dowolny)" else "wszystkie miesiące"
        year_txt = year if year != "(dowolny)" else "wszystkie lata"

        total_inc = sum((r[8] or 0) for r in rows if r[4] == "PRZYCHÓD")
        total_exp = sum((r[8] or 0) for r in rows if r[4] in ("WYDATEK", "AMORTYZACJA"))
        balance = total_inc - total_exp

        cell = "border: 1px solid #cbd5e1; padding: 3px 4px;"
        th = "border: 1px solid #cbd5e1; padding: 4px; background-color: #f1f5f9; color: #3730a3;"

        html = f"""
        <div style="font-family: 'Segoe UI', Tahoma, sans-serif; font-size: 8pt; color: #333;">
            <b>PRZEDSIĘBIORSTWO / EWIDENCJA FINANSOWA</b><br/>
            Dokument: RAPORT FINANSOWY ({esc(type_label)}) | Data wydruku: {now_str} | System: Subiekt GT
        </div>
        <div style="text-align: center; border-bottom: 2px solid #4f46e5; margin-top: 8px; margin-bottom: 8px;">
            <h2 style="margin: 0; color: #4f46e5; font-size: 13pt;">ZESTAWIENIE OPERACJI FINANSOWYCH</h2>
            <p style="color: #555; font-size: 8pt; margin-top: 3px;">Okres: {esc(month_txt)} {esc(year_txt)} | Pozycji: {len(rows)}</p>
        </div>
        <table width="100%" cellspacing="0" cellpadding="0" style="border-collapse: collapse; font-family: 'Segoe UI', Tahoma, sans-serif; font-size: 8pt;">
            <thead>
                <tr>
                    <th style="{th}" align="left">Symbol / Nr</th>
                    <th style="{th}" align="left">Data</th>
                    <th style="{th}" align="left">Status</th>
                    <th style="{th}" align="left">Typ</th>
                    <th style="{th}" align="left">Kategoria</th>
                    <th style="{th}" align="right">Szt.</th>
                    <th style="{th}" align="right">Cena jedn.</th>
                    <th style="{th}" align="right">Wartość (zł)</th>
                    <th style="{th}" align="left">Opis / Szczegóły</th>
                </tr>
            </thead>
            <tbody>
        """
        if not rows:
            html += f'<tr><td colspan="9" style="{cell}" align="center">Brak pozycji dla wybranych kryteriów.</td></tr>'
        for r in rows:
            st_color = "#dc2626; font-weight: bold" if r[3] == "Niezaksięgowana" else "#059669"
            html += f"""
                <tr>
                    <td style="{cell}">{esc(str(r[1] or ''))}</td>
                    <td style="{cell}">{esc(str(r[2]))}</td>
                    <td style="{cell} color: {st_color};">{esc(str(r[3] or ''))}</td>
                    <td style="{cell}">{esc(str(r[4]))}</td>
                    <td style="{cell}">{esc(str(r[5]))}</td>
                    <td style="{cell}" align="right">{r[6] if r[6] is not None else ''}</td>
                    <td style="{cell}" align="right">{fmt(r[7] or 0)}</td>
                    <td style="{cell}" align="right">{fmt(r[8] or 0)}</td>
                    <td style="{cell}">{esc(str(r[9] or ''))}</td>
                </tr>
            """
        html += "</tbody></table>"

        html += f"""
        <br/>
        <table width="100%" cellspacing="0" cellpadding="0" style="font-family: 'Segoe UI', Tahoma, sans-serif; font-size: 9pt;">
            <tr>
                <td width="60%"></td>
                <td width="40%">
                    <table width="100%" cellspacing="0" cellpadding="0" style="border-collapse: collapse;">
                        <tr><td style="{cell} font-weight: bold;">Suma Przychody:</td><td style="{cell} font-weight: bold; color: #059669;" align="right">{fmt(total_inc)} zł</td></tr>
                        <tr><td style="{cell} font-weight: bold;">Suma Rozchody / Amortyzacja:</td><td style="{cell} font-weight: bold; color: #dc2626;" align="right">{fmt(total_exp)} zł</td></tr>
                        <tr><td style="{cell} font-weight: bold;">Bilans końcowy:</td><td style="{cell} font-weight: bold;" align="right">{fmt(balance)} zł</td></tr>
                    </table>
                </td>
            </tr>
        </table>
        """
        return html

    def paint_html(self, printer, html):
        doc = QTextDocument()
        doc.setDefaultFont(QFont("Segoe UI", 8))
        doc.setHtml(html)
        print_fn = getattr(doc, "print", None) or getattr(doc, "print_")
        print_fn(printer)   # automatyczny podział na strony

    def make_printer(self):
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setPageMargins(QMarginsF(12, 12, 12, 12), QPageLayout.Unit.Millimeter)
        return printer

    def show_print_preview(self, month_name, year, filter_type="ALL", filter_status="ALL"):
        rows = self.fetch_report_rows(month_name, year, filter_type, filter_status)
        html = self.build_report_html(rows, month_name, year, filter_type, filter_status)
        printer = self.make_printer()
        preview = QPrintPreviewDialog(printer, self)
        preview.setWindowTitle("Podgląd Wydruku Dokumentu")
        preview.resize(960, 760)
        preview.paintRequested.connect(lambda p: self.paint_html(p, html))
        preview.exec()

    def print_report(self, month_name, year, filter_type="ALL", filter_status="ALL"):
        rows = self.fetch_report_rows(month_name, year, filter_type, filter_status)
        html = self.build_report_html(rows, month_name, year, filter_type, filter_status)
        printer = self.make_printer()
        dialog = QPrintDialog(printer, self)
        if dialog.exec() == QPrintDialog.DialogCode.Accepted:
            self.paint_html(printer, html)
            okres_str = f"{month_name} {year} [{filter_type}"
            okres_str += f"/{filter_status}]" if filter_status != "ALL" else "]"
            with db() as conn:
                conn.execute("INSERT INTO historia_raportow (data_wydruku, okres, liczba_pozycji) VALUES (?, ?, ?)",
                             (datetime.now().strftime('%Y-%m-%d %H:%M'), okres_str, len(rows)))
            self.load_printed_reports()
            self.notify(f"Wydrukowano raport ({len(rows)} poz.).")

    # ----------------------------------------------------------- KATEGORIE
    def setup_categories_page(self, page_widget):
        layout = QHBoxLayout(page_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(15)

        box_cats = QGroupBox("Zarządzanie Kategoriami i Typami")
        box_layout = QVBoxLayout(box_cats)
        box_layout.setContentsMargins(16, 16, 16, 16)
        box_layout.setSpacing(10)

        type_select_layout = QHBoxLayout()
        type_select_layout.addWidget(QLabel("Typ docelowy:"))
        self.cat_type_combo = QComboBox()
        self.cat_type_combo.addItems(["PRZYCHÓD", "WYDATEK", "AMORTYZACJA"])
        type_select_layout.addWidget(self.cat_type_combo)
        type_select_layout.addStretch()
        box_layout.addLayout(type_select_layout)

        self.list_cats = QListWidget()
        self.list_cats.setAlternatingRowColors(True)
        box_layout.addWidget(self.list_cats)

        input_layout = QHBoxLayout()
        self.input_cat_name = QLineEdit()
        self.input_cat_name.setPlaceholderText("Nazwa nowej kategorii...")
        self.input_cat_name.returnPressed.connect(self.add_custom_category)
        btn_add_cat = QPushButton(" Dodaj kategorię")
        btn_add_cat.setIcon(icon(ICON_ADD))
        btn_add_cat.clicked.connect(self.add_custom_category)
        input_layout.addWidget(self.input_cat_name)
        input_layout.addWidget(btn_add_cat)
        box_layout.addLayout(input_layout)

        btn_del_cat = QPushButton(" Usuń zaznaczoną kategorię")
        btn_del_cat.setObjectName("DangerBtn")
        btn_del_cat.setIcon(make_svg_icon(ICON_DELETE, "#ef4444"))
        btn_del_cat.clicked.connect(self.delete_custom_category)
        box_layout.addWidget(btn_del_cat)

        layout.addWidget(box_cats, 2)
        layout.addStretch(1)
        self.cat_type_combo.currentIndexChanged.connect(self.load_categories_lists)
        self.load_categories_lists()

    def load_categories_lists(self):
        self.list_cats.clear()
        selected_type = self.cat_type_combo.currentText()
        with db() as conn:
            rows = conn.execute("SELECT id, nazwa FROM kategorie WHERE typ = ? ORDER BY nazwa ASC",
                                (selected_type,)).fetchall()
        for r in rows:
            item = QListWidgetItem(r[1])
            item.setData(100, r[0])
            self.list_cats.addItem(item)

    def add_custom_category(self):
        text = self.input_cat_name.text().strip()
        selected_type = self.cat_type_combo.currentText()
        if not text:
            return
        with db() as conn:
            exists = conn.execute("SELECT 1 FROM kategorie WHERE LOWER(nazwa) = LOWER(?) AND typ = ?",
                                  (text, selected_type)).fetchone()
            if exists:
                QMessageBox.information(self, "Kategoria", "Taka kategoria już istnieje dla tego typu.")
                return
            conn.execute("INSERT INTO kategorie (nazwa, typ) VALUES (?, ?)", (text, selected_type))
        self.input_cat_name.clear()
        self.load_categories_lists()

    def delete_custom_category(self):
        curr_item = self.list_cats.currentItem()
        if not curr_item:
            return
        cat_id = curr_item.data(100)
        name = curr_item.text()
        selected_type = self.cat_type_combo.currentText()
        with db() as conn:
            used = conn.execute("SELECT COUNT(*) FROM transakcje WHERE kategoria = ? AND typ = ?",
                                (name, selected_type)).fetchone()[0]
        if used:
            r = QMessageBox.question(
                self, "Kategoria w użyciu",
                f"Kategoria „{name}” występuje w {used} pozycjach.\n"
                f"Istniejące wpisy zachowają swoją nazwę kategorii, ale kategoria zniknie z list wyboru.\n\nUsunąć?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if r != QMessageBox.StandardButton.Yes:
                return
        with db() as conn:
            conn.execute("DELETE FROM kategorie WHERE id = ?", (cat_id,))
        self.load_categories_lists()

    # ----------------------------------------------------------- USTAWIENIA
    def setup_settings_page(self, page_widget):
        outer = QVBoxLayout(page_widget)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        inner.setObjectName("PageBg")
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(12)
        scroll.setWidget(inner)
        outer.addWidget(scroll)

        # --- Wygląd
        box_look = QGroupBox("Wygląd")
        look_layout = QHBoxLayout(box_look)
        look_layout.setContentsMargins(16, 16, 16, 16)
        look_layout.addWidget(QLabel("Motyw:"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Jasny", "light")
        self.theme_combo.addItem("Ciemny", "dark")
        self.theme_combo.setCurrentIndex(self.theme_combo.findData(CURRENT_THEME))
        self.theme_combo.currentIndexChanged.connect(lambda: self.set_theme(self.theme_combo.currentData()))
        look_layout.addWidget(self.theme_combo)
        look_layout.addStretch()
        layout.addWidget(box_look)

        # --- Dane i kopie zapasowe
        box_db = QGroupBox("Dane i kopie zapasowe")
        db_layout = QVBoxLayout(box_db)
        db_layout.setContentsMargins(16, 16, 16, 16)
        self.db_info_label = QLabel("")
        self.db_info_label.setObjectName("Muted")
        self.db_info_label.setWordWrap(True)
        db_layout.addWidget(self.db_info_label)

        btns = QHBoxLayout()
        btn_backup = QPushButton(" Utwórz kopię zapasową teraz")
        btn_backup.setIcon(icon(ICON_DB))
        btn_backup.clicked.connect(self.manual_backup)
        btn_open_backup = QPushButton(" Otwórz folder kopii")
        btn_open_backup.setIcon(icon(ICON_FOLDER))
        btn_open_backup.clicked.connect(self.open_backup_folder)
        btns.addWidget(btn_backup)
        btns.addWidget(btn_open_backup)
        btns.addStretch()
        db_layout.addLayout(btns)
        hint = QLabel("Automatyczna kopia powstaje raz dziennie przy uruchomieniu programu (przechowywane ostatnie "
                      f"{BACKUP_KEEP}). Aby wrócić do kopii, zamknij program i podmień plik budzet.db wybraną kopią.")
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        db_layout.addWidget(hint)
        layout.addWidget(box_db)

        # --- Instrukcja
        box_inst = QGroupBox("Instrukcja obsługi i skróty")
        inst_layout = QVBoxLayout()
        inst_layout.setContentsMargins(14, 14, 14, 14)

        inst_text = QTextEdit()
        inst_text.setReadOnly(True)
        inst_text.setMinimumHeight(300)
        inst_text.setHtml(f"""
            <h3 style="margin: 0 0 8px 0; color: {ICON_COLOR};">Skróty raportów</h3>
            <ul style="margin: 0; padding-left: 20px;">
                <li><b>WSZ</b> – Całe raporty / Wszystkie operacje (zarówno przychody, wydatki jak i środki trwałe).</li>
                <li><b>AMOR</b> – Raport z samej amortyzacji (środki trwałe).</li>
                <li><b>PRZ</b> – Raport z samych przychodów (wpływy).</li>
                <li><b>ROZ</b> – Raport z samych rozchodów / wydatków.</li>
                <li><b>KSIG</b> – Raport uwzględniający statusy księgowania (zaksięgowane / niezaksięgowane).</li>
            </ul>
            <h3 style="margin: 12px 0 8px 0; color: {ICON_COLOR};">Skróty klawiszowe</h3>
            <ul style="margin: 0; padding-left: 20px;">
                <li><b>Ctrl+1…9</b> – przełączanie widoków, <b>Ctrl+N</b> – nowa operacja, <b>Ctrl+F</b> – szukaj,
                    <b>F5</b> – odśwież, <b>Ctrl+D</b> – zmiana motywu, <b>Delete</b> – usuń zaznaczone.</li>
            </ul>
            <h3 style="margin: 12px 0 8px 0; color: {ICON_COLOR};">Wskazówki użytkowe</h3>
            <ul style="margin: 0; padding-left: 20px;">
                <li><b>Powielanie pozycji:</b> wybierz pozycję i kliknij „Powiel”, aby utworzyć nową na bazie istniejącej.</li>
                <li><b>Sortowanie:</b> kliknij nagłówek kolumny, aby posortować dane rosnąco lub malejąco.</li>
                <li><b>Wiele pozycji:</b> zaznacz z Ctrl / Shift, aby hurtowo księgować, cofać księgowanie lub usuwać.</li>
                <li><b>Dwuklik</b> na wierszu = edycja, <b>prawy przycisk myszy</b> = menu podręczne.</li>
                <li><b>Niezaksięgowane:</b> kliknij licznik w menu bocznym lub kartę na pulpicie, aby od razu przejść do listy.</li>
                <li><b>CSV:</b> eksportuje aktualnie widoczną tabelę (z uwzględnieniem filtrów) do pliku otwieranego w Excelu.</li>
            </ul>
        """)
        inst_layout.addWidget(inst_text)
        box_inst.setLayout(inst_layout)
        layout.addWidget(box_inst)

        # --- Symbole
        box = QGroupBox("Konfiguracja Szablonu Symboli (Numeracji Auto)")
        box_layout = QFormLayout()
        box_layout.setContentsMargins(16, 16, 16, 16)
        box_layout.setSpacing(10)

        mode_layout = QVBoxLayout()
        self.radio_month = QRadioButton("Miesięczny (np. 1/08/2026/MAG) - reset co miesiąc")
        self.radio_day = QRadioButton("Dzienny (np. 1/21/08/2026/MAG) - reset co dzień")
        self.radio_year = QRadioButton("Roczny (np. 1/2026/MAG) - ciągła numeracja roczna")

        saved_mode = get_setting("symbol_mode", "MONTH")
        if saved_mode == "DAY":
            self.radio_day.setChecked(True)
        elif saved_mode == "YEAR":
            self.radio_year.setChecked(True)
        else:
            self.radio_month.setChecked(True)

        mode_layout.addWidget(self.radio_month)
        mode_layout.addWidget(self.radio_day)
        mode_layout.addWidget(self.radio_year)

        self.tag_input = QLineEdit(get_setting("symbol_tag", "MAG"))
        self.sep_input = QComboBox()
        self.sep_input.addItems(["/", "-"])
        self.sep_input.setCurrentText(get_setting("symbol_sep", "/"))

        self.preview_label = QLabel()
        self.preview_label.setObjectName("Accent")
        self.preview_label.setStyleSheet("font-size: 14px;")

        box_layout.addRow("Tryb numerowania:", mode_layout)
        box_layout.addRow("Tag / Prefiks (np. MAG, DOK):", self.tag_input)
        box_layout.addRow("Separator:", self.sep_input)
        box_layout.addRow("Podgląd symbolu:", self.preview_label)

        btn_save_settings = QPushButton("Zapisz Ustawienia Symboli")
        btn_save_settings.setObjectName("PrimaryBtn")
        btn_save_settings.clicked.connect(self.save_settings)

        box_layout.addRow("", btn_save_settings)
        box.setLayout(box_layout)
        layout.addWidget(box)
        layout.addStretch()

        self.radio_month.toggled.connect(self.update_symbol_preview)
        self.radio_day.toggled.connect(self.update_symbol_preview)
        self.radio_year.toggled.connect(self.update_symbol_preview)
        self.tag_input.textChanged.connect(self.update_symbol_preview)
        self.sep_input.currentIndexChanged.connect(self.update_symbol_preview)

        self.update_symbol_preview()

    def refresh_settings_info(self):
        try:
            with db() as conn:
                n = conn.execute("SELECT COUNT(*) FROM transakcje").fetchone()[0]
        except sqlite3.Error:
            n = "?"
        backups = 0
        if os.path.isdir(BACKUP_DIR):
            backups = len([f for f in os.listdir(BACKUP_DIR) if f.endswith(".db")])
        self.db_info_label.setText(
            f"Plik bazy: {DB_NAME}\nZałączniki: {ATTACHMENTS_DIR}\n"
            f"Liczba pozycji w ewidencji: {n}   |   Kopie zapasowe: {backups} ({BACKUP_DIR})")

    def manual_backup(self):
        try:
            dest = create_backup("reczna", datetime.now().strftime("%Y%m%d_%H%M%S"))
        except Exception as e:
            QMessageBox.warning(self, "Kopia zapasowa", f"Nie udało się utworzyć kopii:\n{e}")
            return
        self.refresh_settings_info()
        QMessageBox.information(self, "Kopia zapasowa", f"Kopia została zapisana:\n{dest}")

    def open_backup_folder(self):
        os.makedirs(BACKUP_DIR, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(BACKUP_DIR))

    def current_symbol_mode(self):
        if self.radio_day.isChecked():
            return "DAY"
        if self.radio_year.isChecked():
            return "YEAR"
        return "MONTH"

    def save_settings(self):
        set_setting("symbol_mode", self.current_symbol_mode())
        set_setting("symbol_tag", self.tag_input.text().strip() or "MAG")
        set_setting("symbol_sep", self.sep_input.currentText())
        QMessageBox.information(self, "Zapisano", "Ustawienia symboli zostały pomyślnie zapisane.")

    def update_symbol_preview(self):
        # tylko podgląd - nic nie zapisuje (zapis wyłącznie przyciskiem)
        symbol = generate_symbol(QDate.currentDate(), self.current_symbol_mode(),
                                 self.tag_input.text().strip() or "MAG", self.sep_input.currentText())
        self.preview_label.setText(symbol)


# ----------------------------------------------------------------------------
#  START PROGRAMU (kontrola folderu danych, obsługa błędów)
# ----------------------------------------------------------------------------
def verify_data_location():
    """Sprawdza folder danych i bazę. Zwraca True, gdy można bezpiecznie ruszyć dalej."""
    folder = Path(DATA_DIR)
    if not folder.is_dir():
        QMessageBox.critical(
            None, "Brak folderu danych",
            f"Nie znaleziono folderu danych:\n{folder}\n\n"
            "Co zrobić:\n"
            "1. Utwórz ten folder (lub poczekaj na synchronizację OneDrive).\n"
            "2. Skopiuj do niego plik budzet.db oraz folder zalaczniki.\n"
            "3. Uruchom program ponownie.")
        return False
    try:
        probe = folder / ".test_zapisu"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except OSError as e:
        QMessageBox.critical(
            None, "Brak uprawnień zapisu",
            f"Nie można zapisywać w folderze:\n{folder}\n\nSzczegóły: {e}")
        return False

    if os.path.isfile(DB_NAME):
        return True

    legacy_db = os.path.join(SCRIPT_DIR, "budzet.db")
    if os.path.isfile(legacy_db) and os.path.normcase(legacy_db) != os.path.normcase(DB_NAME):
        r = QMessageBox.question(
            None, "Migracja danych",
            f"W folderze docelowym nie ma pliku budzet.db:\n{DB_NAME}\n\n"
            f"Znaleziono starą bazę:\n{legacy_db}\n\n"
            "Skopiować ją (wraz z załącznikami) do nowego folderu?\n"
            "Oryginały pozostaną nietknięte.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel)
        if r == QMessageBox.StandardButton.Cancel:
            return False
        if r == QMessageBox.StandardButton.Yes:
            try:
                shutil.copy2(legacy_db, DB_NAME)
                old_att = os.path.join(SCRIPT_DIR, "zalaczniki")
                if os.path.isdir(old_att):
                    shutil.copytree(old_att, ATTACHMENTS_DIR, dirs_exist_ok=True)
                return True
            except OSError as e:
                QMessageBox.critical(None, "Migracja nieudana", f"Nie udało się skopiować danych:\n{e}")
                return False

    r = QMessageBox.question(
        None, "Nie znaleziono bazy",
        f"Nie znaleziono pliku bazy danych:\n{DB_NAME}\n\n"
        "Jeśli masz istniejące dane, wybierz „Nie”, skopiuj budzet.db do tego folderu i uruchom program ponownie "
        "(uwaga: pliki OneDrive muszą być pobrane na dysk).\n\n"
        "Czy utworzyć nową, pustą bazę?",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No)
    return r == QMessageBox.StandardButton.Yes


def install_excepthook():
    import traceback

    def hook(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        try:
            with open(os.path.join(DATA_DIR, "blad.log"), "a", encoding="utf-8") as f:
                f.write(f"\n[{datetime.now():%Y-%m-%d %H:%M:%S}]\n{text}")
        except OSError:
            pass
        try:
            QMessageBox.critical(None, "Nieoczekiwany błąd",
                                 f"{exc}\n\nSzczegóły zapisano w pliku blad.log (folder danych).")
        except Exception:
            sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = hook


if __name__ == "__main__":
    app = QApplication(sys.argv)
    install_excepthook()
    if not verify_data_location():
        sys.exit(1)
    auto_backup()                       # kopia dzienna PRZED jakąkolwiek zmianą bazy
    try:
        init_db()                       # ta sama struktura co w wersji 1.0 / 2.0
    except sqlite3.Error as e:
        QMessageBox.critical(None, "Błąd bazy danych", f"Nie można otworzyć bazy:\n{DB_NAME}\n\n{e}")
        sys.exit(1)
    apply_theme(app, get_setting("theme", "light"))
    window = BudgetApp()
    window.show()
    sys.exit(app.exec())