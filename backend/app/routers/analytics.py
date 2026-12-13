from fastapi import APIRouter, Depends
from ..database import session, account
from ..services.pacing import report
from ..services.rule_engine import history, rules
from ..schemas import Pacing, Report, Alert

router = APIRouter(prefix="/accounts/{account_id}", tags=["Analytics"])


@router.get("", response_model=Report)
def overview(a=Depends(account), db=Depends(session)):
    return dict(**report(db, a), audit=history(db, a), rules=rules(db, a))


@router.get("/pacing", response_model=Pacing)
def pacing(a=Depends(account), db=Depends(session)):
    return report(db, a)


@router.get("/burn-rate", response_model=list[float])
def burn_rate(a=Depends(account), db=Depends(session)):
    return report(db, a)["daily"]


@router.get("/anomalies", response_model=list[Alert])
def anomalies(a=Depends(account), db=Depends(session)):
    return report(db, a)["alerts"]
