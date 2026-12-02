from datetime import date, datetime
from enum import Enum
from pydantic import BaseModel, Field


class EstadoCita(str, Enum):
    PENDIENTE = "pendiente"
    CONFIRMADA = "confirmada"
    ATENDIDA = "atendida"
    CANCELADA = "cancelada"


class PacienteCreate(BaseModel):
    nombre: str = Field(min_length=2, max_length=80)
    documento: str = Field(min_length=5, max_length=20)
    telefono: str = Field(min_length=7, max_length=15)
    fecha_nacimiento: date
    correo: str = Field(default="sin-correo@clinica.com", max_length=100)
    tipo_sangre: str = Field(default="O+", max_length=10)
    alergias: str = Field(default="Ninguna", max_length=200)


class Paciente(PacienteCreate):
    id: int


class MedicoCreate(BaseModel):
    nombre: str = Field(min_length=2, max_length=80)
    licencia: str = Field(min_length=3, max_length=20)
    especialidad: str = Field(min_length=3, max_length=120)
    disponibilidad: str = Field(default="Lunes a Viernes 08:00 - 17:00", max_length=150)
    consultorio: str = Field(default="Consultorio 101", max_length=50)
    tarifa: str = Field(default="$80.000 COP", max_length=30)


class Medico(MedicoCreate):
    id: int


class CitaCreate(BaseModel):
    paciente_id: int = Field(gt=0)
    medico_id: int = Field(gt=0)
    fecha_hora: datetime
    motivo: str = Field(min_length=3, max_length=200)


class Cita(CitaCreate):
    id: int
    estado: EstadoCita = EstadoCita.PENDIENTE
