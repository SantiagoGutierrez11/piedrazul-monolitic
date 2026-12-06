import { HttpErrorResponse } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { mensajeDeError } from '../../shared/error-messages';
import { ahoraIso, fechaLarga, horaAmPm, hoyIso } from '../../shared/fechas';
import { Appointment } from '../appointments/models/appointment.model';
import { AppointmentService } from '../appointments/services/appointment.service';
import {
  AVISO_CANCELACION_TARDIA,
  MIN_MOTIVO_CANCELACION,
  conArticulo,
  puedeCancelar,
  separarCitas,
} from './citas.reglas';

// Estado compartido por Inicio y Mis Citas: las citas del paciente y su cancelación.
// Se provee en cada componente, así cada pantalla carga sus datos al abrirse.
@Injectable()
export class CitasDelPaciente {
  private readonly appointmentService = inject(AppointmentService);

  readonly citas = signal<Appointment[] | null>(null);
  readonly error = signal('');
  readonly aviso = signal('');
  readonly porCancelar = signal<Appointment | null>(null);
  readonly cancelando = signal(false);
  // La cita recién cancelada sigue en "Próximas" (como "Cancelada") hasta que se vuelva a cargar la lista.
  private readonly recienCancelada = signal<number | null>(null);

  private readonly separadas = computed(() =>
    separarCitas(this.citas() ?? [], hoyIso(), this.recienCancelada()),
  );
  readonly proximas = computed(() => this.separadas().proximas);
  readonly historial = computed(() => this.separadas().historial);
  /** La próxima cita que sigue activa. */
  readonly siguiente = computed(
    () => this.proximas().find((cita) => cita.status !== 'CANCELADA') ?? null,
  );

  readonly mensajeCancelacion = computed(() => {
    const cita = this.porCancelar();
    return cita
      ? `${fechaLarga(cita.date)}, ${horaAmPm(cita.startTime)}, con ${conArticulo(cita.doctorName)}. Esta acción no se puede deshacer.`
      : '';
  });

  /** Texto que explica por qué una cita ya no se puede cancelar. */
  readonly avisoCancelacionTardia = AVISO_CANCELACION_TARDIA;
  readonly minimoMotivo = MIN_MOTIVO_CANCELACION;

  /** Se puede cancelar mientras no haya llegado la hora de la cita. */
  puedeCancelar(cita: Appointment): boolean {
    return puedeCancelar(cita, ahoraIso());
  }

  cargar(): void {
    this.appointmentService.mine().subscribe({
      next: (citas) => {
        this.recienCancelada.set(null);
        this.citas.set(citas);
      },
      error: (response: HttpErrorResponse) => {
        this.citas.set([]);
        this.error.set(mensajeDeError(response, 'No fue posible cargar tus citas.'));
      },
    });
  }

  pedirCancelacion(cita: Appointment): void {
    this.aviso.set('');
    this.error.set('');
    if (!this.puedeCancelar(cita)) {
      this.error.set(AVISO_CANCELACION_TARDIA);
      return;
    }
    this.porCancelar.set(cita);
  }

  descartarCancelacion(): void {
    this.porCancelar.set(null);
  }

  confirmarCancelacion(motivo: string): void {
    const cita = this.porCancelar();
    if (!cita) {
      return;
    }
    this.cancelando.set(true);
    this.appointmentService.cancelMine(cita.appointmentId, motivo).subscribe({
      next: () => {
        const cancelada: Appointment = { ...cita, status: 'CANCELADA' };
        this.cancelando.set(false);
        this.porCancelar.set(null);
        this.citas.update((citas) =>
          (citas ?? []).map((c) => (c.appointmentId === cancelada.appointmentId ? cancelada : c)),
        );
        this.recienCancelada.set(cancelada.appointmentId);
        this.aviso.set(
          `El horario del ${fechaLarga(cita.date).toLowerCase()} quedó libre para otro paciente.`,
        );
      },
      error: (response: HttpErrorResponse) => {
        this.cancelando.set(false);
        this.porCancelar.set(null);
        this.error.set(mensajeDeError(response, 'No fue posible cancelar la cita.'));
      },
    });
  }
}
