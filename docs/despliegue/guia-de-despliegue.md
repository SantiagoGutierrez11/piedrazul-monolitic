# Guía de despliegue

Cómo poner Piedrazul en internet con servicios que se conectan al repositorio de GitHub, sin
administrar servidores: el frontend en Netlify, el backend y Keycloak en Render y la base de datos
en Neon.

## Qué usar

| Pieza | Servicio | Plan | Por qué |
|---|---|---|---|
| Frontend (Angular) | Netlify | Gratuito | Sirve los archivos estáticos con HTTPS y da una URL `*.netlify.app` |
| Backend (FastAPI) | Render, servicio web con el `backend/Dockerfile` | Gratuito | Construye la misma imagen de Docker que se usa en local |
| Keycloak | Render, servicio web con un Dockerfile pequeño que importa el realm | Starter (USD 7 al mes) | Es Java y el plan gratuito (0,1 CPU) se queda corto para arrancarlo |
| PostgreSQL | Neon | Gratuito | Dos bases (`piedrazul` y `keycloak`) que no vencen; la base gratuita de Render se borra a los 30 días |
| Monitoreo | Alloy, Prometheus, Tempo, Loki y Grafana con docker compose | Local | El backend también puede enviar la telemetría a Grafana Cloud (plan gratuito) |

```
navegador ──https──> Netlify (frontend)
    └──────https──> Render: backend ──> Neon: base piedrazul
                         └──https──> Render: Keycloak ──> Neon: base keycloak
```

El navegador solo habla con el frontend y con el backend; el inicio de sesión sigue pasando por el
backend.

**Qué hay que saber del plan gratuito:** el backend se duerme después de 15 minutos sin
peticiones y la primera petición siguiente tarda cerca de un minuto. Para una demostración basta
con abrir la página un rato antes.

## Antes de desplegar: cambios en el código

1. **URL de la API en el frontend.** `frontend/src/app/core/api-config.ts` tiene
   `http://localhost:8000/api/v1`. Se crea `src/environments/environment.ts` con esa URL y
   `environment.production.ts` con `https://piedrazul-backend.onrender.com/api/v1`, y en
   `angular.json` (configuración `production`) se agrega el `fileReplacements` entre los dos.
2. **CORS del backend:** `CORS_ORIGINS='["https://piedrazul.netlify.app"]'`.
3. **Keycloak en modo producción:** `start` en vez de `start-dev`, con la base de Neon y detrás del
   proxy de Render (`KC_PROXY_HEADERS=xforwarded`).
4. **Secretos fuera del repositorio:** las contraseñas de la base, del administrador de Keycloak y el
   secreto del cliente `piedrazul-backend` van como variables de entorno en Render. Después de
   importar el realm se cambia el secreto del cliente y se borran los usuarios de prueba.

## Paso a paso

### 1. Base de datos en Neon

1. Crear una cuenta en neon.tech (se puede entrar con GitHub) y un proyecto `piedrazul` en la región
   `AWS US East 2 (Ohio)`, la misma de Render.
2. En el proyecto, crear las bases `piedrazul` y `keycloak`.
3. Copiar la cadena de conexión. El backend la usa así:
   `postgresql+psycopg2://<usuario>:<clave>@<host>/piedrazul?sslmode=require`
   y Keycloak así: `jdbc:postgresql://<host>/keycloak?sslmode=require`.

El backend crea sus esquemas y tablas al arrancar.

### 2. Dockerfile de Keycloak (`keycloak/Dockerfile`)

```dockerfile
FROM quay.io/keycloak/keycloak:26.3
COPY realm-piedrazul.json /opt/keycloak/data/import/realm-piedrazul.json
ENTRYPOINT ["/opt/keycloak/bin/kc.sh"]
CMD ["start", "--import-realm"]
```

### 3. Backend y Keycloak en Render (`render.yaml`)

Con este archivo en la raíz del repositorio, en Render se elige *New > Blueprint*, se conecta el
repositorio y Render crea los dos servicios. Los valores con `sync: false` los pide al crearlos.

