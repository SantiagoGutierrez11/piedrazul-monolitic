import { Component, input, output } from '@angular/core';
import { fechaLarga, horaAmPm } from '../../../shared/fechas';
import {
  Appointment,
  SERVICE_LABELS,
  STATUS_LABELS,
} from '../../../features/appointments/models/appointment.model';
import { StatusBadge } from '../../atoms/status-badge/status-badge';

// Fila de una cita en las listas del paciente (historial y mis citas).
@Component({
  selector: 'app-cita-item',
  imports: [StatusBadge],
  templateUrl: './cita-item.html',
  styleUrl: './cita-item.scss',
})
export class CitaItem {
  readonly cita = input.required<Appointment>();
  readonly cancelable = input(false);
  // Texto que explica por qué la cita ya no se puede cancelar; si viene, el botón queda desactivado.
  readonly motivoNoCancelable = input('');
  readonly cancelar = output<Appointment>();

  readonly fechaLarga = fechaLarga;
  readonly horaAmPm = horaAmPm;
  readonly servicios = SERVICE_LABELS;
  readonly estados = STATUS_LABELS;
}
