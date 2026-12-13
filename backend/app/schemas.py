from datetime import date, datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field, ConfigDict


class Login(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)


class Profile(BaseModel):
    role: Literal["admin", "editor", "viewer"]
    email: str


class Token(Profile):
    access_token: str


class Account(BaseModel):
    id: int
    name: str


class Campaign(Account):
    channel: str
    budget: float
    daily: list[float]
    spend: float
    clicks: int
    conversions: float
    CPA: Optional[float]
    CPC: Optional[float]
    CTR: Optional[float]


class Alert(Account):
    metric: str
    value: float
    baseline: float
    z: float


class Reduction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    percent: int = Field(strict=True, ge=1, le=10)


class CreateRule(Reduction):
    campaign: int
    metric: Literal["Always", "CPA", "CPC", "CTR", "Spend", "ROAS"] = "Always"
    operator: Literal[">", "<"] = ">"
    threshold: float = Field(default=0, ge=0, le=1e10)


class RuleOut(CreateRule):
    id: int
    status: str
    version: int


class Approval(BaseModel):
    status: Literal["LIVE"]
    preview_id: int


class Entry(BaseModel):
    id: int
    campaign: int
    name: str
    actor: str
    action: str
    created: datetime
    original: int
    proposed: int
    rule_id: Optional[int]
    version: Optional[int]


class Pacing(BaseModel):
    name: str
    currency: str
    zone: str
    plan: float
    spend: float
    ratio: float
    status: str
    days: int
    asOf: date
    forecast: float
    allowance: Optional[float]


class Report(Pacing):
    daily: list[float]
    campaigns: list[Campaign]
    alerts: list[Alert]
    audit: list[Entry]
    rules: list[RuleOut]


class MetricRow(BaseModel):
    campaign: int
    day: date
    cost: int = Field(ge=0)
    clicks: int = Field(ge=0)
    impressions: int = Field(ge=0)
    conversions: float = Field(ge=0, allow_inf_nan=False)


class SyncResult(BaseModel):
    account: int
    rows: int
