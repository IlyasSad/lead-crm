from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, DateTime, func
from sqlalchemy.orm import relationship, declarative_base

Base = declarative_base()


class Operator(Base):
    __tablename__ = "operators"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    max_active_leads = Column(Integer, default=10)

    source_weights = relationship("OperatorSourceWeight", back_populates="operator")
    contacts = relationship("Contact", back_populates="operator")


class Source(Base):
    __tablename__ = "sources"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False, unique=True)

    operator_weights = relationship("OperatorSourceWeight", back_populates="source")
    contacts = relationship("Contact", back_populates="source")


class OperatorSourceWeight(Base):
    """Вес оператора для конкретного источника"""
    __tablename__ = "operator_source_weights"

    id = Column(Integer, primary_key=True)
    operator_id = Column(Integer, ForeignKey("operators.id"), nullable=False)
    source_id = Column(Integer, ForeignKey("sources.id"), nullable=False)
    weight = Column(Integer, default=1)

    operator = relationship("Operator", back_populates="source_weights")
    source = relationship("Source", back_populates="operator_weights")


class Lead(Base):
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True)
    external_id = Column(String, unique=True, nullable=False)  # телефон/email/uid
    name = Column(String, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    contacts = relationship("Contact", back_populates="lead")


class Contact(Base):
    """Обращение лида из источника"""
    __tablename__ = "contacts"

    id = Column(Integer, primary_key=True)
    lead_id = Column(Integer, ForeignKey("leads.id"), nullable=False)
    source_id = Column(Integer, ForeignKey("sources.id"), nullable=False)
    operator_id = Column(Integer, ForeignKey("operators.id"), nullable=True)
    is_active = Column(Boolean, default=True)  # активное обращение = в работе
    created_at = Column(DateTime, server_default=func.now())

    lead = relationship("Lead", back_populates="contacts")
    source = relationship("Source", back_populates="contacts")
    operator = relationship("Operator", back_populates="contacts")
