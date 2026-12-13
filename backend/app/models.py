from sqlalchemy import Boolean
from sqlalchemy import (
    Column,
    Integer,
    BigInteger,
    String,
    Numeric,
    Date,
    DateTime,
    ForeignKey,
    func,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class Organization(Base):
    __tablename__ = "organizations"
    id = Column(Integer, primary_key=True)
    name = Column(String)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    org = Column(ForeignKey("organizations.id"))
    email = Column(String, unique=True)
    role = Column(String)
    password_hash = Column(String)
    demo = Column(Boolean, nullable=False, default=False)


class Advertiser(Base):
    __tablename__ = "advertisers"
    id = Column(Integer, primary_key=True)
    org = Column(ForeignKey("organizations.id"))
    name = Column(String)
    zone = Column(String)
    currency = Column(String)
    plan = Column(BigInteger)
    floor_micros = Column(BigInteger)
    revision = Column(BigInteger)


class Campaign(Base):
    __tablename__ = "campaigns"
    id = Column(Integer, primary_key=True)
    account = Column(ForeignKey("advertisers.id"))
    name = Column(String)
    channel = Column(String)
    budget = Column(BigInteger)


class Metric(Base):
    __tablename__ = "metrics"
    campaign = Column(ForeignKey("campaigns.id"), primary_key=True)
    day = Column(Date, primary_key=True)
    cost = Column(BigInteger)
    clicks = Column(Integer)
    impressions = Column(Integer)
    conversions = Column(Numeric)


class Rule(Base):
    __tablename__ = "rules"
    id = Column(Integer, primary_key=True)
    campaign = Column(ForeignKey("campaigns.id"))
    percent = Column(Integer)
    metric = Column(String, default="Always")
    operator = Column(String, default=">")
    threshold = Column(Numeric, default=0)
    status = Column(String, default="DRY_RUN")
    version = Column(Integer, default=1)


class Audit(Base):
    __tablename__ = "previews"
    id = Column(BigInteger, primary_key=True)
    campaign = Column(ForeignKey("campaigns.id"))
    rule_id = Column(ForeignKey("rules.id"))
    actor = Column(String)
    action = Column(String)
    original = Column(BigInteger)
    proposed = Column(BigInteger)
    version = Column(Integer)
    revision = Column(BigInteger)
    created = Column(DateTime(timezone=True), server_default=func.now())
