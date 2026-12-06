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

/** "Ene", "Feb"... para el eje del gráfico. */
export const MESES_CORTOS = MESES.map((mes) => mes.charAt(0).toUpperCase() + mes.slice(1, 3));

/** Tipos de reporte del selector; por ahora el de la Figura 6 del proyecto. */
export const TIPOS_REPORTE = [{ valor: 'mes-medico', nombre: 'Por mes y médico' }];

// HU E8-HU1: cantidad de citas por mes y médico en el año elegido, con el mes y el médico
// que más citas tuvieron. El reporte se genera al pulsar "Buscar".
@Component({
  selector: 'app-reporte-mensual',
  imports: [FormsModule, Alert, EmptyState, PageHeader, StatCard, GroupedBarChart],
  templateUrl: './reporte-mensual.html',
  styleUrl: './reporte-mensual.scss',
})
export class ReporteMensual implements OnInit {
  private readonly citasApi = inject(AppointmentService);
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  readonly meses = MESES_CORTOS;
  readonly tipos = TIPOS_REPORTE;
  readonly tipo = signal(TIPOS_REPORTE[0].valor);
  /** Año del selector; el reporte cambia solo al pulsar "Buscar". */
  readonly anioElegido = signal(new Date().getFullYear());
  private readonly anioPedido = signal(this.anioElegido());
  readonly reporte = signal<MonthlyReport | null>(null);
  readonly error = signal('');

  readonly anios = computed(() => {
    const anios = this.reporte()?.availableYears ?? [];
    return anios.includes(this.anioElegido()) ? anios : [this.anioElegido(), ...anios];
  });

  readonly series = computed<SerieBarras[]>(() =>
    (this.reporte()?.doctors ?? []).map((medico) => ({
      nombre: medico.doctorName,
      valores: medico.counts,
    })),
  );

  /** Mes con más citas; en un empate gana el primero del año. */
  readonly mesTop = computed(() => {
    const totales = this.reporte()?.monthTotals ?? [];
    const maximo = Math.max(0, ...totales);
    return maximo === 0 ? null : { cantidad: maximo, mes: MESES[totales.indexOf(maximo)] };
  });

  readonly medicoTop = computed(() => {
    const medicos = this.reporte()?.doctors ?? [];
    const top = medicos.reduce<(typeof medicos)[number] | null>(
      (mejor, medico) => (medico.total > (mejor?.total ?? 0) ? medico : mejor),
      null,
    );
    return top ? { cantidad: top.total, nombre: top.doctorName } : null;
  });

  ngOnInit(): void {
    this.buscar();
  }

  buscar(): void {
    this.anioPedido.set(this.anioElegido());
    this.error.set('');
    this.citasApi.monthlyReport(this.anioPedido()).subscribe({
      next: (reporte) => {
        // Si ya se pidió otro año, esta respuesta llegó tarde y se descarta.
        if (reporte.year === this.anioPedido()) {
          this.reporte.set(reporte);
        }
      },
      error: (err) => this.error.set(mensajeDeError(err, 'No se pudo generar el reporte.')),
    });
  }

  cerrar(): void {
    this.router.navigateByUrl(this.auth.homeUrl());
  }
}
