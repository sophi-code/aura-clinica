import unicodedata
import re
from datetime import datetime, date, time
from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
import citas
import medicos
import pacientes
from models import CitaCreate, EstadoCita, MedicoCreate, PacienteCreate

router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory="templates")


def _norm_texto(txt: str) -> str:
    txt = txt.strip().lower()
    for pref in ("dra.", "dr.", "dra ", "dr "):
        if txt.startswith(pref):
            txt = txt[len(pref):].strip()
    txt = "".join(c for c in unicodedata.normalize("NFD", txt) if unicodedata.category(c) != "Mn")
    return " ".join(txt.split())

DIAS_MAP = {
    "lunes": 0,
    "martes": 1,
    "miercoles": 2,
    "miércoles": 2,
    "jueves": 3,
    "viernes": 4,
    "sabado": 5,
    "sábado": 5,
    "domingo": 6,
}


def validar_disponibilidad_medico(disponibilidad_texto: str, fecha_hora: datetime):
    texto = disponibilidad_texto.lower().strip()

    # 1. Validar días permitidos si se mencionan en el texto
    dias_permitidos = set()
    if "lunes a viernes" in texto:
        dias_permitidos.update([0, 1, 2, 3, 4])
    elif "lunes a sabado" in texto or "lunes a sábado" in texto:
        dias_permitidos.update([0, 1, 2, 3, 4, 5])
    elif "todos los dias" in texto or "todos los días" in texto:
        dias_permitidos.update([0, 1, 2, 3, 4, 5, 6])
    else:
        for nombre_dia, num_dia in DIAS_MAP.items():
            if nombre_dia in texto:
                dias_permitidos.add(num_dia)

    if dias_permitidos and fecha_hora.weekday() not in dias_permitidos:
        nombres = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
        dia_elegido = nombres[fecha_hora.weekday()]
        raise ValueError(
            f"El médico no atiende los días {dia_elegido}. Su horario disponible es: {disponibilidad_texto}"
        )

    # 2. Validar rango de horas (ej. 08:00 - 16:00 o 8:00 a 17:00)
    match = re.search(r"(\d{1,2}):(\d{2})\s*(?:-|a|hasta)\s*(\d{1,2}):(\d{2})", texto)
    if match:
        h_ini, m_ini, h_fin, m_fin = map(int, match.groups())
        inicio = time(h_ini, m_ini)
        fin = time(h_fin, m_fin)
        hora_cita = fecha_hora.time()
        if hora_cita < inicio or hora_cita >= fin:
            raise ValueError(
                f"Hora fuera de turno ({fecha_hora.strftime('%H:%M')}). El médico solo atiende en el horario: {disponibilidad_texto}"
            )


def filtrar_pacientes(q: str | None):
    lista = pacientes.repo.all()
    if q:
        termino = q.strip().lower()
        lista = [
            p for p in lista
            if termino == str(p.id) or termino in p.nombre.lower() or termino in p.documento.lower()
        ]
    return lista


def filtrar_medicos(q: str | None):
    lista = medicos.repo.all()
    if q:
        termino = q.strip().lower()
        lista = [
            m for m in lista
            if termino == str(m.id) or termino in m.nombre.lower() or termino in m.especialidad.lower()
        ]
    return lista


@router.get("/", response_class=HTMLResponse)
def home(request: Request, msg: str | None = None, err: str | None = None):
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "title": "Inicio",
            "msg": msg,
            "err": err,
        },
    )


# ==================== PORTAL PACIENTES ====================

