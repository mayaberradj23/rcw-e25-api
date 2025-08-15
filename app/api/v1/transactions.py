# app/api/v1/transactions.py
from datetime import datetime, timedelta
from typing import List, Optional, Literal
import io

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func, desc, or_, cast, String
from fpdf import FPDF

from app.core.security import get_db
from app.core.jwt import require_user, require_roles
from app.models.models import (
    Utilisateur,
    Transaction,
    TauxChange,
    Alert,
    AlertTypeEnum,
    AlertStatutEnum,
    ServiceEnum,
    StatutEnum,
)
from app.schemas.schemas import (
    TransactionCreate,
    TransactionOut,
    TransactionStatusUpdate,
)

router = APIRouter(tags=["transactions"])

# --------- Détection des constantes colonne/valeur de statut ----------
# Valeur "en attente" de l'enum (toujours la même string en base)
STATUS_PENDING = StatutEnum.EN_ATTENTE

# VRAIE expression de colonne pour le statut (jamais une propriété Python)
STATUS_EXPR = getattr(Transaction, "status", None)
# Pour compat si jamais la colonne s’appelle autrement (peu probable maintenant)
STATUS_COL_NAME = "status" if STATUS_EXPR is not None else ("statut" if hasattr(Transaction, "statut") else None)

# --------- Règles d’alertes ----------
ALERT_MAX_AMOUNT = 5000
ALERT_WINDOW_MIN = 30
ALERT_MAX_ATTEMPTS = 2


def _maybe_raise_alerts(db: Session, tx: Transaction) -> None:
    # Montant élevé
    if float(tx.amount) >= float(ALERT_MAX_AMOUNT):
        db.add(
            Alert(
                type=AlertTypeEnum.HIGH_AMOUNT,
                statut=AlertStatutEnum.OPEN,  # alias -> remplira bien .status
                level="critical",
                message=f"Montant élevé: {tx.amount} {tx.currency}",
                transaction_id=tx.id,
                agent_id=tx.agent_id,
                client_name=tx.client_name,
                amount=tx.amount,
                service=tx.service,
            )
        )

    # Tentatives multiples dans la fenêtre
    since = datetime.utcnow() - timedelta(minutes=ALERT_WINDOW_MIN)
    recent = (
        db.query(func.count(Transaction.id))
        .filter(Transaction.client_name == tx.client_name)
        .filter(Transaction.created_at >= since)
        .scalar()
        or 0
    )
    if recent >= ALERT_MAX_ATTEMPTS:
        db.add(
            Alert(
                type=AlertTypeEnum.MULTIPLE_ATTEMPTS,
                statut=AlertStatutEnum.OPEN,
                level="warning",
                message=f"Tentatives multiples pour {tx.client_name} sur {ALERT_WINDOW_MIN} min",
                transaction_id=tx.id,
                agent_id=tx.agent_id,
                client_name=tx.client_name,
                amount=tx.amount,
                service=tx.service,
            )
        )
    db.commit()


# --------- Helpers sortie ----------
def _status_of(tx: Transaction):
    """Retourne le statut sous forme de texte (Enum.value si enum)."""
    val = getattr(tx, "status", None) or getattr(tx, "statut", None)
    return val.value if hasattr(val, "value") else (str(val) if val is not None else None)


# ================== CRUD ==================
@router.post("/transactions", response_model=TransactionOut, status_code=201)
def create_transaction(
    payload: TransactionCreate,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(require_user),
):
    # Construire les kwargs et remplir la VRAIE colonne de statut
    tx_kwargs = dict(
        agent_id=current_user.id,
        client_name=payload.client_name,
        client_phone=payload.client_phone,
        amount=payload.amount,
        currency=payload.currency,
        service=payload.service,
        external_ref=payload.external_ref,
        country_from=payload.country_from,
        country_to=payload.country_to,
    )
    if STATUS_EXPR is not None:
        tx_kwargs["status"] = STATUS_PENDING
    elif STATUS_COL_NAME:
        tx_kwargs[STATUS_COL_NAME] = STATUS_PENDING

    tx = Transaction(**tx_kwargs)
    db.add(tx)
    db.commit()
    db.refresh(tx)

    _maybe_raise_alerts(db, tx)
    return tx


@router.get("/transactions", response_model=List[TransactionOut])
def list_transactions(
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(require_user),
    client: Optional[str] = Query(None, description="Nom (ou partie) du client"),
    service: Optional[ServiceEnum] = Query(None),
    statut: Optional[StatutEnum] = Query(None, description="Filtre statut"),
    date_from: Optional[str] = Query(None, description="YYYY-MM-DD ou ISO"),
    date_to: Optional[str] = Query(None, description="YYYY-MM-DD ou ISO"),
):
    q = db.query(Transaction)

    if client:
        q = q.filter(Transaction.client_name.ilike(f"%{client}%"))

    if service:
        q = q.filter(Transaction.service == service)

    # ✅ Filtre statut: on utilise l'expression de colonne (STATUS_EXPR)
    if statut and STATUS_EXPR is not None:
        q = q.filter(STATUS_EXPR == statut)
    elif statut and STATUS_COL_NAME:
        # fallback ultra-rare si la colonne n'est pas "status"
        q = q.filter(getattr(Transaction, STATUS_COL_NAME) == statut)

    if date_from:
        try:
            q = q.filter(Transaction.created_at >= datetime.fromisoformat(date_from))
        except ValueError:
            raise HTTPException(status_code=400, detail="date_from invalide")

    if date_to:
        try:
            q = q.filter(Transaction.created_at <= datetime.fromisoformat(date_to))
        except ValueError:
            raise HTTPException(status_code=400, detail="date_to invalide")

    return q.order_by(Transaction.id.desc()).all()


