import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { API_BASE_URL } from '../../../core/api-config';
import { AuthService } from '../../../core/auth/auth.service';
import { MonthlyReport } from '../models/appointment.model';
import { MESES_CORTOS, ReporteMensual } from './reporte-mensual';

const URL = `${API_BASE_URL}/appointments/report/monthly`;
const ANIO = new Date().getFullYear();

const ceros = (...pares: [number, number][]) => {
  const meses = Array(12).fill(0);
  pares.forEach(([mes, n]) => (meses[mes] = n));
  return meses;
};

const REPORTE: MonthlyReport = {
  year: ANIO,
  doctors: [
    { doctorId: 1, doctorName: 'Dra. Laura Muñoz', counts: ceros([0, 4], [9, 2]), total: 6 },
    { doctorId: 2, doctorName: 'Dr. Juan Pérez', counts: ceros([0, 1], [9, 7]), total: 8 },
  ],
  monthTotals: ceros([0, 5], [9, 9]),
  total: 14,
  availableYears: [ANIO, ANIO - 1],
};

function render() {
  TestBed.configureTestingModule({
    imports: [ReporteMensual],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideRouter([]),
      { provide: AuthService, useValue: { homeUrl: () => '/panel/medico' } },
    ],
  });
  const fixture = TestBed.createComponent(ReporteMensual);
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();
  const page = () => {
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  };
  return { fixture, http, page };
}

const pedido = (http: HttpTestingController, anio: number) =>
  http.expectOne((req) => req.url === URL && req.params.get('year') === String(anio));

const tarjetas = (pantalla: HTMLElement) =>
  [...pantalla.querySelectorAll('app-stat-card')].map((t) =>
    [...t.children].map((hijo) => hijo.textContent!.trim()).join(' '),
  );

const botones = (pantalla: HTMLElement) =>
  [...pantalla.querySelectorAll<HTMLButtonElement>('.filtros button')];

describe('ReporteMensual', () => {
  it('opens on the current year with the chart of every doctor, like the prototype', () => {
    const { http, page } = render();
    pedido(http, ANIO).flush(REPORTE);

    const pantalla = page();
    expect(pantalla.querySelector('h1')!.textContent).toContain('Citas por mes');
    expect(pantalla.querySelector('figcaption')!.textContent).toContain(
      `Cantidad de Citas por Mes y Médico en ${ANIO}`,
    );
    expect(pantalla.querySelectorAll('rect.barra').length).toBe(24);
    expect([...pantalla.querySelectorAll('.eje')].map((t) => t.textContent!.trim())).toEqual(
      MESES_CORTOS,
    );
    expect(pantalla.querySelector('.leyenda')!.textContent).toContain('Dr. Juan Pérez');
  });

  it('shows the total, the month and the doctor with the most appointments', () => {
    const { http, page } = render();
    pedido(http, ANIO).flush(REPORTE);

    expect(tarjetas(page())).toEqual([
      `Citas en ${ANIO} 14`,
      'Mes con más citas 9 octubre',
      'Médico con más citas 8 Dr. Juan Pérez',
    ]);
  });

  it('offers the report type, the years with appointments and the Search and Close buttons', () => {
    const { http, page } = render();
    pedido(http, ANIO).flush(REPORTE);

    const pantalla = page();
    const [tipo, anio] = [...pantalla.querySelectorAll('select')];
    expect([...tipo.options].map((o) => o.textContent!.trim())).toEqual(['Por mes y médico']);
    expect([...anio.options].map((o) => o.textContent!.trim())).toEqual([`${ANIO}`, `${ANIO - 1}`]);
    expect(botones(pantalla).map((b) => b.textContent!.trim())).toEqual(['Buscar', 'Cerrar']);
  });

  it('waits for Search before loading another year', () => {
    const { fixture, http, page } = render();
    pedido(http, ANIO).flush(REPORTE);

    fixture.componentInstance.anioElegido.set(ANIO - 1);
    http.expectNone(URL + `?year=${ANIO - 1}`);

    botones(page())[0].click();
    pedido(http, ANIO - 1).flush({ ...REPORTE, year: ANIO - 1 });
    expect(page().querySelector('figcaption')!.textContent).toContain(`en ${ANIO - 1}`);
  });

  it('ignores a late answer for a year that is no longer requested', () => {
    const { fixture, http, page } = render();
    const primero = pedido(http, ANIO);

    fixture.componentInstance.anioElegido.set(ANIO - 1);
    fixture.componentInstance.buscar();
    pedido(http, ANIO - 1).flush({ ...REPORTE, year: ANIO - 1 });
    primero.flush(REPORTE);

    expect(page().querySelector('figcaption')!.textContent).toContain(`en ${ANIO - 1}`);
  });

  it('says so when the year has no appointments, without chart', () => {
    const { http, page } = render();
    pedido(http, ANIO).flush({
      ...REPORTE,
      doctors: REPORTE.doctors.map((d) => ({ ...d, counts: ceros(), total: 0 })),
      monthTotals: ceros(),
      total: 0,
    });

    const pantalla = page();
    expect(pantalla.textContent).toContain(`No hay citas registradas en ${ANIO}.`);
    expect(pantalla.textContent).toContain('Elige otro año.');
    expect(pantalla.querySelector('app-grouped-bar-chart')).toBeNull();
    expect(tarjetas(pantalla)).toEqual([
      `Citas en ${ANIO} 0`,
      'Mes con más citas —',
      'Médico con más citas —',
    ]);
  });

  it('goes back to the main screen of the user with Close', () => {
    const { http, page } = render();
    pedido(http, ANIO).flush(REPORTE);
    const router = TestBed.inject(Router);
    const navegar = vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);

    botones(page())[1].click();

    expect(navegar).toHaveBeenCalledWith('/panel/medico');
  });

  it('shows the error when the report cannot be generated', () => {
    const { http, page } = render();
    pedido(http, ANIO).flush(
      { message: 'El año debe estar entre 2000 y 2100' },
      { status: 400, statusText: 'Bad Request' },
    );

    expect(page().textContent).toContain('El año debe estar entre 2000 y 2100');
  });
});
