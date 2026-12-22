"""Filesystem locations, all resolved relative to this checkout."""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
APPROVED_APPS_PATH = os.path.join(BASE_DIR, "approved_apps.json")
PROFILE_PATH = os.path.join(BASE_DIR, "personal_profile.json")
# Kept outside static/ so page captures are never served without a token
SCREENSHOTS_DIR = os.path.join(DATA_DIR, "screenshots")
