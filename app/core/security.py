# app/core/security.py

from passlib.context import CryptContext
from sqlalchemy.orm import Session
from app.db.session import SessionLocal

# Gestion des mots de passe
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash sécurisé pour stockage en base."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Vérifie un mot de passe en clair contre son hash."""
    return pwd_context.verify(plain_password, hashed_password)


# Dépendance FastAPI pour obtenir une session DB
def get_db():
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()
