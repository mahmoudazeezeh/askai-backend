"""Run the ASKAI backend in the background (no console window).

Started at Windows logon by the "ASKAI Backend" Startup shortcut.
Secrets: %LOCALAPPDATA%\\ASKAI-Backend\\backend.env
Log:     %LOCALAPPDATA%\\ASKAI-Backend\\backend.log
"""
import logging
import logging.handlers
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "ASKAI-Backend"
DATA.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT))
os.environ.setdefault("ASKAI_ENV_FILE", str(DATA / "backend.env"))

# pythonw has no console: send everything to a rotating log file
log_file = open(DATA / "backend.out", "a", encoding="utf-8", buffering=1)
sys.stdout = sys.stderr = log_file
handler = logging.handlers.RotatingFileHandler(DATA / "backend.log", maxBytes=1_000_000,
                                               backupCount=3, encoding="utf-8")
handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
logging.getLogger().addHandler(handler)
logging.getLogger().setLevel(logging.INFO)

from backend.main import serve  # noqa: E402

try:
    serve()
except OSError as e:          # port already in use -> another instance is running
    logging.getLogger("askai.backend").error("backend not started: %s", e)
