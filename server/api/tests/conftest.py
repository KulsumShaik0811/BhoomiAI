import sys
from pathlib import Path

# Lets the tests import app.services.* without installing anything or needing a database.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
