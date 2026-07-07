"""
Menu integration for Anki Daily Planner.
"""
from aqt import mw
from aqt.qt import QAction
from .dialog import show_planner_dialog

def setup_menu():
    action = QAction("Daily Study Plan", mw)
    action.triggered.connect(show_planner_dialog)
    mw.form.menuTools.addAction(action)
