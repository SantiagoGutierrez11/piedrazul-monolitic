import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { GroupedBarChart, SerieBarras, pasoDelEje } from './grouped-bar-chart';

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

  it('draws one bar per doctor in each month, with the month names on the axis', () => {
    const page = render();

    expect(page.querySelectorAll('rect.barra').length).toBe(6);
    expect([...page.querySelectorAll('.eje--x')].map((t) => t.textContent!.trim())).toEqual(MESES);
  });

  it('shows the title and a legend with every doctor', () => {
    const page = render();

    expect(page.querySelector('.grafico__titulo')!.textContent).toContain('Citas 2026');
    expect([...page.querySelectorAll('.leyenda li')].map((li) => li.textContent!.trim())).toEqual([
      'Dra. Laura Muñoz',
      'Dr. Juan Pérez',
    ]);
  });

  it('gives each doctor their own color', () => {
    const page = render();
    const colores = [...page.querySelectorAll('rect.barra')].map((r) => r.getAttribute('fill'));

    expect(colores[0]).not.toBe(colores[1]);
    expect(colores[0]).toBe(colores[2]);
  });

  it('scales the bars to the biggest value and leaves a flat bar for zero', () => {
    const page = render();
    const altos = [...page.querySelectorAll('rect.barra')].map((r) => Number(r.getAttribute('height')));

    // Orden: Ene (Laura, Juan), Feb (Laura, Juan), Mar (Laura, Juan).
    expect(altos[0]).toBeGreaterThan(altos[1]);
    expect(altos[2]).toBe(0);
    expect(altos[0]).toBeGreaterThan(altos[3]);
  });

  it('describes every bar for the mouse and offers the same data as a table for screen readers', () => {
    const page = render();

    expect(page.querySelector('rect.barra title')!.textContent).toBe(
      'Dra. Laura Muñoz · Ene: 4 citas',
    );
    expect(page.querySelectorAll('table tbody tr').length).toBe(3);
    expect(page.querySelector('svg')!.getAttribute('aria-label')).toBe('Citas 2026');
  });

  it('keeps a readable axis when there are no appointments at all', () => {
    TestBed.overrideComponent(Anfitrion, { set: { template: '<app-grouped-bar-chart titulo="t" [categorias]="[\'Ene\']" [series]="[]" />' } });
    const page = render();

    expect(page.querySelectorAll('rect.barra').length).toBe(0);
    expect(page.querySelectorAll('.eje--y').length).toBeGreaterThan(1);
  });
});

describe('pasoDelEje', () => {
  it.each([
    [0, 1],
    [4, 1],
    [10, 2],
    [23, 5],
    [100, 20],
    [480, 100],
  ])('for a maximum of %i the axis steps by %i', (maximo, paso) => {
    expect(pasoDelEje(maximo)).toBe(paso);
  });
});
