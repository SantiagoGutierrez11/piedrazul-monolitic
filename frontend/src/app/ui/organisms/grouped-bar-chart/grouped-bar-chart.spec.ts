import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { COLORES_SERIES, GroupedBarChart, SerieBarras, marcasDelEje } from './grouped-bar-chart';

const MESES = ['Ene', 'Feb', 'Mar'];
const SERIES: SerieBarras[] = [
  { nombre: 'Dra. Laura Muñoz', valores: [4, 0, 2] },
  { nombre: 'Dr. Juan Pérez', valores: [1, 3, 0] },
];

@Component({
  imports: [GroupedBarChart],
  template: `<app-grouped-bar-chart titulo="Citas 2026" [categorias]="meses" [series]="series" />`,
})
class Anfitrion {
  readonly meses = MESES;
  readonly series = SERIES;
}

describe('GroupedBarChart', () => {
  function render() {
    const fixture = TestBed.createComponent(Anfitrion);
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  const barras = (page: HTMLElement) => [...page.querySelectorAll('rect.barra')];

  it('draws one bar per doctor in each month, with the month names below', () => {
    const page = render();

    expect(barras(page).length).toBe(6);
    expect([...page.querySelectorAll('.eje')].map((t) => t.textContent!.trim())).toEqual(MESES);
  });

  it('shows a legend with every doctor', () => {
    const page = render();

    expect([...page.querySelectorAll('.leyenda li')].map((li) => li.textContent!.trim())).toEqual([
      'Dra. Laura Muñoz',
      'Dr. Juan Pérez',
    ]);
  });

  it('gives each doctor the colors of the prototype, in order', () => {
    const colores = barras(render()).map((r) => r.getAttribute('fill'));

    // Orden: Ene (Laura, Juan), Feb (Laura, Juan), Mar (Laura, Juan).
    expect(colores.slice(0, 2)).toEqual([COLORES_SERIES[0], COLORES_SERIES[1]]);
    expect(COLORES_SERIES.slice(0, 3)).toEqual(['#2563eb', '#f97316', '#059669']);
    expect(colores[2]).toBe(colores[0]);
  });

  it('shows the title, the axis label and round values on the vertical axis', () => {
    const page = render();

    expect(page.querySelector('figcaption')!.textContent!.trim()).toBe('Citas 2026');
    expect(page.querySelector('.etiqueta-eje')!.textContent!.trim()).toBe('Cantidad');
    expect([...page.querySelectorAll('.valor-eje')].map((t) => t.textContent!.trim())).toEqual([
      '0',
      '2',
      '4',
    ]);
    expect(marcasDelEje(12)).toEqual([0, 5, 10, 15]);
    expect(marcasDelEje(0)).toEqual([0, 1]);
  });

  it('scales the bars to the biggest value and leaves a flat bar for zero', () => {
    const altos = barras(render()).map((r) => Number(r.getAttribute('height')));

    expect(altos[0]).toBe(Math.max(...altos));
    expect(altos[0]).toBeGreaterThan(altos[3]);
    expect(altos[3]).toBeGreaterThan(altos[1]);
    expect(altos[2]).toBe(0);
  });

  it('describes every bar for the mouse and the whole chart for screen readers', () => {
    const page = render();

    expect(page.querySelector('rect.barra title')!.textContent).toBe(
      'Dra. Laura Muñoz · Ene: 4 citas',
    );
    expect(page.querySelector('svg')!.getAttribute('aria-label')).toBe('Citas 2026');
  });

  it('draws only the months when there are no series', () => {
    TestBed.overrideComponent(Anfitrion, {
      set: {
        template: '<app-grouped-bar-chart titulo="t" [categorias]="[\'Ene\']" [series]="[]" />',
      },
    });
    const page = render();

    expect(barras(page).length).toBe(0);
    expect(page.querySelectorAll('.eje').length).toBe(1);
  });
});
