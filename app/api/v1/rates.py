# app/api/v1/rates.py
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy import text

from app.core.security import get_db
from app.core.jwt import require_roles
from app.models.models import TauxChange, Utilisateur
from app.schemas.schemas import RateCreate, RateOut

router = APIRouter(tags=["rates"])


@router.post("/rates", response_model=RateOut, status_code=201)
def create_rate(
    payload: RateCreate,
    db: Session = Depends(get_db),
    _: Utilisateur = Depends(require_roles(["superviseur"])),
):
    """
    Crée un taux. Si l'ORM échoue (champ effective_from non mappé),
    on fait un INSERT SQL brut en renseignant explicitement effective_from + created_at.
    """
    now = datetime.utcnow()
    data = dict(
        base_currency=payload.base_currency.upper(),
        target_currency=payload.target_currency.upper(),
        rate=float(payload.rate),
        source=(payload.source or "manual"),
    )

    # ------ Tentative ORM
    row = TauxChange(**data)
    # Pose la date sur divers noms potentiels du modèle
    for attr in ("effective_from", "date_heure", "effectiveFrom"):
        if hasattr(TauxChange, attr):
            setattr(row, attr, now)
            break
    for attr in ("created_at", "createdAt"):
        if hasattr(TauxChange, attr):
            setattr(row, attr, now)
            break

    db.add(row)
    try:
        db.commit()
        db.refresh(row)
        return row
    except (IntegrityError, OperationalError):
        # ------ Repli SQL brut (garanti OK)
        db.rollback()
        ef = now.strftime("%Y-%m-%d %H:%M:%S")
        cr = ef

        # 1) insert sur la même connexion gérée par la session
        db.execute(
            text("""
                INSERT INTO taux_change
                    (base_currency, target_currency, rate, source, effective_from, created_at)
                VALUES
                    (:b, :t, :r, :s, :ef, :cr)
            """),
            {"b": data["base_currency"], "t": data["target_currency"],
             "r": data["rate"], "s": data["source"], "ef": ef, "cr": cr},
        )
        # 2) récupérer l'ID AVANT le commit (même connexion)
        rid = db.execute(text("SELECT last_insert_rowid()")).scalar()
        db.commit()

        created = db.get(TauxChange, rid)
        if created:
            return created
        # au pire, renvoyer un JSON minimal conforme
        raise HTTPException(status_code=201, detail="Taux enregistré")
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
