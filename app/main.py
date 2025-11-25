from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.models import Base, Operator, Source, OperatorSourceWeight, Lead, Contact
from app.schemas import (
    OperatorCreate, OperatorUpdate, OperatorOut,
    SourceCreate, SourceOut, SourceWithWeightsOut, OperatorWeightIn,
    ContactCreate, ContactOut, ContactDetailOut, LeadOut
)
from app.distribution import select_operator_for_source, get_operator_load

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Lead CRM", version="1.0.0")


# ============ OPERATORS ============

@app.post("/operators", response_model=OperatorOut)
def create_operator(data: OperatorCreate, db: Session = Depends(get_db)):
    op = Operator(**data.model_dump())
    db.add(op)
    db.commit()
    db.refresh(op)
    return _operator_with_load(db, op)


@app.get("/operators", response_model=list[OperatorOut])
def list_operators(db: Session = Depends(get_db)):
    operators = db.query(Operator).all()
    return [_operator_with_load(db, op) for op in operators]


@app.patch("/operators/{operator_id}", response_model=OperatorOut)
def update_operator(operator_id: int, data: OperatorUpdate, db: Session = Depends(get_db)):
    op = db.query(Operator).filter(Operator.id == operator_id).first()
    if not op:
        raise HTTPException(404, "Operator not found")
    for k, v in data.model_dump(exclude_none=True).items():
        setattr(op, k, v)
    db.commit()
    db.refresh(op)
    return _operator_with_load(db, op)


def _operator_with_load(db: Session, op: Operator) -> dict:
    return {
        "id": op.id,
        "name": op.name,
        "is_active": op.is_active,
        "max_active_leads": op.max_active_leads,
        "current_load": get_operator_load(db, op.id)
    }


# ============ SOURCES ============

@app.post("/sources", response_model=SourceOut)
def create_source(data: SourceCreate, db: Session = Depends(get_db)):
    src = Source(**data.model_dump())
    db.add(src)
    db.commit()
    db.refresh(src)
    return src


@app.get("/sources", response_model=list[SourceWithWeightsOut])
def list_sources(db: Session = Depends(get_db)):
    sources = db.query(Source).all()
    result = []
    for src in sources:
        weights = db.query(OperatorSourceWeight).filter(
            OperatorSourceWeight.source_id == src.id
        ).all()
        result.append({
            "id": src.id,
            "name": src.name,
            "operators": [
                {"operator_id": w.operator_id, "operator_name": w.operator.name, "weight": w.weight}
                for w in weights
            ]
        })
    return result


@app.post("/sources/{source_id}/operators")
def set_source_operators(source_id: int, weights: list[OperatorWeightIn], db: Session = Depends(get_db)):
    """Назначить операторов на источник с весами"""
    src = db.query(Source).filter(Source.id == source_id).first()
    if not src:
        raise HTTPException(404, "Source not found")

    # Удаляем старые записи
    db.query(OperatorSourceWeight).filter(OperatorSourceWeight.source_id == source_id).delete()

    # Добавляем новые
    for w in weights:
        op = db.query(Operator).filter(Operator.id == w.operator_id).first()
        if not op:
            raise HTTPException(400, f"Operator {w.operator_id} not found")
        db.add(OperatorSourceWeight(source_id=source_id, operator_id=w.operator_id, weight=w.weight))

    db.commit()
    return {"status": "ok"}


# ============ CONTACTS ============

@app.post("/contacts", response_model=ContactDetailOut)
def create_contact(data: ContactCreate, db: Session = Depends(get_db)):
    """Регистрация обращения с автоматическим распределением"""
    # Проверяем источник
    src = db.query(Source).filter(Source.id == data.source_id).first()
    if not src:
        raise HTTPException(400, "Source not found")

    # Находим или создаем лида
    lead = db.query(Lead).filter(Lead.external_id == data.lead_external_id).first()
    if not lead:
        lead = Lead(external_id=data.lead_external_id, name=data.lead_name)
        db.add(lead)
        db.flush()

    # Выбираем оператора
    operator = select_operator_for_source(db, data.source_id)

    # Создаем обращение (если оператора нет - создаем без него)
    contact = Contact(
        lead_id=lead.id,
        source_id=data.source_id,
        operator_id=operator.id if operator else None,
        is_active=True
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)

    return _contact_detail(db, contact)


@app.get("/contacts", response_model=list[ContactDetailOut])
def list_contacts(db: Session = Depends(get_db)):
    contacts = db.query(Contact).all()
    return [_contact_detail(db, c) for c in contacts]


@app.patch("/contacts/{contact_id}/close")
def close_contact(contact_id: int, db: Session = Depends(get_db)):
    """Закрыть обращение (освобождает нагрузку оператора)"""
    contact = db.query(Contact).filter(Contact.id == contact_id).first()
    if not contact:
        raise HTTPException(404, "Contact not found")
    contact.is_active = False
    db.commit()
    return {"status": "closed"}


def _contact_detail(db: Session, contact: Contact) -> dict:
    op_data = None
    if contact.operator:
        op_data = _operator_with_load(db, contact.operator)
    return {
        "id": contact.id,
        "lead_id": contact.lead_id,
        "source_id": contact.source_id,
        "operator_id": contact.operator_id,
        "is_active": contact.is_active,
        "created_at": contact.created_at,
        "lead": contact.lead,
        "source": contact.source,
        "operator": op_data
    }


# ============ LEADS ============

@app.get("/leads", response_model=list[LeadOut])
def list_leads(db: Session = Depends(get_db)):
    return db.query(Lead).all()


@app.get("/leads/{lead_id}/contacts", response_model=list[ContactDetailOut])
def get_lead_contacts(lead_id: int, db: Session = Depends(get_db)):
    """Все обращения конкретного лида"""
    contacts = db.query(Contact).filter(Contact.lead_id == lead_id).all()
    return [_contact_detail(db, c) for c in contacts]


# ============ STATS ============

@app.get("/stats/distribution")
def get_distribution_stats(db: Session = Depends(get_db)):
    """Статистика распределения по операторам и источникам"""
    result = {}
    sources = db.query(Source).all()
    for src in sources:
        contacts = db.query(Contact).filter(Contact.source_id == src.id).all()
        by_operator = {}
        for c in contacts:
            op_name = c.operator.name if c.operator else "unassigned"
            by_operator[op_name] = by_operator.get(op_name, 0) + 1
        result[src.name] = {"total": len(contacts), "by_operator": by_operator}
    return result
