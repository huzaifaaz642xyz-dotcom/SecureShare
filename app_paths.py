import os
import sys

from pathlib import Path


# Determine the application resource location
if getattr(sys, "frozen", False):

    # Location of bundled resources inside the packaged EXE
    RESOURCE_DIR = Path(sys._MEIPASS)

    # Permanent location for user data on Windows
    APP_DATA_DIR = (
        Path(os.environ.get("LOCALAPPDATA", Path.home()))
        / "SecureShare"
    )

else:

    # Project folder when running from Python
    RESOURCE_DIR = Path(__file__).resolve().parent

    # Keep development data inside the project folder
    APP_DATA_DIR = RESOURCE_DIR


# Create the permanent data directory if it does not exist
APP_DATA_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# Database location
DB_FILE = APP_DATA_DIR / "secureshare.db"


# Encrypted file storage location
STORAGE_DIR = (
    APP_DATA_DIR
    / "storage"
    / "encrypted_files"
)