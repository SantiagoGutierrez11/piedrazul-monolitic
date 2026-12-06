import { aFecha, aIso, MESES } from '../../../shared/fechas';

// Cálculos del calendario del paso "Fecha y hora". Son funciones puras para probarlas sin Angular.

export interface DiaCalendario {
  dia: number;
  iso: string;
  cupos: number | null; // null: el profesional no atiende o está fuera de la ventana
}

/** "2026-03-17" -> "2026-03-01" */
export function primerDiaDelMes(iso: string): string {
  return `${iso.slice(0, 7)}-01`;
}

/** Primer día del mes que queda `delta` meses antes (negativo) o después. */
export function moverMes(mesIso: string, delta: number): string {
  const mes = aFecha(mesIso);
  return aIso(new Date(mes.getFullYear(), mes.getMonth() + delta, 1));
}

/** "2026-04-01" -> "Abril 2026" */
export function tituloDelMes(mesIso: string): string {
  const mes = aFecha(mesIso);
  const nombre = MESES[mes.getMonth()];
  return `${nombre.charAt(0).toUpperCase()}${nombre.slice(1)} ${mes.getFullYear()}`;
}

/** Días del mes en una cuadrícula que empieza en domingo; los huecos antes del día 1 van en null. */
export function celdasDelMes(mesIso: string, cupos: Map<string, number>): (DiaCalendario | null)[] {
  const inicio = aFecha(mesIso);
  const diasDelMes = new Date(inicio.getFullYear(), inicio.getMonth() + 1, 0).getDate();
  const celdas: (DiaCalendario | null)[] = Array(inicio.getDay()).fill(null);
  for (let dia = 1; dia <= diasDelMes; dia++) {
    const iso = aIso(new Date(inicio.getFullYear(), inicio.getMonth(), dia));
    celdas.push({ dia, iso, cupos: cupos.get(iso) ?? null });
  }
  return celdas;
}
