# Monitoreo

Todo el monitoreo pasa por Grafana Alloy: el backend le envía sus métricas, trazas y logs por
OpenTelemetry (OTLP) y Alloy los reparte. Las métricas quedan en Prometheus, las trazas en Tempo y los
logs en Loki. Grafana consulta las tres fuentes y permite saltar de una a otra.

```
backend (SDK de OpenTelemetry) ──OTLP──> Alloy :4317/:4318 ──> Prometheus :9090  (métricas)
keycloak :9000 (métricas y logs) ───────>  recibe y reparte ──> Tempo :3200       (trazas)
logs de Docker de los demás servicios ──>                   ──> Loki :3100        (logs)
                                                                      │
                                                     Grafana :3000 <──┘ correlaciona las 3 señales
```

Diagrama: [`docs/architecture/monitoreo.puml`](../architecture/monitoreo.puml).

## Cómo levantarlo

```bash
docker compose --profile monitoreo up -d
```

| Herramienta | Dirección | Para qué |
|---|---|---|
| Grafana | http://localhost:3000 (admin / admin) | Tablero "Piedrazul - Monitoreo" y Explore |
| Alloy | http://localhost:12345 | Recorrido de cada señal (pestaña *Graph*) |
| Prometheus | http://localhost:9090 | Métricas guardadas |
| Tempo | http://localhost:3200 | Trazas guardadas (se consultan desde Grafana) |
| Backend | http://localhost:8000/health y `/ready` | Salud |

Sin `--profile monitoreo` el sistema arranca igual, sin estos servicios; el backend sigue intentando
enviar a Alloy sin llenar el log de errores.

## Qué se mide

**Salud**
- `/health`: el proceso del backend está vivo. `/ready`: además llega a la base de datos (si no, 503).
- En el tablero, "Backend" pasa a "Caído" cuando deja de enviar datos por más de un minuto; "Base de
  datos" usa `piedrazul_database_up`; "Keycloak" usa `up{job="keycloak"}`.

**Métricas** (el backend las envía cada 15 segundos)
- `piedrazul_http_requests_total`: peticiones por método, ruta y código de respuesta.
- `piedrazul_http_request_duration_seconds`: tiempo de respuesta.
- `piedrazul_events_total`: citas agendadas, canceladas y atendidas, y cambios de configuración.
- `piedrazul_database_up`: 1 si el backend llega a PostgreSQL.
- Las de Keycloak, que Alloy lee de su puerto de administración.

**Trazas**
- Una por petición, con cada consulta a PostgreSQL como paso interno. Sirven para ver qué parte de
  una petición lenta tomó el tiempo.

**Logs**
- El backend escribe una línea JSON por cada petición y por cada evento, con el `trace_id` de la
  petición. Los demás contenedores llegan desde Docker.
- Keycloak deja en su log cada inicio de sesión fallido (`LOGIN_ERROR`); el tablero los muestra aparte.

## Correlación

- Desde una traza en Tempo, "Logs for this span" abre en Loki las líneas con el mismo `trace_id`.
- Desde un log del backend, el campo `trace_id` enlaza con su traza.
- En Explore se pueden poner lado a lado una traza y sus logs (botón *Split*).

## En el código

- `backend/app/core/telemetry.py`: configura OpenTelemetry (proveedores de métricas, trazas y logs con
  exportadores OTLP) e instrumenta FastAPI y SQLAlchemy. Solo se activa si existe
  `OTEL_EXPORTER_OTLP_ENDPOINT`, que en `docker-compose.yml` apunta a `http://alloy:4318`.
- `backend/app/core/monitoring.py`: el middleware que mide cada petición, `/health` y `/ready`, y el
  suscriptor del bus de eventos (patrón Observer) que cuenta y registra los eventos.
- `backend/app/core/logs.py`: el formato JSON de los logs.
- `monitoreo/alloy.alloy`: qué recibe Alloy y a dónde envía cada señal.
- `monitoreo/tempo.yaml`, `monitoreo/prometheus.yml` y `monitoreo/grafana/`: la configuración de cada
  servicio. Grafana carga sola las tres fuentes y el tablero (*provisioning*).

## Decisiones

- Prometheus no va a buscar métricas a cada servicio: solo recibe lo que Alloy le envía
  (`--web.enable-remote-write-receiver`). Así hay un único punto de entrada y de configuración.
- Las métricas usan la ruta con el nombre del parámetro (`/patient/{patient_id}`) y no la URL real,
  para no crear una serie por cada id.
- Los logs no guardan datos personales: ni la cadena de consulta (que puede traer una cédula) ni tokens.
- `/health` y `/ready` no se miden ni se trazan, porque se consultan cada pocos segundos.
- Si un suscriptor del bus de eventos falla, la operación que publicó el evento no se deshace.
- Si Alloy se llevara a la nube, sus puertos 4317/4318 no deben quedar abiertos a internet.

## En la nube: Grafana Cloud

En el despliegue no hay Alloy, Prometheus, Tempo ni Loki propios: el backend de Render envía las
mismas señales por OTLP directamente a Grafana Cloud (plan gratuito), que las guarda en sus propios
Prometheus, Tempo y Loki.

- Se activa con las variables `OTEL_EXPORTER_OTLP_ENDPOINT` y `OTEL_EXPORTER_OTLP_HEADERS` del servicio
  en Render; el nombre del servicio es `piedrazul-backend`.
- El tablero es `monitoreo/grafana/nube/piedrazul-grafana-cloud.json` (el local adaptado a las fuentes
  `grafanacloud-prom`, `grafanacloud-logs` y `grafanacloud-traces`) y está publicado como
  [tablero público de solo lectura](https://grandspruce2196.grafana.net/public-dashboards/9550daeac8314b4aa7551db1b8972fbe).
- Keycloak corre en Azure y no envía datos: el panel "Keycloak" muestra "En Azure", y "Inicios de
  sesión fallidos" usa las respuestas 401 de `/api/v1/auth/login` que registra el backend.
- El enlace público no puede mostrar datos de Tempo, así que en lugar de "Trazas recientes" el tablero
  de la nube tiene "Peticiones recientes del backend", tomado de los logs.
- Para explorar trazas y logs (Explore, Drilldown) hay que entrar a la cuenta de Grafana Cloud; el
  enlace público solo muestra el tablero.

## Prueba rápida

1. Inicia sesión en el frontend con una contraseña equivocada: aparece en "Inicios de sesión fallidos".
2. Agenda y cancela una cita: sube "Eventos del negocio en el periodo" y la traza de la cancelación
   aparece en "Trazas recientes del backend".
3. Detén el backend (`docker compose stop backend`): "Backend" pasa a "Caído" en menos de un minuto.
