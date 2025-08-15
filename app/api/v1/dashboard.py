  # app/api/v1/dashboard.py
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.security import get_db
from app.core.jwt import require_roles
from app.models.models import Transaction, Utilisateur, StatutEnum

router = APIRouter(tags=["dashboard"])

def _enum_to_str(v):
    return v.value if hasattr(v, "value") else str(v)

@router.get("/dashboard/summary")
def dashboard_summary(
    db: Session = Depends(get_db),
    _: Utilisateur = Depends(require_roles(["superviseur"])),
):
    # Total transactions
    total_transactions = db.query(func.count(Transaction.id)).scalar() or 0

    # Montant par service
    rows_service = (
        db.query(Transaction.service, func.sum(Transaction.amount))
        .group_by(Transaction.service)
        .all()
    )
    amount_by_service = {_enum_to_str(s): float(t or 0) for s, t in rows_service}

    # Montant par devise
    rows_curr = (
        db.query(Transaction.currency, func.sum(Transaction.amount))
        .group_by(Transaction.currency)
        .all()
    )
    amount_by_currency = {(c or "").upper(): float(t or 0) for c, t in rows_curr}

    # ✅ Toujours utiliser la colonne mappée, pas la property
    status_col = Transaction.status
    rows_status = (
        db.query(status_col, func.count(Transaction.id))
        .group_by(status_col)
        .all()
    )

    # Toujours retourner les 3 statuts, même si 0
    count_by_status = {s.value: 0 for s in StatutEnum}
    for s, n in rows_status:
        key = _enum_to_str(s)
        count_by_status[key] = int(n or 0)

    return {
        "total_transactions": int(total_transactions),
        "amount_by_service": amount_by_service,
        "amount_by_currency": amount_by_currency,
        "count_by_status": count_by_status,
    }
