# app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.auth import router as auth_router
from app.api.v1.transactions import router as tx_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.alerts import router as alerts_router      # 👈 AJOUT
from app.api.v1.rates import router as rates_router        # 👈 AJOUT

app = FastAPI(title="RCW-E25 API")

# (option) CORS minimal en dev
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Monte tous les routers
app.include_router(auth_router, prefix="/api/v1")
app.include_router(tx_router, prefix="/api/v1")
app.include_router(dashboard_router, prefix="/api/v1")
app.include_router(alerts_router, prefix="/api/v1")   # 👈 AJOUT
app.include_router(rates_router, prefix="/api/v1")    # 👈 AJOUT

@app.get("/")
def root():
    return {"ok": True, "app": "RCW-E25"}
