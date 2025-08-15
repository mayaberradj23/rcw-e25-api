# app/api/v1/alerts.py
from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_db
from app.core.jwt import require_roles
from app.models.models import Alert, AlertStatutEnum, Utilisateur

router = APIRouter(tags=["alerts"])

@router.get("/alerts", response_model=List[dict])
def list_alerts(
    db: Session = Depends(get_db),
    _: Utilisateur = Depends(require_roles(["superviseur"])),
):
    items = db.query(Alert).order_by(Alert.id.desc()).all()
    out = []
    for a in items:
        # Récupérations sûres (champs optionnels selon ton modèle)
        t = getattr(a, "type", None)
        s = getattr(a, "service", None)
        st = getattr(a, "statut", None)

        out.append({
            "id": getattr(a, "id", None),
            "type": (t.value if hasattr(t, "value") else (str(t) if t is not None else None)),
            "level": getattr(a, "level", None),
            "client_name": getattr(a, "client_name", None),
            "amount": float(getattr(a, "amount", 0)) if getattr(a, "amount", None) is not None else None,
            "service": (s.value if hasattr(s, "value") else (str(s) if s is not None else None)),
            "statut": (st.value if hasattr(st, "value") else (str(st) if st is not None else None)),
            "created_at": getattr(a, "created_at", None).isoformat() if getattr(a, "created_at", None) else None,
            "resolved_at": getattr(a, "resolved_at", None).isoformat() if getattr(a, "resolved_at", None) else None,
        })
    return out

# On accepte POST et PATCH pour que le bouton « Résoudre » marche
@router.post("/alerts/{alert_id}/resolve")
@router.patch("/alerts/{alert_id}/resolve")
def resolve_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    _: Utilisateur = Depends(require_roles(["superviseur"])),
):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alerte introuvable")

    if getattr(alert, "statut", None) != AlertStatutEnum.RESOLVED:
        alert.statut = AlertStatutEnum.RESOLVED
        if hasattr(alert, "resolved_at"):
            alert.resolved_at = datetime.utcnow()
        db.commit()
        db.refresh(alert)

    return {"ok": True, "id": alert.id, "statut": "RESOLVED"}
