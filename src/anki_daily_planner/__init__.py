"""
Anki Daily Planner
A learning-science based time estimator and study schedule generator.
"""
import os
import sys

# Ensure the package can import its own modules if installed directly in addons21
addon_dir = os.path.dirname(os.path.abspath(__file__))
if addon_dir not in sys.path:
    sys.path.insert(0, addon_dir)

try:
    from .ui.menu import setup_menu
    setup_menu()
except ImportError:
    pass  # Allow importing for tests without aqt
