import { Component, computed, input } from '@angular/core';

export interface SerieBarras {
  nombre: string;
  valores: number[];
}

interface Barra {
  x: number;
  y: number;
  ancho: number;
  alto: number;
  color: string;
  titulo: string;
}

// Los tres primeros son los del prototipo (Figma); los demás se distinguen bien entre sí.
export const COLORES_SERIES = [
  '#2563eb',
  '#f97316',
  '#059669',
  '#7c3aed',
  '#dc2626',
  '#0891b2',
  '#db2777',
  '#ca8a04',
];

const ANCHO = 900;
const ALTO = 300;
const IZQUIERDA = 80; // espacio para la etiqueta del eje y sus valores
const ARRIBA = 12;
const BASE = 262; // línea donde se apoyan las barras; debajo van las categorías
const ALTURA_UTIL = BASE - ARRIBA;
const BARRA_MAXIMA = 16;

const colorDe = (indice: number) => COLORES_SERIES[indice % COLORES_SERIES.length];

/** Valores del eje vertical: de cero a un tope redondo, en tres o menos tramos. */
export function marcasDelEje(maximo: number): number[] {
  const pasos = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000];
  const paso = pasos.find((p) => Math.ceil(maximo / p) <= 3) ?? Math.ceil(maximo / 3);
  const tramos = Math.max(1, Math.ceil(maximo / paso));
  return Array.from({ length: tramos + 1 }, (_, i) => i * paso);
}

/** Gráfico de barras agrupadas en SVG: una barra por serie dentro de cada categoría. */
@Component({
  selector: 'app-grouped-bar-chart',
  templateUrl: './grouped-bar-chart.html',
  styleUrl: './grouped-bar-chart.scss',
})
export class GroupedBarChart {
  /** Título visible del gráfico; también lo leen los lectores de pantalla. */
  readonly titulo = input.required<string>();
  readonly categorias = input.required<string[]>();
  readonly series = input.required<SerieBarras[]>();
  readonly etiquetaEje = input('Cantidad');

  readonly ancho = ANCHO;
  readonly alto = ALTO;
  readonly base = BASE;
  readonly izquierda = IZQUIERDA;

  readonly leyenda = computed(() =>
    this.series().map((serie, i) => ({ nombre: serie.nombre, color: colorDe(i) })),
  );

  readonly marcas = computed(() => {
    const valores = marcasDelEje(Math.max(0, ...this.series().flatMap((serie) => serie.valores)));
    const tope = valores[valores.length - 1];
    return valores.map((valor) => ({ valor, y: BASE - (valor / tope) * ALTURA_UTIL }));
  });

  // Las barras se miden contra el valor más alto del eje, como en el prototipo.
  readonly grupos = computed(() => {
    const categorias = this.categorias();
    const series = this.series();
    const marcas = this.marcas();
    const tope = marcas[marcas.length - 1].valor;
    const anchoGrupo = (ANCHO - IZQUIERDA) / Math.max(1, categorias.length);
    const anchoBarra = Math.min(BARRA_MAXIMA, (anchoGrupo * 0.84) / Math.max(1, series.length));

    return categorias.map((categoria, c) => {
      const centro = IZQUIERDA + (c + 0.5) * anchoGrupo;
      const inicio = centro - (anchoBarra * series.length) / 2;
      const barras: Barra[] = series.map((serie, s) => {
        const valor = serie.valores[c] ?? 0;
        const alto = (valor / tope) * ALTURA_UTIL;
        return {
          x: inicio + s * anchoBarra,
          y: BASE - alto,
          ancho: Math.max(1, anchoBarra - 3),
          alto,
          color: colorDe(s),
          titulo: `${serie.nombre} · ${categoria}: ${valor} ${valor === 1 ? 'cita' : 'citas'}`,
        };
      });
      return { categoria, centro, barras };
    });
  });
}
