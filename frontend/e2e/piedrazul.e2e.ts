import { expect, Page, test } from '@playwright/test';

// Usuarios de prueba del realm (solo desarrollo, ver README).
const PACIENTE = { email: 'paciente@piedrazul.com', password: 'paciente123' };
const AGENDADOR = { email: 'agendador@piedrazul.com', password: 'agendador123' };

async function iniciarSesion(page: Page, usuario: { email: string; password: string }) {
  await page.goto('/login');
  await page.locator('#email').fill(usuario.email);
  await page.locator('#password').fill(usuario.password);
  await page.getByRole('button', { name: 'Iniciar sesión' }).click();
}

async function abrirMisCitas(page: Page) {
  await page.goto('/paciente/citas');
  await expect(page.getByText('Cargando tus citas...')).toHaveCount(0);
}

const proximas = (page: Page) =>
  page.locator('section').filter({ has: page.getByRole('heading', { name: 'Próximas' }) });

async function cancelarProxima(page: Page) {
  await proximas(page).getByRole('button', { name: 'Cancelar' }).first().click();
  // La cancelación exige la justificación del paciente.
  await page.getByLabel('¿Por qué cancelas la cita?').fill('Prueba E2E: libero el horario');
  await page.getByRole('button', { name: 'Sí, cancelar cita' }).click();
  await expect(page.getByText('Tu cita fue cancelada.')).toBeVisible();
}

/**
 * Agenda una Consulta General en el último día disponible del mes visible.
 * Prueba varias franjas porque hoy una franja cancelada aparece libre pero el backend la rechaza
 * (hallazgo 1 del informe).
 */
async function agendar(page: Page) {
  await page.goto('/appointments/agendar');
  await page.getByRole('button', { name: /^Consulta General/ }).click();
  await page.getByRole('button', { name: 'Siguiente' }).click();
  await page.locator('button.profesional').filter({ hasText: 'Laura Muñoz' }).click();
  await page.getByRole('button', { name: 'Siguiente' }).click();

  const exito = page.getByRole('heading', { name: '¡Cita Agendada Exitosamente!' });
  for (let intento = 0; intento < 8; intento++) {
    await page.locator('button.calendario__dia:enabled').last().click();
    await page.locator('button.selector__boton:enabled').click();
    const libres = page.locator('.selector__lista button:enabled');
    await expect(libres.first()).toBeVisible();
    expect(await libres.count(), 'No quedan franjas para probar').toBeGreaterThan(intento);
    await libres.nth(intento).click();
    await page.getByRole('button', { name: 'Siguiente', exact: true }).click();

    const respuesta = page.waitForResponse((r) => r.url().endsWith('/appointments/autonomous'));
    await page.getByRole('button', { name: 'Confirmar Cita' }).click();
    const estado = (await respuesta).status();
    if (estado === 201) {
      await expect(exito).toBeVisible();
      return;
    }
    expect(estado, 'Solo se reintenta si la franja está ocupada').toBe(409);
  }
  throw new Error('No fue posible agendar en 8 franjas');
}

test('E2E-01 cada rol llega a su pantalla y una clave errada se rechaza', async ({ page, browser }) => {
  await iniciarSesion(page, AGENDADOR);
  await expect(page).toHaveURL(/\/panel\/agenda/);

  const otro = await (await browser.newContext()).newPage();
  await iniciarSesion(otro, { email: PACIENTE.email, password: 'clave-errada' });
  await expect(otro.getByText('Correo o contraseña incorrectos')).toBeVisible();
  await expect(otro).toHaveURL(/\/login/);
});

test('E2E-02 la cita agendada sigue ahí al recargar', async ({ page }) => {
  await iniciarSesion(page, PACIENTE);
  await expect(page).toHaveURL(/\/paciente\/inicio/);

  // Deja a la paciente sin cita activa para que la prueba se pueda repetir.
  await abrirMisCitas(page);
  const activas = proximas(page).getByRole('button', { name: 'Cancelar' });
  if ((await activas.count()) > 0) {
    await cancelarProxima(page);
    await expect(activas).toHaveCount(0);
  }

  await agendar(page);
  await abrirMisCitas(page);
  await expect(activas).toHaveCount(1);
  await expect(proximas(page)).toContainText('Laura Muñoz');

  await page.reload();
  await expect(activas).toHaveCount(1);
  await expect(proximas(page)).toContainText('Laura Muñoz');
});

test('E2E-03 la cita cancelada no vuelve al recargar', async ({ page }) => {
  await iniciarSesion(page, PACIENTE);
  await expect(page).toHaveURL(/\/paciente\/inicio/);
  await abrirMisCitas(page);
  const activas = proximas(page).getByRole('button', { name: 'Cancelar' });
  if ((await activas.count()) === 0) {
    await agendar(page);
    await abrirMisCitas(page);
  }

  await cancelarProxima(page);
  await page.reload();
  await expect(page.getByText('No tienes citas programadas.')).toBeVisible();
});

test('E2E-04 un paciente no puede abrir la agenda del personal', async ({ page }) => {
  await iniciarSesion(page, PACIENTE);
  await expect(page).toHaveURL(/\/paciente\/inicio/);
  await page.goto('/appointments/listar');
  await expect(page).toHaveURL(/\/paciente\/inicio/);
});
