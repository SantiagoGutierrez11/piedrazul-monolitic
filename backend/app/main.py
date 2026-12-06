"""Punto de entrada del monolito modular: crea la app y monta el router de cada módulo."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import init_db
from app.core.exceptions import register_exception_handlers
from app.core.logs import configure_logging
from app.core.monitoring import setup_monitoring
from app.core.telemetry import setup_telemetry
from app.modules.appointment.api.routes import router as appointment_router
from app.modules.configuration.api.routes import router as configuration_router
from app.modules.medical_staff.api.routes import router as medical_staff_router
from app.modules.patient.api.routes import router as patient_router
from app.modules.identity.api.routes import router as identity_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging()
    init_db()
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)
register_exception_handlers(app)
setup_monitoring(app)
setup_telemetry(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # El frontend lee de aquí el nombre del archivo CSV exportado.
    expose_headers=["Content-Disposition"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Evita que el navegador "adivine" el tipo de las respuestas (hallazgo de OWASP ZAP)."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


app.include_router(appointment_router, prefix="/api/v1/appointments", tags=["Appointments"])
app.include_router(configuration_router, prefix="/api/v1/configuration", tags=["Configuration"])
app.include_router(medical_staff_router, prefix="/api/v1/medical", tags=["Medical Staff"])
app.include_router(patient_router, prefix="/api/v1/patients", tags=["Patients"])
app.include_router(identity_router, prefix="/api/v1/auth", tags=["Auth"])