@router.post("/transactions/{tx_id}/status", response_model=TransactionOut)
def update_transaction_status(
    tx_id: int,
    payload: TransactionStatusUpdate,
    db: Session = Depends(get_db),
    _: Utilisateur = Depends(require_roles(["superviseur"])),
):
    tx = db.query(Transaction).filter(Transaction.id == tx_id).first()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction introuvable")

    if STATUS_EXPR is not None:
        setattr(tx, "status", payload.to_status)
    elif STATUS_COL_NAME:
        setattr(tx, STATUS_COL_NAME, payload.to_status)
    else:
        raise HTTPException(status_code=500, detail="Colonne de statut introuvable")

    db.commit()
    db.refresh(tx)
    return tx


# --------- Reçus ----------
def _latest_rate(db: Session, source: str, cible: str) -> Optional[float]:
    source = source.upper()
    cible = cible.upper()
    if source == cible:
        return 1.0
    row = (
        db.query(TauxChange)
        .filter(TauxChange.base_currency == source, TauxChange.target_currency == cible)
        .order_by(desc(TauxChange.created_at))
        .first()
    )
    return float(row.rate) if row else None


def _make_receipt_pdf(tx: Transaction, agent: Utilisateur, conversion: Optional[dict] = None) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Reçu de Transaction", ln=True, align="C")
    pdf.ln(4)

    def row(label: str, value):
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(45, 8, f"{label} :")
        pdf.set_font("Helvetica", "", 11)
        pdf.cell(0, 8, str(value if value is not None else "-"), ln=True)

    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, "Transaction", ln=True)
    row("ID", tx.id)
    row("Réf", tx.external_ref)
    row("Date/heure", tx.created_at.isoformat() if tx.created_at else "")
    row("Service", tx.service.value if hasattr(tx.service, "value") else str(tx.service))
    row("Montant", f"{tx.amount} {tx.currency}")
    row("Statut", _status_of(tx))
    pdf.ln(2)

    if conversion:
        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(0, 8, "Conversion", ln=True)
        row("Vers", conversion.get("to"))
        row("Taux", conversion.get("taux"))
        row("Montant converti", conversion.get("montant_converti"))
        pdf.ln(2)

    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, "Client", ln=True)
    row("Nom", tx.client_name)
    row("Téléphone", tx.client_phone)
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, "Agent", ln=True)
    row("ID", agent.id if agent else None)
    row("Nom", agent.full_name if agent else None)
    row("Email", agent.email if agent else None)
    pdf.ln(4)

    pdf.set_font("Helvetica", "I", 10)
    pdf.cell(0, 8, "Emetteur: RCW-E25  |  Version: 0.1.0", ln=True, align="R")

    content = pdf.output(dest="S")
    return content if isinstance(content, (bytes, bytearray)) else content.encode("latin-1", "replace")


@router.get("/transactions/{tx_id}/receipt")
def get_transaction_receipt(
    tx_id: int,
    format: Literal["json", "pdf"] = Query("json"),
    in_currency: Optional[str] = Query(None, description="Ex: XOF, EUR..."),
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(require_user),
):
    tx = db.query(Transaction).filter(Transaction.id == tx_id).first()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction introuvable")

    agent = db.query(Utilisateur).filter(Utilisateur.id == tx.agent_id).first()

    if format == "json":
        data = {
            "transaction_id": tx.id,
            "external_ref": tx.external_ref,
            "date_heure": tx.created_at.isoformat() if tx.created_at else None,
            "service": tx.service.value if hasattr(tx.service, "value") else str(tx.service),
            "currency": tx.currency,
            "amount": float(tx.amount),
            "statut": _status_of(tx),  # clé 'statut' conservée côté API
            "client": {"name": tx.client_name, "phone": tx.client_phone},
            "agent": {
                "id": agent.id if agent else None,
                "full_name": agent.full_name if agent else None,
                "email": agent.email if agent else None,
            },
            "meta": {"emetteur": "RCW-E25", "version": "0.1.0"},
        }
        if in_currency:
            r = _latest_rate(db, tx.currency, in_currency)
            data["conversion"] = (
                {"to": in_currency.upper(), "taux": r, "montant_converti": round(float(tx.amount) * r, 2)}
                if r else {"to": in_currency.upper(), "taux": None, "montant_converti": None}
            )
        return data

    conversion = None
    if in_currency:
        r = _latest_rate(db, tx.currency, in_currency)
        if r:
            conversion = {"to": in_currency.upper(), "taux": r, "montant_converti": round(float(tx.amount) * r, 2)}

    pdf_bytes = _make_receipt_pdf(tx, agent, conversion=conversion)
    if isinstance(pdf_bytes, bytearray):
        pdf_bytes = bytes(pdf_bytes)
    filename = f"receipt_{tx.external_ref or tx.id}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )
