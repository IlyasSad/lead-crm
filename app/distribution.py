import random
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models import Operator, OperatorSourceWeight, Contact


def get_operator_load(db: Session, operator_id: int) -> int:
    """Текущая нагрузка = количество активных обращений"""
    return db.query(Contact).filter(
        Contact.operator_id == operator_id,
        Contact.is_active == True
    ).count()


def select_operator_for_source(db: Session, source_id: int) -> Operator | None:
    """
    Выбор оператора для источника по весам.
    
    Алгоритм: weighted random среди доступных операторов
    (активных и не превысивших лимит)
    """
    # Получаем веса операторов для источника
    weights = db.query(OperatorSourceWeight).filter(
        OperatorSourceWeight.source_id == source_id
    ).all()

    if not weights:
        return None

    # Фильтруем доступных операторов
    available = []
    for w in weights:
        op = w.operator
        if not op.is_active:
            continue
        load = get_operator_load(db, op.id)
        if load >= op.max_active_leads:
            continue
        available.append((op, w.weight))

    if not available:
        return None

    # Weighted random selection
    operators, op_weights = zip(*available)
    return random.choices(operators, weights=op_weights, k=1)[0]
