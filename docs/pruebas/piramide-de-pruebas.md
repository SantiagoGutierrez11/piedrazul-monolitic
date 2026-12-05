# Pirámide de pruebas del monolito modular

Las pruebas del backend están ordenadas por nivel, siguiendo la pirámide de Mike Cohn y la
estructura de carpetas (`unit`, `component`, `integration`, `e2e`) de la guía *16-Testing* del
curso. Cuanto más arriba, menos pruebas, porque son más lentas y usan más infraestructura real.

```
                         ▲  3   aceptación   criterios Dado/Cuando/Entonces, stack real
                        ▲▲▲ 4   sistema      Docker completo: Keycloak, JWT y PostgreSQL reales
                       ▲▲▲▲▲ 8  integración  PostgreSQL real (schemas, restricciones únicas)
                      ▲▲▲▲▲▲▲ 105 componente API de un módulo, BD en memoria, Keycloak simulado
                     ▲▲▲▲▲▲▲▲▲ 106 unitarias reglas de negocio aisladas, sin BD ni HTTP
```

| Nivel | Carpeta | Cantidad | Qué prueba | Qué es real y qué es doble | Tiempo de toda la suite |
|---|---|---|---|---|---|
| Unitaria | `tests/unit/` | 106 | Entidades, validadores, casos de uso y reglas, cada pieza aislada | Nada real: dobles simples (repositorios, reloj, Keycloak simulado) | ~4 s |
| Componente | `tests/component/` | 105 (104 pasan y 1 `xfail`) | La API completa de un módulo (ruta → caso de uso → repositorio → BD) | FastAPI y SQLAlchemy reales; BD SQLite en memoria; usuario o JWT firmado con llave de prueba; reloj fijo | ~8 s |
| Integración | `tests/integration/` | 8 | Los módulos con la base de datos real y entre sí | **PostgreSQL real** (`piedrazul_test`); sin dobles de datos | ~2 s |
| Sistema | `tests/e2e/system/` | 4 | El stack completo funcionando y conectado | **Todo real**: frontend, backend, PostgreSQL y Keycloak; JWT reales | ~2 s (sistema y aceptación juntas) |
| Aceptación | `tests/e2e/acceptance/` | 3 | Los criterios de aceptación de las historias de usuario | **Todo real**, igual que sistema | ~2 s (sistema y aceptación juntas) |

El frontend tiene sus pruebas junto a cada componente (`*.spec.ts`, Vitest): reglas puras,
servicios con HTTP simulado y componentes que renderizan el DOM (24 archivos, 81 pruebas en la
última ejecución). Encima de ellas, `frontend/e2e/piedrazul.e2e.ts` tiene 4 recorridos de punta a
punta con **Playwright** y un navegador real (Chromium) contra el stack levantado: cada rol llega a
su pantalla, la cita agendada sigue ahí al recargar, la cancelada no vuelve y un paciente no puede
abrir la agenda del personal. El backend se ejecuta con cobertura (`--cov=app`, 93 %) y el script
`verificar.ps1` / `verificar.sh` corre todas las capas en orden.

## Estructura de carpetas

```
backend/tests/
├─ conftest.py, auth_helpers.py, scheduling_helpers.py   fixtures y datos compartidos
├─ unit/            appointment · patient · identity · medical_staff · core · shared
├─ component/       appointment · patient · identity · medical_staff · configuration · core
├─ integration/     appointment · patient · core         (conftest.py: PostgreSQL de pruebas)
└─ e2e/             conftest.py: HTTP contra el stack
   ├─ system/       test_stack.py
   └─ acceptance/   test_acceptance_criteria.py
```

Dentro de cada nivel, las carpetas repiten los módulos del monolito (`appointment`, `patient`,
`identity`, `medical_staff`, `configuration`), para encontrar rápido la prueba de cada uno.

## Ejemplos de cada nivel

| Nivel | Ejemplo | Qué demuestra |
|---|---|---|
| Unitaria | `unit/appointment/test_export_csv.py` | El CSV lleva BOM, separa con `;`, neutraliza fórmulas y excluye canceladas, sin tocar BD ni HTTP |
| Unitaria | `unit/appointment/test_scheduling_validators.py` | Cada eslabón de la cadena de validación del agendamiento, por separado |
| Componente | `component/appointment/test_export_csv_api.py` | `GET …/export` responde 200 con el archivo, 204 sin citas, 404 y 403 según el rol |
| Componente | `component/identity/test_auth_api.py` | Inicio de sesión, renovación y cierre de sesión con Keycloak simulado |
| Integración | `integration/appointment/test_appointment_repository.py` | PostgreSQL rechaza dos reservas del mismo horario y la app lo traduce a un conflicto de negocio |
| Integración | `integration/appointment/test_cross_module_flows.py` | Agendar (citas + pacientes + configuración) y consultar el historial, contra la BD real |
| Sistema | `e2e/system/test_stack.py` | Keycloak firma el JWT de cada rol, el backend lo acepta y una reserva recorre todos los roles |
| Aceptación | `e2e/acceptance/test_acceptance_criteria.py` | Los escenarios de E7-HU1 y E5-HU4, redactados como Dado/Cuando/Entonces |

