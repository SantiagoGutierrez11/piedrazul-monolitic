import { Component, computed, input, output } from '@angular/core';
import { fechaCompleta, horaAmPm } from '../../../shared/fechas';
import {
  Appointment,
  SERVICE_LABELS,
  STATUS_LABELS,
} from '../../../features/appointments/models/appointment.model';

// Fila de una cita en las listas del paciente (historial y mis citas).
@Component({
  selector: 'app-cita-item',
  templateUrl: './cita-item.html',
  styleUrl: './cita-item.scss',
})
export class CitaItem {
  readonly cita = input.required<Appointment>();
  readonly cancelable = input(false);
  // Texto que explica por qué la cita ya no se puede cancelar; si viene, el botón queda desactivado.
  readonly motivoNoCancelable = input('');
  readonly cancelar = output<Appointment>();

  // Una cita ya cancelada no muestra el botón aunque la lista permita cancelar.
  protected readonly conBoton = computed(
    () => this.cancelable() && this.cita().status !== 'CANCELADA',
  );
  // El color de la etiqueta depende del estado (estado--agendada, estado--cancelada...).
  protected readonly claseEstado = computed(
    () => 'estado estado--' + this.cita().status.toLowerCase(),
  );

  readonly fechaCompleta = fechaCompleta;
  readonly horaAmPm = horaAmPm;
  readonly servicios = SERVICE_LABELS;
  readonly estados = STATUS_LABELS;
}
