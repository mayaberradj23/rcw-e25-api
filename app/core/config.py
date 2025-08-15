# app/core/config.py

import os

# Charge automatiquement un éventuel fichier .env si python-dotenv est installé
try:
    from dotenv import load_dotenv  # type: ignore
    load_dotenv()
except Exception:
    pass

# --- JWT / Sécurité ---
SECRET_KEY = os.getenv("SECRET_KEY", "change_me")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

# --- Base de données ---
# Exemple Postgres : postgresql+psycopg://rcw:rcwpass@localhost:5432/rcw_e25
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data.db")

# --- Règles d’alertes ---
# Montant à partir duquel on déclenche HIGH_AMOUNT
ALERT_MAX_AMOUNT = float(os.getenv("ALERT_MAX_AMOUNT", "5000"))
# Fenêtre (en minutes) pour MULTIPLE_ATTEMPTS
ALERT_WINDOW_MIN = int(os.getenv("ALERT_WINDOW_MIN", "15"))
# Nombre de tentatives dans la fenêtre pour déclencher l’alerte
ALERT_MAX_ATTEMPTS = int(os.getenv("ALERT_MAX_ATTEMPTS", "3"))
