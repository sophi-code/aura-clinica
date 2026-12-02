from datetime import date, datetime
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import citas
import medicos
import pacientes
import web

app = FastAPI(
    title="AURA Clínica Independiente",
    description="Portal de Pacientes, Portal Médico y API REST.",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="static"), name="static")

app.include_router(pacientes.router)
app.include_router(medicos.router)
app.include_router(citas.router)
app.include_router(web.router)


def cargar_datos_iniciales():
    if not medicos.repo.all():
        medicos.repo.add({
            "nombre": "Dra. Camila Restrepo",
            "licencia": "RM-84512",
            "especialidad": "Medicina General, Medicina Preventiva",
            "disponibilidad": "Lunes a Viernes 08:00 - 16:00",
            "consultorio": "Consultorio 201",
            "tarifa": "$85.000 COP",
        })
        medicos.repo.add({
            "nombre": "Dr. Andrés Mendoza",
            "licencia": "RM-91204",
            "especialidad": "Dermatología, Estética Clínica",
            "disponibilidad": "Martes y Jueves 09:00 - 18:00",
            "consultorio": "Consultorio 304",
            "tarifa": "$120.000 COP",
        })
    if not pacientes.repo.all():
        pacientes.repo.add({
            "nombre": "Sofía Penagos",
            "documento": "1020304050",
            "telefono": "3001234567",
            "fecha_nacimiento": date(2001, 7, 12),
            "correo": "sofia.penagos@correo.com",
            "tipo_sangre": "O+",
            "alergias": "Ninguna",
        })
        pacientes.repo.add({
            "nombre": "Felipe Parra",
            "documento": "1098765432",
            "telefono": "3109876543",
            "fecha_nacimiento": date(2000, 5, 20),
            "correo": "felipe.parra@correo.com",
            "tipo_sangre": "A+",
            "alergias": "Penicilina",
        })
    if not citas.repo.all():
        citas.repo.add({
            "paciente_id": 1,
            "medico_id": 1,
            "fecha_hora": datetime(2026, 12, 10, 9, 30),
            "motivo": "Control médico general y chequeo preventivo",
        })


cargar_datos_iniciales()
