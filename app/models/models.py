# app/models/models.py
from __future__ import annotations

from datetime import datetime
import enum

from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    Text,
)
from sqlalchemy.orm import declarative_base
from sqlalchemy.types import Enum as SAEnum

Base = declarative_base()

# ==================== Enums ====================

class RoleEnum(str, enum.Enum):
    agent = "agent"
    superviseur = "superviseur"


class ServiceEnum(str, enum.Enum):
    RIA = "RIA"
    WU = "WU"
    MG = "MG"


class StatutEnum(str, enum.Enum):
    EN_ATTENTE = "EN_ATTENTE"
    VALIDEE = "VALIDEE"
    ANNULEE = "ANNULEE"


class AlertTypeEnum(str, enum.Enum):
    HIGH_AMOUNT = "HIGH_AMOUNT"
    MULTIPLE_ATTEMPTS = "MULTIPLE_ATTEMPTS"


class AlertStatutEnum(str, enum.Enum):
    OPEN = "OPEN"
    RESOLVED = "RESOLVED"


# ==================== Modèles ====================

class Utilisateur(Base):
    __tablename__ = "utilisateurs"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(SAEnum(RoleEnum), nullable=False, default=RoleEnum.agent)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)

    client_name = Column(String(255), nullable=False)
    client_phone = Column(String(50), nullable=True)

    amount = Column(Float, nullable=False)
    currency = Column(String(10), nullable=False)

    service = Column(SAEnum(ServiceEnum), nullable=False)

    external_ref = Column(String(255), nullable=True)
    country_from = Column(String(10), nullable=True)
    country_to = Column(String(10), nullable=True)

    agent_id = Column(Integer, ForeignKey("utilisateurs.id"), nullable=True)

    # 👉 mapper la vraie colonne en base
    status = Column("status", SAEnum(StatutEnum), nullable=False, default=StatutEnum.EN_ATTENTE)

    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # --- alias compat pour l'ancien nom "statut" ---
    @property
    def statut(self):
        return self.status

    @statut.setter
    def statut(self, value):
        self.status = value



class TauxChange(Base):
    __tablename__ = "taux_change"

    id = Column(Integer, primary_key=True, index=True)

    base_currency = Column(String(10), nullable=False)
    target_currency = Column(String(10), nullable=False)
    rate = Column(Float, nullable=False)
    source = Column(String(50), nullable=True)

    # Ces colonnes existent dans la base (après ton patch)
    effective_from = Column(DateTime, nullable=False, default=datetime.utcnow)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)

    type = Column(SAEnum(AlertTypeEnum), nullable=False)

    # 👉 Mapper la colonne réelle "statut" (NOT NULL) dans la base
    statut = Column("statut", SAEnum(AlertStatutEnum), nullable=False, default=AlertStatutEnum.OPEN)

    level = Column(String(20), nullable=True)
    message = Column(Text, nullable=True)

    transaction_id = Column(Integer, ForeignKey("transactions.id"), nullable=True)

    agent_id = Column(Integer, ForeignKey("utilisateurs.id"), nullable=True)
    resolved_by = Column(Integer, ForeignKey("utilisateurs.id"), nullable=True)

    client_name = Column(String(255), nullable=True)
    amount = Column(Float, nullable=True)

    # Service enregistré (enum)
    service = Column(SAEnum(ServiceEnum), nullable=True)

    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    resolved_at = Column(DateTime, nullable=True)

    # --- alias compat pour "status" (utilisable partout dans ton code) ---
    @property
    def status(self):
        return self.statut

    @status.setter
    def status(self, value):
        self.statut = value