## Cómo ejecutarlas

Todo se ejecuta con el servicio `tests` de `docker-compose.yml` (no arranca con `docker compose up`):

```bash
# Unitarias y de componente: no necesitan Docker encendido ni Keycloak
docker compose run --rm tests tests/unit tests/component

# Integración: PostgreSQL real. Cada prueba vacía las tablas, por eso exige una base *_test
docker compose up -d db
docker compose run --rm -e DATABASE_URL=postgresql+psycopg2://postgres:postgres@db:5432/piedrazul_test tests tests/integration

# Sistema y aceptación: el stack completo y los datos de ejemplo
docker compose up -d
docker compose exec backend python -m app.seed
docker compose run --rm tests tests/e2e

# Frontend (Vitest) y punta a punta con navegador (Playwright), desde la carpeta frontend/
cd frontend
npm ci
npx ng test --watch=false
npx playwright install chromium
npx playwright test --headed      # --headed muestra el navegador; sin la bandera corre oculto
```

> Si la ruta del proyecto contiene un `#` (por ejemplo `Semestre##7`), `ng test` falla con
> `Cannot find module '/node_modules/rxjs/...'` porque Vitest corta la ruta en el `#`. Hay que
> clonar el proyecto en una ruta sin ese carácter. Playwright no tiene ese problema.

También se puede escoger un nivel por marcador: `-m unit`, `-m component`, `-m integration`,
`-m system`, `-m acceptance` (por ejemplo `docker compose run --rm tests -m "unit or component"`).

La aplicación decide al importarse si usa schemas de PostgreSQL o SQLite según `DATABASE_URL`.
Las de integración solo corren cuando esa variable apunta a PostgreSQL, y entonces se pueden
ejecutar **junto con todas las demás**: las de componente siguen usando SQLite en memoria, con una
base adjunta por cada schema (ver `tests/conftest.py`). Si no hay PostgreSQL, se saltan; si el stack
no está levantado, las e2e se saltan; y si se apunta a una base que no termina en `_test`, fallan
antes de borrar nada.

## Desde VS Code (panel Testing)

La configuración está en `.vscode/settings.json`: usa pytest, el entorno `backend/.venv` y carga
`backend/tests/test.env`, que apunta a la base `piedrazul_test` del PostgreSQL de Docker (puerto
5433). Con `docker compose up -d` (y los datos de ejemplo) el panel corre las cinco capas juntas:
225 pruebas pasan y 1 queda como `xfailed`. Con Docker apagado, las de integración y las e2e salen
saltadas (flecha ↷), no falladas.

## Hallazgo de las pruebas: horarios cancelados que no se podían reservar (corregido)

Al subir de nivel apareció un defecto que las pruebas unitarias y de componente no mostraban por
separado. Cuando una cita se cancelaba, la pantalla de disponibilidad ofrecía de nuevo ese horario
(y el validador de conflictos también lo daba por libre), pero reservarlo respondía **409**: la
restricción única `uq_appointment_doctor_slot` de la base de datos era `(profesional, fecha, hora)`
y no distinguía el estado de la cita.

Se corrigió al implementar la cancelación del paciente: la restricción se reemplazó por el índice
único parcial `uq_appointment_active_slot`, que solo cuenta las citas no canceladas. La migración
(`schema_updates.free_slot_of_cancelled_appointments`) es idempotente y se aplica al arrancar.
La prueba `component/appointment/test_rebook_cancelled_slot.py` ya no lleva `xfail`, y las pruebas
de integración con PostgreSQL comprueban la migración y que una cita activa sigue bloqueando el
horario (la doble reserva continúa siendo un conflicto).

## Datos que dejan las pruebas

- Integración usa la base `piedrazul_test`, que se crea sola y se vacía después de cada prueba.
- Las pruebas de sistema reservan y cancelan una cita de la paciente de prueba en cada ejecución;
  al cancelar, el horario queda libre de nuevo, así que se pueden repetir sin agotar la agenda.

## Lo que falta

- No hay pruebas de contrato (por ejemplo con Pact), que el PDF menciona dentro de la integración:
  la forma de las respuestas JSON se verifica indirectamente en las pruebas de componente y de
  aceptación.
- Los 4 recorridos de Playwright cubren lo esencial (roles, agendar, cancelar, permisos); no
  cubren todavía el historial por cédula ni la exportación a CSV desde el navegador.
