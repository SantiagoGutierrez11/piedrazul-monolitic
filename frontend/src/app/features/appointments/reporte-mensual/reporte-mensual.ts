import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { AuthService } from '../../../core/auth/auth.service';
import { mensajeDeError } from '../../../shared/error-messages';
import { MESES } from '../../../shared/fechas';
import { Alert } from '../../../ui/atoms/alert/alert';
import { EmptyState } from '../../../ui/molecules/empty-state/empty-state';
import { PageHeader } from '../../../ui/molecules/page-header/page-header';
import { StatCard } from '../../../ui/molecules/stat-card/stat-card';
import {
  GroupedBarChart,
  SerieBarras,
} from '../../../ui/organisms/grouped-bar-chart/grouped-bar-chart';
import { MonthlyReport } from '../models/appointment.model';
import { AppointmentService } from '../services/appointment.service';

export type TipoReporte = 'MES_Y_MEDICO' | 'MES';

export const TIPOS_REPORTE: { valor: TipoReporte; etiqueta: string }[] = [
  { valor: 'MES_Y_MEDICO', etiqueta: 'Por mes y médico' },
  { valor: 'MES', etiqueta: 'Por mes' },
];

/** "Ene", "Feb"... para el eje horizontal. */
export const MESES_CORTOS = MESES.map((mes) => mes.charAt(0).toUpperCase() + mes.slice(1, 3));

export function tituloDelReporte(tipo: TipoReporte, anio: number): string {
  return tipo === 'MES_Y_MEDICO'
    ? `Cantidad de Citas por Mes y Médico en ${anio}`
    : `Cantidad de Citas por Mes en ${anio}`;
}

// HU: reporte gráfico de cantidad de citas por mes y médico, para el año que se elija (Figura 6).
@Component({
  selector: 'app-reporte-mensual',
  imports: [FormsModule, Alert, EmptyState, PageHeader, StatCard, GroupedBarChart],
  templateUrl: './reporte-mensual.html',
  styleUrl: './reporte-mensual.scss',
})
export class ReporteMensual implements OnInit {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly citasApi = inject(AppointmentService);

  readonly tipos = TIPOS_REPORTE;
  readonly meses = MESES_CORTOS;

  // Lo que el usuario está eligiendo en los filtros; solo cambia el gráfico al pulsar "Buscar".
  readonly tipoElegido = signal<TipoReporte>('MES_Y_MEDICO');
  readonly anioElegido = signal(new Date().getFullYear());

  readonly reporte = signal<MonthlyReport | null>(null);
  readonly tipoMostrado = signal<TipoReporte>('MES_Y_MEDICO');
  readonly cargando = signal(false);
  readonly error = signal('');

  readonly anios = computed(() => {
    const anios = this.reporte()?.availableYears ?? [];
    return anios.includes(this.anioElegido()) ? anios : [this.anioElegido(), ...anios];
  });

  readonly titulo = computed(() => {
    const reporte = this.reporte();
    return reporte ? tituloDelReporte(this.tipoMostrado(), reporte.year) : '';
  });

  readonly series = computed<SerieBarras[]>(() => {
    const reporte = this.reporte();
    if (!reporte) {
      return [];
    }
    return this.tipoMostrado() === 'MES_Y_MEDICO'
      ? reporte.doctors.map((medico) => ({ nombre: medico.doctorName, valores: medico.counts }))
      : [{ nombre: 'Todas las citas', valores: reporte.monthTotals }];
  });

  readonly mesPico = computed(() => {
    const reporte = this.reporte();
    if (!reporte || reporte.total === 0) {
      return null;
    }
    const maximo = Math.max(...reporte.monthTotals);
    const indice = reporte.monthTotals.indexOf(maximo);
    return { mes: MESES[indice], total: maximo };
  });

  readonly medicoConMas = computed(() => {
    const reporte = this.reporte();
    if (!reporte || reporte.total === 0) {
      return null;
    }
    return reporte.doctors.reduce((mejor, medico) => (medico.total > mejor.total ? medico : mejor));
  });

  ngOnInit(): void {
    this.buscar();
  }

  cambiarTipo(valor: TipoReporte): void {
    this.tipoElegido.set(valor);
  }

  cambiarAnio(valor: number | string): void {
    this.anioElegido.set(Number(valor));
  }

  buscar(): void {
    this.cargando.set(true);
    this.error.set('');
    const tipo = this.tipoElegido();
    this.citasApi.monthlyReport(this.anioElegido()).subscribe({
      next: (reporte) => {
        this.reporte.set(reporte);
        this.tipoMostrado.set(tipo);
        this.cargando.set(false);
      },
      error: (err) => {
        this.cargando.set(false);
        this.error.set(mensajeDeError(err, 'No se pudo generar el reporte.'));
      },
    });
  }

  cerrar(): void {
    void this.router.navigateByUrl(this.auth.homeUrl());
  }
}