```yaml
services:
  - type: web
    name: piedrazul-backend
    runtime: docker
    dockerfilePath: ./backend/Dockerfile
    dockerContext: ./backend
    plan: free
    region: ohio
    healthCheckPath: /health
    autoDeploy: false
    envVars:
      - key: PORT
        value: "8000"
      - key: DATABASE_URL
        sync: false
      - key: CORS_ORIGINS
        value: '["https://piedrazul.netlify.app"]'
      - key: KEYCLOAK_URL
        value: https://piedrazul-keycloak.onrender.com
      - key: KEYCLOAK_CLIENT_SECRET
        sync: false

  - type: web
    name: piedrazul-keycloak
    runtime: docker
    dockerfilePath: ./keycloak/Dockerfile
    dockerContext: ./keycloak
    plan: starter
    region: ohio
    healthCheckPath: /realms/piedrazul
    autoDeploy: false
    envVars:
      - key: PORT
        value: "8080"
      - key: KC_DB
        value: postgres
      - key: KC_DB_URL
        sync: false
      - key: KC_DB_USERNAME
        sync: false
      - key: KC_DB_PASSWORD
        sync: false
      - key: KC_HOSTNAME
        value: https://piedrazul-keycloak.onrender.com
      - key: KC_HTTP_ENABLED
        value: "true"
      - key: KC_PROXY_HEADERS
        value: xforwarded
      - key: KC_BOOTSTRAP_ADMIN_USERNAME
        value: admin
      - key: KC_BOOTSTRAP_ADMIN_PASSWORD
        sync: false
      - key: JAVA_OPTS_APPEND
        value: -XX:MaxRAMPercentage=70
```

Si se quieren datos de ejemplo, la primera vez se ejecuta `python -m app.seed` desde la pestaña
*Shell* del servicio `piedrazul-backend`.

### 4. Frontend en Netlify (`netlify.toml`)

En Netlify se elige *Add new site > Import from Git*, se conecta el repositorio y se usa este
archivo de la raíz:

```toml
[build]
  base = "frontend"
  command = "npm run build"
  publish = "dist/frontend/browser"

[[redirects]]
  from = "/*"
  to = "/index.html"
  status = 200
```

La redirección hace que al recargar una ruta como `/paciente/citas` no salga error 404. El nombre
del sitio se cambia a `piedrazul` para que la URL sea `https://piedrazul.netlify.app`.

### 5. Comprobar

- `https://piedrazul.netlify.app` abre el inicio de sesión y se puede entrar con un usuario creado
  en Keycloak.
- `https://piedrazul-backend.onrender.com/ready` responde `{"status":"ok","database":"ok"}`.
- Las pruebas de Playwright se pueden correr contra la nube desde un equipo del grupo:
  `E2E_FRONTEND_URL=https://piedrazul.netlify.app npx playwright test` (en `frontend/`).

## Despliegue continuo

Al flujo `calidad.yml` se le agrega un trabajo `desplegar` que corre solo en `main` y después de que
pasen las pruebas (`needs: pruebas`):

1. Llama al *deploy hook* de Render del backend (y al de Keycloak si cambió `keycloak/`):
   `curl -X POST "$RENDER_DEPLOY_HOOK_BACKEND"`.
2. Construye el frontend y lo publica con la CLI de Netlify:
   `npx netlify-cli deploy --prod --dir frontend/dist/frontend/browser`.
3. Prueba de humo: espera a que `/ready` del backend y la página de inicio respondan.

Los *deploy hooks*, `NETLIFY_AUTH_TOKEN` y `NETLIFY_SITE_ID` van como *secrets* del repositorio.
Como `autoDeploy` está apagado en Render y el sitio de Netlify no publica solo, nada llega a
producción sin pasar las pruebas. Netlify además crea una vista previa por cada pull request.

**Volver a la versión anterior:** en Render, *Rollback* sobre el despliegue anterior; en Netlify,
*Publish deploy* sobre el anterior. Los dos guardan el historial.

## Costos

| Servicio | USD al mes |
|---|---|
| Netlify (frontend) | 0 |
| Render, backend (plan gratuito) | 0 |
| Render, Keycloak (Starter) | 7 |
| Neon (PostgreSQL) | 0 |
| **Total** | **7** |

Si el backend tiene que responder siempre rápido, se pasa también a Starter (USD 7 más).
