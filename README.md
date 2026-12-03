# AURA CLINIC — Plataforma Clínica Independiente

Aplicación web y API REST desarrollada con **FastAPI**, **Pydantic**, **Jinja2**, **Bulma CSS** y **Chart.js** para la gestión integral de pacientes, especialistas médicos, agendamiento con validación de horarios, pasarela de pagos y analítica clínica en tiempo real.

- **Despliegue en Producción:** https://aura-clinica-gamma.vercel.app
- **Documentación Interactiva Swagger:** /docs

---

## Arquitectura del Sistema

El sistema implementa una arquitectura modular desacoplada en capas: presentación web responsiva (Jinja2 + Bulma + Chart.js), enrutadores web y API REST (FastAPI), validación estricta de esquemas y reglas de negocio (Pydantic) y capa de persistencia.

```mermaid
flowchart LR
    Cliente[Navegador Web / Móvil] --> Vercel[Vercel Edge / FastAPI App]
    subgraph Backend [Aplicación FastAPI]
        WebRouter[web.py - Vistas HTML, Buscador y Reportes]
        APIRouter[pacientes / medicos / citas - API REST]
        Validacion[models.py - Esquemas Pydantic y Reglas]
        Repo[Capa de Repositorio CSV / Persistencia]
    end
    Vercel --> WebRouter
    Vercel --> APIRouter
    WebRouter --> Validacion
    APIRouter --> Validacion
    Validacion --> Repo
```

---

## Modelo de Datos y Relaciones

```mermaid
erDiagram
    PACIENTE ||--o{ CITA : agenda
    MEDICO ||--o{ CITA : atiende

    PACIENTE {
        int id PK
        string nombre
        string documento
        string telefono
        date fecha_nacimiento
        string correo
        string tipo_sangre
        string alergias
    }

    MEDICO {
        int id PK
        string nombre
        string licencia
        string especialidad
        string disponibilidad
        string consultorio
        string tarifa
    }

    CITA {
        int id PK
        int paciente_id FK
        int medico_id FK
        datetime fecha_hora
        string motivo
        string estado
    }
```

---

## Funcionalidades Principales

1. **Portal de Pacientes (/web/portal-paciente):** Registro e inicio de sesión por cédula, búsqueda de médicos por nombre o especialidad, agendamiento con validación automática de días y franjas horarias del médico, y pasarela de pago desplegable (Nequi, Daviplata, PSE, Tarjeta y Efectivo).
2. **Portal Médico (/web/portal-medico):** Autenticación por registro médico, gestión de estados de citas (pendiente, confirmada, atendida, cancelada), actualización de disponibilidad/tarifas y buscador de pacientes por cédula o nombre.
3. **Dashboard de Reportes y Estadísticas (/web/reportes):** Indicadores operativos en tiempo real y gráficas interactivas con Chart.js sobre el estado de las agendas y demanda por especialista.
4. **API REST Documentada (/docs):** Endpoints CRUD completos para pacientes, médicos y citas con esquemas Pydantic.

---

## Instalación y Ejecución Local

```bash
pip install -r requirements.txt
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```
