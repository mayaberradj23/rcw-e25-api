from app.db.session import SessionLocal, Base, engine
from app.models.models import Utilisateur, RoleEnum

Base.metadata.create_all(bind=engine)

db = SessionLocal()
if not db.query(Utilisateur).first():
    db.add(Utilisateur(nom="Agent Maya", email="agent@example.com", role=RoleEnum.agent))
    db.commit()
    print("✅ Agent créé avec id=1 (agent@example.com)")
else:
    print("Déjà des utilisateurs.")
db.close()
