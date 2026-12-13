from fastapi import APIRouter, Depends
from ..database import session, account, admin, editor
from ..schemas import Approval, CreateRule, Reduction, RuleOut, Entry
from ..services import rule_engine as engine

router = APIRouter(prefix="/accounts/{account_id}", tags=["Rules"])


@router.get("/rules", response_model=list[RuleOut])
def listing(a=Depends(account), db=Depends(session)):
    return engine.rules(db, a)


@router.get("/rules/{rid}", response_model=RuleOut)
def detail(rid: int, a=Depends(account), db=Depends(session)):
    return engine.lookup(db, a, rid)


@router.post("/rules", response_model=RuleOut, status_code=201)
def create(
    body: CreateRule, a=Depends(account), user=Depends(editor), db=Depends(session)
):
    return engine.create(db, a, user, body)


@router.put("/rules/{rid}", response_model=RuleOut)
def edit(
    rid: int,
    body: Reduction,
    a=Depends(account),
    user=Depends(editor),
    db=Depends(session),
):
    return engine.change(db, a, user, rid, body.percent)


@router.delete("/rules/{rid}", response_model=RuleOut)
def retire(rid: int, a=Depends(account), user=Depends(editor), db=Depends(session)):
    return engine.change(db, a, user, rid)


@router.post("/campaigns/{cid}/preview", response_model=Entry)
def preview(
    cid: int,
    body: Reduction,
    a=Depends(account),
    user=Depends(editor),
    db=Depends(session),
):
    return engine.preview(db, a, user, cid, body.percent)


@router.post("/rules/{rid}/dry-run", response_model=Entry)
def simulate(rid: int, a=Depends(account), user=Depends(editor), db=Depends(session)):
    r = engine.draft(db, a, rid)
    return engine.preview(db, a, user, r.campaign, r.percent, r)


@router.patch("/rules/{rid}/status", response_model=Entry)
def approve(
    rid: int,
    body: Approval,
    a=Depends(account),
    user=Depends(admin),
    db=Depends(session),
):
    return engine.apply(db, a, user, rid, body.preview_id)


@router.get("/audit-logs", response_model=list[Entry])
def history(a=Depends(account), db=Depends(session)):
    return engine.history(db, a)


@router.get("/approvals", response_model=list[Entry])
def approvals(a=Depends(account), db=Depends(session)):
    return engine.pending(db, a)


@router.get("/executions", response_model=list[Entry])
def executions(a=Depends(account), db=Depends(session)):
    return engine.history(db, a, executions_only=True)
