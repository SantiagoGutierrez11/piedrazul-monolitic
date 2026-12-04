#!/usr/bin/env bash
# Ejecuta todas las pruebas en orden y se detiene en la primera que falle.
# Uso (desde la raíz del repositorio): bash verificar.sh
set -euo pipefail
cd "$(dirname "$0")"
trap 'echo "FALLO: revisa el paso anterior"' ERR
PG=postgresql+psycopg2://postgres:postgres@db:5432/piedrazul_test

echo "1/5 Levantando el sistema"
docker compose build tests
docker compose up -d --build
for url in http://localhost:8000/health http://localhost:8080/realms/piedrazul/.well-known/openid-configuration http://localhost:4200; do
  curl --silent --fail --retry 60 --retry-delay 3 --retry-all-errors -o /dev/null "$url"
done
docker compose exec -T backend python -m app.seed

echo "2/5 Backend: unitarias, componente, integración y cobertura"
docker compose run --rm -e DATABASE_URL=$PG tests tests/unit tests/component tests/integration \
  --cov=app --cov-report=term-missing --cov-report=html --cov-fail-under=80

echo "3/5 Backend: sistema y aceptación"
docker compose run --rm tests tests/e2e

echo "4/5 Frontend: pruebas y cobertura"
(cd frontend && npm ci && npx ng test --watch=false --coverage)

echo "5/5 Punta a punta en el navegador"
(cd frontend && npx playwright install chromium && npx playwright test)

echo "TODO EN VERDE"
