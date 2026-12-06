import { celdasDelMes, moverMes, primerDiaDelMes, tituloDelMes } from './calendario';

describe('calendario', () => {
  it('starts the grid on Sunday, leaving blanks before day 1', () => {
    // El 1 de abril de 2026 es miércoles.
    const celdas = celdasDelMes('2026-04-01', new Map());

    expect(celdas.slice(0, 3)).toEqual([null, null, null]);
    expect(celdas[3]).toEqual({ dia: 1, iso: '2026-04-01', cupos: null });
    expect(celdas.length).toBe(3 + 30);
  });

  it('shows the free slots only on the days that have them', () => {
    const celdas = celdasDelMes('2026-04-01', new Map([['2026-04-08', 5]]));

    expect(celdas.find((celda) => celda?.iso === '2026-04-08')?.cupos).toBe(5);
    expect(celdas.find((celda) => celda?.iso === '2026-04-09')?.cupos).toBeNull();
  });

  it('moves between months across the year', () => {
    expect(moverMes('2026-12-01', 1)).toBe('2027-01-01');
    expect(moverMes('2026-01-01', -1)).toBe('2025-12-01');
    expect(primerDiaDelMes('2026-03-17')).toBe('2026-03-01');
  });

  it('writes the month title in Spanish', () => {
    expect(tituloDelMes('2026-04-01')).toBe('Abril 2026');
  });
});
