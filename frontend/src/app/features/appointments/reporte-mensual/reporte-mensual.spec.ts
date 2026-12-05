import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router } from '@angular/router';
import { API_BASE_URL } from '../../../core/api-config';
import { AuthService } from '../../../core/auth/auth.service';
import { MonthlyReport } from '../models/appointment.model';
import { MESES_CORTOS, ReporteMensual, tituloDelReporte } from './reporte-mensual';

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
    { doctorId: 1, doctorName: 'Dra. Laura Muñoz', counts: ceros([0, 4], [2, 2]), total: 6 },
    { doctorId: 2, doctorName: 'Dr. Juan Pérez', counts: ceros([0, 1], [1, 3]), total: 4 },
  ],
  monthTotals: ceros([0, 5], [1, 3], [2, 2]),
  total: 10,
  availableYears: [ANIO, ANIO - 1],
};

function render() {
  const irA = vi.fn();
  TestBed.configureTestingModule({
    imports: [ReporteMensual],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: AuthService, useValue: { homeUrl: () => '/panel/medico' } },
      { provide: Router, useValue: { navigateByUrl: irA } },
    ],
  });
  const fixture = TestBed.createComponent(ReporteMensual);
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();
  const page = () => {
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  };
  return { fixture, http, page, irA };
}

const pedido = (http: HttpTestingController, anio: number) =>
  http.expectOne((req) => req.url === URL && req.params.get('year') === String(anio));

describe('ReporteMensual', () => {
  it('opens on the current year and draws the chart with the title of Figure 6', () => {
    const { http, page } = render();
    pedido(http, ANIO).flush(REPORTE);

    const pantalla = page();
    expect(pantalla.querySelector('.grafico__titulo')!.textContent).toContain(
      `Cantidad de Citas por Mes y Médico en ${ANIO}`,
    );
    expect(pantalla.querySelectorAll('rect.barra').length).toBe(24);
    expect([...pantalla.querySelectorAll('.eje--x')].map((t) => t.textContent!.trim())).toEqual(
      MESES_CORTOS,
    );
    expect(pantalla.querySelector('.leyenda')!.textContent).toContain('Dr. Juan Pérez');
  });

  it('has the year and type filters with Buscar and Cerrar buttons', () => {
    const { http, page } = render();
    pedido(http, ANIO).flush(REPORTE);

    const pantalla = page();
    expect(pantalla.textContent).toContain('Tipo');
    expect(pantalla.textContent).toContain('Por mes y médico');
    expect(pantalla.textContent).toContain('Año');
    expect([...pantalla.querySelectorAll('select')[1].options].map((o) => o.textContent!.trim())).toEqual(
      [`${ANIO}`, `${ANIO - 1}`],
    );
    const botones = [...pantalla.querySelectorAll('.filtros__acciones button')].map((b) => b.textContent!.trim());
    expect(botones).toEqual(['Buscar', 'Cerrar']);
  });

  it('asks for the chosen year only when Buscar is pressed', () => {
    const { fixture, http, page } = render();
    pedido(http, ANIO).flush(REPORTE);

    fixture.componentInstance.cambiarAnio(ANIO - 1);
    http.expectNone((req) => req.url === URL);
    page().querySelector<HTMLButtonElement>('button[type="submit"]')!.click();

    pedido(http, ANIO - 1).flush({ ...REPORTE, year: ANIO - 1 });
    expect(page().querySelector('.grafico__titulo')!.textContent).toContain(`en ${ANIO - 1}`);
  });

  it('can show only the monthly total, without splitting by doctor', () => {
    const { fixture, http, page } = render();
    pedido(http, ANIO).flush(REPORTE);

    fixture.componentInstance.cambiarTipo('MES');
    fixture.componentInstance.buscar();
    pedido(http, ANIO).flush(REPORTE);

    const pantalla = page();
    expect(pantalla.querySelectorAll('rect.barra').length).toBe(12);
    expect(pantalla.querySelector('.grafico__titulo')!.textContent).toContain('Cantidad de Citas por Mes en');
  });

  it('highlights the busiest month and the doctor with the most appointments', () => {
    const { fixture, http, page } = render();
    pedido(http, ANIO).flush(REPORTE);
    page();

    expect(fixture.componentInstance.mesPico()).toEqual({ mes: 'enero', total: 5 });
    expect(fixture.componentInstance.medicoConMas()!.doctorName).toBe('Dra. Laura Muñoz');
  });

  it('says so when the year has no appointments', () => {
    const { http, page } = render();
    pedido(http, ANIO).flush({
      ...REPORTE,
      doctors: REPORTE.doctors.map((d) => ({ ...d, counts: ceros(), total: 0 })),
      monthTotals: ceros(),
      total: 0,
    });

    expect(page().textContent).toContain(`No hay citas registradas en ${ANIO}`);
  });

  it('shows the error when the report cannot be generated', () => {
    const { http, page } = render();
    pedido(http, ANIO).flush({ message: 'El año debe estar entre 2000 y 2100' }, { status: 400, statusText: 'Bad Request' });

    expect(page().textContent).toContain('El año debe estar entre 2000 y 2100');
  });

  it('goes back to the home panel of the role when closing', () => {
    const { http, page, irA } = render();
    pedido(http, ANIO).flush(REPORTE);

    [...page().querySelectorAll<HTMLButtonElement>('.filtros__acciones button')]
      .find((b) => b.textContent!.includes('Cerrar'))!
      .click();

    expect(irA).toHaveBeenCalledWith('/panel/medico');
  });
});

describe('tituloDelReporte', () => {
  it('names the report like Figure 6', () => {
    expect(tituloDelReporte('MES_Y_MEDICO', 2025)).toBe('Cantidad de Citas por Mes y Médico en 2025');
  });
});
