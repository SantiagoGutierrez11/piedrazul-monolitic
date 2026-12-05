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
  valor: number;
  titulo: string;
}

interface Marca {
  valor: number;
  y: number;
}

// Colores distinguibles entre sí (también para daltonismo); se reparten en orden entre las series.
export const COLORES_SERIES = [
  '#2563eb',
  '#f97316',
  '#059669',
  '#7c3aed',
  '#dc2626',
  '#0891b2',
  '#ca8a04',
  '#db2777',
];

const ANCHO = 900;
const ALTO = 380;
const MARGEN = { izquierda: 56, derecha: 16, arriba: 16, abajo: 40 };
const MARCAS_DESEADAS = 5;

/** Paso "redondo" (1, 2, 5, 10, 20, 50...) para que el eje tenga unas cinco marcas enteras. */
export function pasoDelEje(maximo: number): number {
  const bruto = Math.max(1, maximo) / MARCAS_DESEADAS;
  const potencia = 10 ** Math.floor(Math.log10(bruto));
  const paso = [1, 2, 5, 10].map((m) => m * potencia).find((candidato) => candidato >= bruto)!;
  return Math.max(1, Math.round(paso));
}

/** Gráfico de barras agrupadas en SVG: una barra por serie dentro de cada categoría (Figura 6). */
@Component({
  selector: 'app-grouped-bar-chart',
  templateUrl: './grouped-bar-chart.html',
  styleUrl: './grouped-bar-chart.scss',
})
export class GroupedBarChart {
  readonly titulo = input.required<string>();
  readonly categorias = input.required<string[]>();
  readonly series = input.required<SerieBarras[]>();
  readonly etiquetaY = input('Cantidad');

  readonly ancho = ANCHO;
  readonly alto = ALTO;
  readonly izquierda = MARGEN.izquierda;
  readonly derecha = ANCHO - MARGEN.derecha;
  readonly base = ALTO - MARGEN.abajo;
  readonly colores = COLORES_SERIES;

  readonly leyenda = computed(() =>
    this.series().map((serie, i) => ({
      nombre: serie.nombre,
      color: COLORES_SERIES[i % COLORES_SERIES.length],
    })),
  );

  readonly marcas = computed<Marca[]>(() => {
    const maximo = Math.max(0, ...this.series().flatMap((serie) => serie.valores));
    const paso = pasoDelEje(maximo);
    const tope = Math.max(paso, Math.ceil(maximo / paso) * paso);
    const alturaUtil = ALTO - MARGEN.arriba - MARGEN.abajo;
    const marcas: Marca[] = [];
    for (let valor = 0; valor <= tope; valor += paso) {
      marcas.push({ valor, y: ALTO - MARGEN.abajo - (valor / tope) * alturaUtil });
    }
    return marcas;
  });

  readonly grupos = computed(() => {
    const categorias = this.categorias();
    const series = this.series();
    const tope = this.marcas().at(-1)?.valor ?? 1;
    const alturaUtil = ALTO - MARGEN.arriba - MARGEN.abajo;
    const anchoGrupo = (ANCHO - MARGEN.izquierda - MARGEN.derecha) / Math.max(1, categorias.length);
    const anchoBarra = (anchoGrupo * 0.78) / Math.max(1, series.length);

    return categorias.map((categoria, c) => {
      const inicio = MARGEN.izquierda + c * anchoGrupo + anchoGrupo * 0.11;
      const barras: Barra[] = series.map((serie, s) => {
        const valor = serie.valores[c] ?? 0;
        const alto = (valor / tope) * alturaUtil;
        return {
          x: inicio + s * anchoBarra,
          y: ALTO - MARGEN.abajo - alto,
          ancho: Math.max(1, anchoBarra - 1),
          alto,
          color: COLORES_SERIES[s % COLORES_SERIES.length],
          valor,
          titulo: `${serie.nombre} · ${categoria}: ${valor} ${valor === 1 ? 'cita' : 'citas'}`,
        };
      });
      return { categoria, centro: MARGEN.izquierda + c * anchoGrupo + anchoGrupo / 2, barras };
    });
  });
}
