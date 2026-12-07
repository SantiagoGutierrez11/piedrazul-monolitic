# Guía de despliegue

Cómo está publicado Piedrazul en internet. Todos los servicios son administrados y ninguno pide
tarjeta de crédito: el frontend en Netlify, el backend en Render, Keycloak en Azure Container Apps
(con la cuenta Azure for Students), la base de datos en Neon y el monitoreo en Grafana Cloud.

## Qué se usa

| Pieza | Servicio | Plan | Dirección |
|---|---|---|---|
| Frontend (Angular) | Netlify | Gratuito | https://piedrazul.netlify.app |
| Backend (FastAPI) | Render, servicio web con `backend/Dockerfile` | Gratuito | https://piedrazul-backend-tf5h.onrender.com |
| Keycloak | Azure Container Apps, imagen oficial `quay.io/keycloak/keycloak:26.3` | Consumo, pagado con el crédito de Azure for Students | https://piedrazul-keycloack.blackfield-8f1e0a7f.northcentralus.azurecontainerapps.io |
| PostgreSQL | Neon | Gratuito | Bases `piedrazul` y `keycloack` |
| Monitoreo | Grafana Cloud | Gratuito | Tablero público de solo lectura |

```
navegador ──https──> Netlify (frontend)
    └──────https──> Render: backend ──> Neon: base piedrazul
                         ├──https──> Azure: Keycloak ──> Neon: base keycloack
                         └──OTLP───> Grafana Cloud (métricas, trazas y logs)
```

El navegador solo habla con el frontend y con el backend; el inicio de sesión pasa por el backend.

**Plan gratuito de Render:** el backend se duerme después de 15 minutos sin peticiones y la
primera petición siguiente tarda cerca de un minuto. Antes de una demostración se abre la página
un rato antes.

## Cambios en el código para producción

1. **URL de la API.** `frontend/src/app/core/api-config.ts` usa `http://localhost:8000/api/v1`
   cuando la página se abre en `localhost` y la URL de Render en cualquier otro dominio.
2. **CORS del backend:** `CORS_ORIGINS='["https://piedrazul.netlify.app"]'`, ya puesto en
   `render.yaml`.
3. **Keycloak en modo producción:** `start` en vez de `start-dev`, con la base de Neon y detrás del
   proxy de Azure (`KC_PROXY_HEADERS=xforwarded`).
4. **Secretos fuera del repositorio:** la conexión a Neon, la contraseña del administrador de
   Keycloak, el secreto del cliente `piedrazul-backend` y el token de Grafana Cloud solo están en
   las variables de entorno de Render y de Azure.

## Paso a paso

### 1. Base de datos en Neon

1. Crear un proyecto `piedrazul` en neon.tech, región `AWS US East 2 (Ohio)`, la misma de Render.
2. En *Databases*, crear las bases `piedrazul` y `keycloack`.
3. En *Connect*, copiar la cadena de conexión **directa** (sin `-pooler`). El backend la usa así:
   `postgresql+psycopg2://<usuario>:<clave>@<host>/piedrazul?sslmode=require`
   y Keycloak así: `jdbc:postgresql://<host>/keycloack?sslmode=require`.

El backend crea sus esquemas y tablas al arrancar.

### 2. Keycloak en Azure Container Apps

1. En portal.azure.com (cuenta Azure for Students), *Container Apps > Create*:
   - Grupo de recursos nuevo y una región permitida por la suscripción (se usó *North Central US*).
   - Entorno de Container Apps nuevo; en *Monitoring*, *Logs destination: Don't save logs* (el
     entorno *express* no acepta Azure Monitor).
   - Imagen: *Docker Hub or other registries*, servidor `quay.io`, imagen
     `keycloak/keycloak:26.3`, comando `/opt/keycloak/bin/kc.sh` con argumento `start`.
   - *Ingress*: habilitado, tráfico desde cualquier lugar, puerto de destino `8080`.
2. Variables de entorno del contenedor:

   | Variable | Valor |
   |---|---|
   | `KC_DB` | `postgres` |
   | `KC_DB_URL` | `jdbc:postgresql://<host de Neon>/keycloack?sslmode=require` |
   | `KC_DB_USERNAME` / `KC_DB_PASSWORD` | usuario y clave de Neon |
   | `KC_HOSTNAME` | la URL pública de la app, con `https://` |
   | `KC_HTTP_ENABLED` | `true` |
   | `KC_PROXY_HEADERS` | `xforwarded` |
   | `KC_BOOTSTRAP_ADMIN_USERNAME` / `KC_BOOTSTRAP_ADMIN_PASSWORD` | administrador inicial |

   Sin `KC_HOSTNAME` el contenedor no arranca y Azure responde 503.
3. En *Application > Scale*, `Min replicas = 1` y `Max replicas = 1`. Con 0 réplicas Keycloak se
   apaga cuando no hay uso y el primer inicio de sesión falla porque el backend espera 10 segundos.
