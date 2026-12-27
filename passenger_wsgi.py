"""
Punto de entrada WSGI para cPanel (Phusion Passenger).
Configura en cPanel -> Setup Python App:
  - Application startup file: passenger_wsgi.py
  - Application Entry point: application
"""

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from server import app as application, ensure_auth_file, ensure_campaigns_file

ensure_campaigns_file()
ensure_auth_file()

