# app/schemas/schemas.py

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, ConfigDict

from app.models.models import (
    RoleEnum,
    StatutEnum,
    ServiceEnum,
    AlertTypeEnum,
    AlertStatutEnum,
)

# ========= Auth =========

class UserCreate(BaseModel):
    full_name: str
    email: EmailStr
    password: str
    role: RoleEnum


class UserOut(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    role: RoleEnum
    is_active: bool = True
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)  # Pydantic v2


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ========= Transactions =========

class TransactionCreate(BaseModel):
    client_name: str
    client_phone: Optional[str] = None
    amount: float
    currency: str
    service: ServiceEnum               # "RIA" | "WU" | "MG"
    external_ref: Optional[str] = None
    country_from: Optional[str] = None
    country_to: Optional[str] = None


class TransactionOut(BaseModel):
    id: int
    client_name: str
    client_phone: Optional[str] = None
    amount: float
    currency: str
    service: ServiceEnum
    # ⚠️ Le modèle SQLAlchemy a une colonne "statut".
    # On lit la valeur depuis l'attribut ORM "statut" mais on expose "status" dans la réponse.
    status: StatutEnum = Field(validation_alias="statut")
    external_ref: Optional[str] = None
    country_from: Optional[str] = None
    country_to: Optional[str] = None
    agent_id: Optional[int] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class TransactionStatusUpdate(BaseModel):
    to_status: StatutEnum
    reason: Optional[str] = None


# Alias rétro-compat si du code importait encore StatusChange
class StatusChange(TransactionStatusUpdate):
    pass


# ========= Rates (taux de change) =========

class RateCreate(BaseModel):
    base_currency: str
    target_currency: str
    rate: float
    source: Optional[str] = "manual"


class RateOut(BaseModel):
    id: int
    base_currency: str
    target_currency: str
    rate: float
    source: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ========= Alerts =========

class AlertOut(BaseModel):
    id: int
    type: AlertTypeEnum
    statut: AlertStatutEnum
    level: Optional[str] = None
    message: Optional[str] = None
    transaction_id: Optional[int] = None
    client_id: Optional[int] = None
    agent_id: Optional[int] = None
    amount: Optional[float] = None
    service: Optional[ServiceEnum] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