@router.get("/web/portal-paciente", response_class=HTMLResponse)
def portal_paciente(
    request: Request,
    paciente_id: int | None = None,
    buscar_med: str | None = None,
    msg: str | None = None,
    err: str | None = None,
):
    if request.query_params.get("logout"):
        resp = RedirectResponse("/web/portal-paciente", status_code=303)
        resp.delete_cookie("aura_paciente_id")
        return resp
    if paciente_id is None and request.cookies.get("aura_paciente_id", "").isdigit():
        paciente_id = int(request.cookies["aura_paciente_id"])
    todas_p = {p.id: p for p in pacientes.repo.all()}
    todas_m = {m.id: m for m in medicos.repo.all()}
    paciente_activo = todas_p.get(paciente_id) if paciente_id else None

    lista_m = filtrar_medicos(buscar_med)
    citas_paciente = []
    if paciente_activo:
        citas_paciente = [c for c in citas.repo.all() if c.paciente_id == paciente_activo.id]

    return templates.TemplateResponse(
        request,
        "portal_paciente.html",
        {
            "title": "Portal Pacientes",
            "paciente_activo": paciente_activo,
            "medicos": lista_m,
            "todos_medicos": list(todas_m.values()),
            "citas_paciente": citas_paciente,
            "medicos_map": todas_m,
            "buscar_med": buscar_med or "",
            "msg": msg,
            "err": err,
        },
    )


@router.post("/web/portal-paciente/ingresar")
def ingresar_paciente(
    nombre: str = Form(...),
    documento: str = Form(...),
):
    nom_clean = _norm_texto(nombre)
    doc_clean = "".join(ch for ch in documento if ch.isdigit()) or documento.strip()
    encontrado = next(
        (
            p for p in pacientes.repo.all()
            if ("".join(ch for ch in p.documento if ch.isdigit()) or p.documento.strip()) == doc_clean
            and _norm_texto(p.nombre) == nom_clean
        ),
        None,
    )
    if not encontrado:
        return RedirectResponse(
            "/web/portal-paciente?err=Datos+incorrectos.+Verifica+que+tu+nombre+completo+y+cédula+coincidan+con+tu+registro",
            status_code=303,
        )
    resp = RedirectResponse(f"/web/portal-paciente?paciente_id={encontrado.id}&msg=Bienvenido(a)+{encontrado.nombre}", status_code=303)
    resp.set_cookie("aura_paciente_id", str(encontrado.id))
    return resp


# ==================== PORTAL MÉDICOS ====================

@router.get("/web/portal-medico", response_class=HTMLResponse)
def portal_medico(
    request: Request,
    medico_id: int | None = None,
    buscar_pac: str | None = None,
    msg: str | None = None,
    err: str | None = None,
):
    if request.query_params.get("logout"):
        resp = RedirectResponse("/web/portal-medico", status_code=303)
        resp.delete_cookie("aura_medico_id")
        return resp
    if medico_id is None and request.cookies.get("aura_medico_id", "").isdigit():
        medico_id = int(request.cookies["aura_medico_id"])
    todos_m = medicos.repo.all()
    medico_activo = next((m for m in todos_m if m.id == medico_id), None)

    citas_medico = []
    if medico_activo:
        citas_medico = [c for c in citas.repo.all() if c.medico_id == medico_activo.id]

    lista_p = filtrar_pacientes(buscar_pac)
    pacs_map = {p.id: p for p in pacientes.repo.all()}

    return templates.TemplateResponse(
        request,
        "portal_medico.html",
        {
            "title": "Portal Médicos",
            "medico_activo": medico_activo,
            "citas_medico": citas_medico,
            "pacientes": lista_p,
            "pacientes_map": pacs_map,
            "buscar_pac": buscar_pac or "",
            "msg": msg,
            "err": err,
        },
    )


@router.post("/web/portal-medico/ingresar")
def ingresar_medico(
    nombre: str = Form(...),
    licencia: str = Form(...),
):
    nom_clean = _norm_texto(nombre)
    lic_clean = licencia.strip().lower()
    encontrado = next(
        (
            m for m in medicos.repo.all()
            if m.licencia.strip().lower() == lic_clean and _norm_texto(m.nombre) == nom_clean
        ),
        None,
    )
    if not encontrado:
        return RedirectResponse(
            "/web/portal-medico?err=Credenciales+no+encontradas.+Verifica+tu+nombre+completo+y+registro+médico",
            status_code=303,
        )
    resp = RedirectResponse(f"/web/portal-medico?medico_id={encontrado.id}&msg=Bienvenido(a)+{encontrado.nombre}", status_code=303)
    resp.set_cookie("aura_medico_id", str(encontrado.id))
    return resp


