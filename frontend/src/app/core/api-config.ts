// URL base del backend FastAPI (monolito modular).
// En el equipo (ng serve, docker compose o pruebas) se usa el backend local;
// publicado en Netlify se usa el backend desplegado en Render.
const BACKEND_EN_LA_NUBE = 'https://piedrazul-backend-tf5h.onrender.com/api/v1';
const BACKEND_LOCAL = 'http://localhost:8000/api/v1';

const enLocal = ['localhost', '127.0.0.1'].includes(globalThis.location?.hostname ?? 'localhost');

export const API_BASE_URL = enLocal ? BACKEND_LOCAL : BACKEND_EN_LA_NUBE;
