# Ejecuta todas las pruebas en orden y se detiene en la primera que falle.
# Uso (desde la raiz del repositorio): powershell -ExecutionPolicy Bypass -File .\verificar.ps1
Set-Location $PSScriptRoot
$PG = "postgresql+psycopg2://postgres:postgres@db:5432/piedrazul_test"

function Paso($nombre, [scriptblock]$comando) {
  Write-Host $nombre -ForegroundColor Cyan
  & $comando
  if ($LASTEXITCODE -ne 0) { Write-Host "FALLO: $nombre" -ForegroundColor Red; Set-Location $PSScriptRoot; exit 1 }
}

Paso "Construir imagen de pruebas" { docker compose build tests }
Paso "Levantar el sistema" { docker compose up -d --build }
foreach ($url in "http://localhost:8000/health", "http://localhost:8080/realms/piedrazul/.well-known/openid-configuration", "http://localhost:4200") {
  Paso "Esperar $url" { curl.exe --silent --fail --retry 60 --retry-delay 3 --retry-all-errors -o NUL $url }
}
Paso "Datos de ejemplo" { docker compose exec -T backend python -m app.seed }
Paso "Backend y cobertura" { docker compose run --rm -e "DATABASE_URL=$PG" tests tests/unit tests/component tests/integration --cov=app --cov-report=term-missing --cov-report=html --cov-fail-under=80 }
Paso "Sistema y aceptacion" { docker compose run --rm tests tests/e2e }
Set-Location frontend
Paso "Dependencias del frontend" { npm ci }
Paso "Frontend y cobertura" { npx ng test --watch=false --coverage }
Paso "Navegador de Playwright" { npx playwright install chromium }
Paso "Punta a punta" { npx playwright test }
Set-Location $PSScriptRoot
Write-Host "TODO EN VERDE" -ForegroundColor Green
