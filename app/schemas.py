from pydantic import BaseModel
from datetime import datetime


# Operator
class OperatorCreate(BaseModel):
    name: str
    is_active: bool = True
    max_active_leads: int = 10


class OperatorUpdate(BaseModel):
    is_active: bool | None = None
    max_active_leads: int | None = None


class OperatorOut(BaseModel):
    id: int
    name: str
    is_active: bool
    max_active_leads: int
    current_load: int = 0

    class Config:
        from_attributes = True


# Source
class SourceCreate(BaseModel):
    name: str


class OperatorWeightIn(BaseModel):
    operator_id: int
    weight: int


class SourceOut(BaseModel):
    id: int
    name: str

    class Config:
        from_attributes = True


class SourceWithWeightsOut(SourceOut):
    operators: list[dict] = []


# Lead
class LeadOut(BaseModel):
    id: int
    external_id: str
    name: str | None
    created_at: datetime

    class Config:
        from_attributes = True


# Contact
class ContactCreate(BaseModel):
    lead_external_id: str  # идентификатор лида
    lead_name: str | None = None
    source_id: int


class ContactOut(BaseModel):
    id: int
    lead_id: int
    source_id: int
    operator_id: int | None
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class ContactDetailOut(ContactOut):
    lead: LeadOut
    source: SourceOut
    operator: OperatorOut | None
