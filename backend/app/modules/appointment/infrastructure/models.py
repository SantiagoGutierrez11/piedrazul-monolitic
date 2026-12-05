"""Tablas del schema `appointment`."""
from datetime import date as date_type, datetime, time

from sqlalchemy import Boolean, Date, DateTime, Index, Integer, String, Time, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, module_table_args


# Una cita cancelada libera su horario: el índice único solo cuenta las citas que no están canceladas.
ACTIVE_SLOT_INDEX = "uq_appointment_active_slot"
ACTIVE_SLOT_FILTER = "status <> 'CANCELADA'"


class AppointmentModel(Base):
    __tablename__ = "appointment"
    # Este índice es el que evita la doble reserva cuando dos agendadores confirman el mismo
    # horario a la vez (ver Vista de Procesos del taller), sin bloquear el de una cita cancelada.
    __table_args__ = module_table_args(
        "appointment",
        Index(
            ACTIVE_SLOT_INDEX,
            "doctor_id",
            "date",
            "start_time",
            unique=True,
            postgresql_where=text(ACTIVE_SLOT_FILTER),
            sqlite_where=text(ACTIVE_SLOT_FILTER),
        ),
    )

    appointment_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    doctor_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    doctor_name: Mapped[str] = mapped_column(String(120), nullable=False)
    service_type: Mapped[str] = mapped_column(String(40), nullable=False)
    date: Mapped[date_type] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    notes: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    # Justificación que deja quien cancela la cita; vacía mientras la cita no está cancelada.
    cancellation_reason: Mapped[str] = mapped_column(String(255), default="", server_default="", nullable=False)


class PatientAuthorizationModel(Base):
    __tablename__ = "patient_authorization"
    __table_args__ = module_table_args("appointment")

    authorization_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    service_type: Mapped[str] = mapped_column(String(40), nullable=False)
    authorized_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    authorized_by_doctor_id: Mapped[int] = mapped_column(Integer, nullable=False)
    appointment_id: Mapped[int] = mapped_column(Integer, nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