@router.post("/web/medicos/{medico_id}/disponibilidad")
def actualizar_disponibilidad_medico(
    medico_id: int,
    especialidad: str = Form(...),
    disponibilidad: str = Form(...),
    consultorio: str = Form(...),
    tarifa: str = Form(...),
):
    medico = medicos.repo.get(medico_id)
    if not medico:
        return RedirectResponse("/web/portal-medico?err=Médico+no+encontrado", status_code=303)
    medicos.repo.update(
        medico_id,
        {
            "especialidad": especialidad.strip(),
            "disponibilidad": disponibilidad.strip(),
            "consultorio": consultorio.strip(),
            "tarifa": tarifa.strip(),
        },
    )
    return RedirectResponse(
        f"/web/portal-medico?medico_id={medico_id}&msg=Horario,+tarifa+y+especialidades+actualizadas",
        status_code=303,
    )


# ==================== CITAS Y REGISTROS ====================

@router.post("/web/citas/nueva")
def crear_cita_web(
    paciente_id: int = Form(...),
    medico_id: int = Form(...),
    fecha_hora: datetime = Form(...),
    motivo: str = Form(...),
    metodo_pago: str = Form(""),
    referencia_pago: str = Form(""),
    origen: str = Form("/web/portal-paciente"),
):
    sep = "&" if "?" in origen else "?"
    try:
        metodo = metodo_pago.strip()
        if not metodo:
            return RedirectResponse(
                f"{origen}{sep}err=Debes+seleccionar+un+método+de+pago+para+poder+agendar+la+cita",
                status_code=303,
            )

        medico = medicos.repo.get(medico_id)
        if not medico:
            return RedirectResponse(f"{origen}{sep}err=Médico+no+encontrado", status_code=303)

        # Validar que el médico esté disponible en ese día y hora
        validar_disponibilidad_medico(medico.disponibilidad, fecha_hora)

        ref = referencia_pago.strip()
        if metodo == "Efectivo en consultorio":
            ref_final = "Saldo pendiente"
        else:
            ref_final = f"Saldo cancelado ({ref})" if ref else "Saldo cancelado"

        data = CitaCreate(
            paciente_id=paciente_id,
            medico_id=medico_id,
            fecha_hora=fecha_hora,
            motivo=motivo,
            metodo_pago=metodo,
            referencia_pago=ref_final,
        )
        citas.validar(data)
        citas.repo.add(data.model_dump())
        return RedirectResponse(
            f"{origen}{sep}msg=Cita+agendada+exitosamente.+Método+de+pago:+{metodo}",
            status_code=303,
        )
    except Exception as e:
        detalle = getattr(e, "detail", str(e))
        return RedirectResponse(f"{origen}{sep}err={detalle}", status_code=303)


@router.post("/web/citas/{cita_id}/estado/{accion}")
def cambiar_estado_web(cita_id: int, accion: str, origen: str = Form("/web/portal-medico")):
    sep = "&" if "?" in origen else "?"
    try:
        if accion == "confirmar":
            citas.confirmar_cita(cita_id)
        elif accion == "atender":
            citas.atender_cita(cita_id)
        elif accion == "cancelar":
            citas.cancelar_cita(cita_id)
        return RedirectResponse(f"{origen}{sep}msg=Cita+{cita_id}+actualizada", status_code=303)
    except Exception as e:
        detalle = getattr(e, "detail", str(e))
        return RedirectResponse(f"{origen}{sep}err={detalle}", status_code=303)


