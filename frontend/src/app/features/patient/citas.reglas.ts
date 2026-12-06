import { Appointment } from '../appointments/models/appointment.model';

// Deben coincidir con las reglas del backend (Appointment.cancel_by_patient, MIN_CANCELLATION_REASON_LENGTH
// y MAX_CANCELLATION_REASON_LENGTH).
export const MIN_MOTIVO_CANCELACION = 10;
export const MAX_MOTIVO_CANCELACION = 255;
export const AVISO_CANCELACION_TARDIA =
  'La hora de esta cita ya pasó, por eso no se puede cancelar en línea. Comunícate con Piedrazul.';

/** El paciente puede cancelar una cita activa mientras no haya llegado su hora ("2026-03-09T07:00"). */
export function puedeCancelar(cita: Appointment, ahora: string): boolean {
  const inicio = `${cita.date}T${cita.startTime.slice(0, 5)}`;
  return esProxima(cita, ahora.slice(0, 10)) && inicio > ahora;
}

/** Una cita es "próxima" mientras esté activa y no haya pasado su día. */
export function esProxima(cita: Appointment, hoy: string): boolean {
  return (cita.status === 'AGENDADA' || cita.status === 'REAGENDADA') && cita.date >= hoy;
}

/**
 * Próximas en orden cronológico; el historial, de la más reciente a la más antigua.
 * La cita recién cancelada se deja entre las próximas para que el paciente la vea como "Cancelada".
 */
export function separarCitas(
  citas: Appointment[],
  hoy: string,
  recienCancelada: number | null = null,
) {
  const clave = (cita: Appointment) => `${cita.date}T${cita.startTime}`;
  const proxima = (cita: Appointment) =>
    esProxima(cita, hoy) || cita.appointmentId === recienCancelada;
  const proximas = citas.filter(proxima).sort((a, b) => clave(a).localeCompare(clave(b)));
  const historial = citas
    .filter((cita) => !proxima(cita))
    .sort((a, b) => clave(b).localeCompare(clave(a)));
  return { proximas, historial };
}

/** "Dra. Laura Muñoz" -> "la Dra. Laura Muñoz"; "Dr. Juan Pérez" -> "el Dr. Juan Pérez". */
export function conArticulo(nombre: string): string {
  if (nombre.startsWith('Dra.')) {
    return `la ${nombre}`;
  }
  return nombre.startsWith('Dr.') ? `el ${nombre}` : nombre;
}