4. En la consola de administración (`<URL>/admin`), *Create realm* y subir
   `keycloak/realm-piedrazul.json`. Después, en *Clients > piedrazul-backend > Credentials*,
   regenerar el secreto y copiarlo para el backend.

### 3. Backend en Render (`render.yaml`)

En Render se elige *New > Blueprint*, se conecta el repositorio y Render crea el servicio
`piedrazul-backend` con este archivo de la raíz. Los valores con `sync: false` los pide al crearlo:

| Variable | Valor |
|---|---|
| `DATABASE_URL` | la cadena del backend del paso 1 |
| `KEYCLOAK_URL` | la URL de Keycloak en Azure, sin `/` al final |
| `KEYCLOAK_CLIENT_SECRET` | el secreto regenerado en el paso 2 |
| `OTEL_EXPORTER_OTLP_ENDPOINT` y `OTEL_EXPORTER_OTLP_HEADERS` | los del paso 5 |

`autoDeployTrigger: checksPass` hace que Render despliegue solo cuando el flujo Calidad de GitHub
pasa en `main`. Si una prueba falla, el backend sigue con la versión anterior. En un servicio que ya
existe se cambia también en *Settings > Build & Deploy > Auto-Deploy: After CI Checks Pass*.

### 4. Datos de ejemplo

El plan gratuito de Render no tiene consola, así que los datos de ejemplo se cargan desde un equipo
del grupo con Docker, apuntando a Neon (en una terminal propia, para que la clave no quede escrita
en ningún archivo):

```powershell
docker compose run --rm --no-deps -e DATABASE_URL="postgresql+psycopg2://<usuario>:<clave>@<host>/piedrazul?sslmode=require" backend python -m app.seed
```

### 5. Frontend en Netlify (`netlify.toml`)

En Netlify se elige *Add new project > Import an existing project*, se conecta el repositorio y se
usa el `netlify.toml` de la raíz (`base = "frontend"`, `publish = "dist/frontend/browser"` y una
redirección de `/*` a `/index.html` para que recargar una ruta no dé 404). El nombre del sitio se
cambia a `piedrazul`. Netlify publica solo cada cambio que entra a `main`.

### 6. Monitoreo en Grafana Cloud

1. Crear una cuenta en grafana.com (región *US East*), y en *Connections > OpenTelemetry >
   View connection details* generar un token.
2. Copiar `OTEL_EXPORTER_OTLP_ENDPOINT` y `OTEL_EXPORTER_OTLP_HEADERS` (empieza con
   `Authorization=Basic%20`) a las variables del backend en Render. El backend solo envía
   telemetría cuando existe la primera.
3. En *Dashboards > New > Import*, subir `monitoreo/grafana/nube/piedrazul-grafana-cloud.json`. Es
   el tablero local adaptado: usa las fuentes `grafanacloud-prom`, `grafanacloud-logs` y
   `grafanacloud-traces` y el servicio `piedrazul-backend`.
4. *Share > Share externally > Anyone with the link* da un enlace de solo lectura.

Keycloak no envía sus datos a Grafana Cloud (en Azure el entorno quedó sin logs), así que en la
nube los inicios de sesión fallidos se toman de los logs del backend: cada respuesta 401 de
`/api/v1/auth/login`. Los tableros compartidos por enlace no pueden mostrar datos de Tempo, por eso
el tablero público muestra las peticiones recientes desde los logs; las trazas completas se ven en
*Explore > Tempo* entrando a la cuenta.

### 7. Comprobar

- `https://piedrazul-backend-tf5h.onrender.com/ready` responde `{"status":"ok","database":"ok"}`.
- `https://piedrazul.netlify.app` abre el inicio de sesión y se puede entrar con los usuarios del
  realm.
- En el tablero de Grafana Cloud, *Backend* y *Base de datos* aparecen *En línea* después de usar
  la aplicación.

## Despliegue continuo

- Cada pull request y cada push a `main` corren el flujo `calidad.yml` con toda la pirámide de
  pruebas.
- Cuando el flujo pasa en `main`, Render despliega el backend solo (*After CI Checks Pass*). Si falla
  o no corre, no despliega.
- Netlify publica el frontend cuando el cambio entra a `main`.

Mejora posible: que Netlify también espere al flujo, por ejemplo publicando desde GitHub Actions con
la CLI de Netlify después de las pruebas.

**Volver a la versión anterior:** en Render, *Rollback* sobre el despliegue anterior; en Netlify,
*Publish deploy* sobre el anterior. Los dos guardan el historial.

## Costos

| Servicio | Costo |
|---|---|
| Netlify (frontend) | Gratis |
| Render, backend | Gratis |
| Neon (PostgreSQL) | Gratis |
| Grafana Cloud | Gratis |
| Azure Container Apps, Keycloak con una réplica siempre encendida | Se descuenta del crédito de USD 100 de Azure for Students; sin tarjeta no hay cobros |

Después de la evaluación se puede poner `Min replicas = 0` en Azure para que Keycloak casi no
gaste crédito, aceptando que el primer inicio de sesión tarde.