@router.post("/web/pacientes/nuevo")
def crear_paciente_web(
    nombre: str = Form(...),
    documento: str = Form(...),
    telefono: str = Form(...),
    fecha_nacimiento: date = Form(...),
    correo: str = Form("sin-correo@clinica.com"),
    tipo_sangre: str = Form("O+"),
    alergias: str = Form("Ninguna"),
    origen: str = Form("/web/portal-paciente"),
):
    sep = "&" if "?" in origen else "?"
    try:
        data = PacienteCreate(
            nombre=nombre.strip(),
            documento=documento.strip(),
            telefono=telefono.strip(),
            fecha_nacimiento=fecha_nacimiento,
            correo=correo.strip(),
            tipo_sangre=tipo_sangre,
            alergias=alergias.strip(),
        )
        if any(p.documento.strip() == data.documento for p in pacientes.repo.all()):
            return RedirectResponse(
                f"{origen}{sep}err=Ya+existe+un+paciente+con+esa+cédula.+Inicia+sesión+a+la+derecha",
                status_code=303,
            )
        nuevo = pacientes.repo.add(data.model_dump())
        return RedirectResponse(
            f"/web/portal-paciente?paciente_id={nuevo.id}&msg=Registro+exitoso.+Bienvenido(a)+{nuevo.nombre}",
            status_code=303,
        )
    except Exception as e:
        detalle = getattr(e, "detail", str(e))
        return RedirectResponse(f"{origen}{sep}err={detalle}", status_code=303)


@router.post("/web/medicos/nuevo")
def crear_medico_web(
    nombre: str = Form(...),
    licencia: str = Form(...),
    especialidad: str = Form(...),
    disponibilidad: str = Form("Lunes a Viernes 08:00 - 17:00"),
    consultorio: str = Form("Consultorio 101"),
    tarifa: str = Form("$80.000 COP"),
    origen: str = Form("/web/portal-medico"),
):
    sep = "&" if "?" in origen else "?"
    try:
        data = MedicoCreate(
            nombre=nombre.strip(),
            licencia=licencia.strip(),
            especialidad=especialidad.strip(),
            disponibilidad=disponibilidad.strip(),
            consultorio=consultorio.strip(),
            tarifa=tarifa.strip(),
        )
        if any(m.licencia.strip().lower() == data.licencia.lower() for m in medicos.repo.all()):
            return RedirectResponse(
                f"{origen}{sep}err=Ya+existe+un+médico+con+esa+licencia.+Inicia+sesión+a+la+derecha",
                status_code=303,
            )
        nuevo = medicos.repo.add(data.model_dump())
        return RedirectResponse(
            f"/web/portal-medico?medico_id={nuevo.id}&msg=Perfil+médico+creado.+Bienvenido(a)+{nuevo.nombre}",
            status_code=303,
        )
    except Exception as e:
        detalle = getattr(e, "detail", str(e))
        return RedirectResponse(f"{origen}{sep}err={detalle}", status_code=303)


@router.get("/web/reportes", response_class=HTMLResponse)
def vista_reportes(request: Request):
    lista_p, lista_m, lista_c = pacientes.repo.all(), medicos.repo.all(), citas.repo.all()
    conteo = {"pendiente": 0, "confirmada": 0, "atendida": 0, "cancelada": 0}
    med_map = {m.id: m for m in lista_m}
    citas_med = {m.id: 0 for m in lista_m}
    ingresos = 0
    for c in lista_c:
        est = c.estado.value if hasattr(c.estado, "value") else str(c.estado)
        if est in conteo: conteo[est] += 1
        if c.medico_id in citas_med: citas_med[c.medico_id] += 1
        if est != "cancelada" and c.medico_id in med_map:
            dig = "".join(ch for ch in med_map[c.medico_id].tarifa if ch.isdigit())
            if dig: ingresos += int(dig)
    resumen = [{"nombre": m.nombre, "especialidad": m.especialidad, "consultorio": m.consultorio, "tarifa": m.tarifa, "total_citas": citas_med.get(m.id, 0)} for m in lista_m]
    return templates.TemplateResponse(request, "reportes.html", {
        "title": "Reportes y Estadísticas", "total_pacientes": len(lista_p), "total_medicos": len(lista_m), "total_citas": len(lista_c),
        "ingresos_estimados": ingresos, "estados_labels": ["Pendientes", "Confirmadas", "Atendidas", "Canceladas"],
        "estados_data": [conteo["pendiente"], conteo["confirmada"], conteo["atendida"], conteo["cancelada"]],
        "medicos_labels": [m.nombre for m in lista_m], "medicos_data": [citas_med[m.id] for m in lista_m], "resumen_medicos": resumen
    })