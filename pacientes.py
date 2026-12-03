import os, shutil
def _csv_path(nombre):
    if os.environ.get("VERCEL"):
        dst = os.path.join("/tmp", nombre)
        if not os.path.exists(dst) and os.path.exists(nombre):
            shutil.copyfile(nombre, dst)
        return dst
    return nombre

from fastapi import APIRouter, HTTPException, Query
from models import Paciente, PacienteCreate
from storage import CsvRepo

repo = CsvRepo(_csv_path("pacientes.csv"), Paciente)
router = APIRouter(prefix="/pacientes", tags=["Pacientes"])


@router.post("", response_model=Paciente, status_code=201)
def crear_paciente(data: PacienteCreate):
    if any(p.documento == data.documento for p in repo.all()):
        raise HTTPException(409, "Ya existe un paciente con ese documento")
    return repo.add(data.model_dump())


@router.get("", response_model=list[Paciente])
def listar_pacientes(
    buscar: str | None = Query(None, description="Buscar por ID o parte del nombre"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
):
    pacientes = repo.all()
    if buscar:
        q = buscar.strip().lower()
        pacientes = [
            p for p in pacientes
            if q == str(p.id) or q in p.nombre.lower() or q in p.documento.lower()
        ]
    return pacientes[skip : skip + limit]


@router.get("/{paciente_id}", response_model=Paciente)
def obtener_paciente(paciente_id: int):
    paciente = repo.get(paciente_id)
    if not paciente:
        raise HTTPException(404, "Paciente no encontrado")
    return paciente


@router.put("/{paciente_id}", response_model=Paciente)
def actualizar_paciente(paciente_id: int, data: PacienteCreate):
    paciente = repo.update(paciente_id, data.model_dump())
    if not paciente:
        raise HTTPException(404, "Paciente no encontrado")
    return paciente


@router.delete("/{paciente_id}", status_code=204)
def eliminar_paciente(paciente_id: int):
    if not repo.delete(paciente_id):
        raise HTTPException(404, "Paciente no encontrado")
