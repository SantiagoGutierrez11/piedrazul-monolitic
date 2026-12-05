import { aFecha } from '../../shared/fechas';
import { Appointment } from '../appointments/models/appointment.model';

// Deben coincidir con las reglas del backend (MIN_CANCELLATION_NOTICE_DAYS y MAX_CANCELLATION_REASON_LENGTH).
export const DIAS_MINIMOS_CANCELACION = 2;
export const MAX_MOTIVO_CANCELACION = 255;
export const AVISO_CANCELACION_TARDIA = `Solo puedes cancelar una cita con al menos ${DIAS_MINIMOS_CANCELACION} días de anticipación.`;

/** Días enteros desde hoy hasta el día de la cita (negativo si ya pasó). */
export function diasHasta(fecha: string, hoy: string): number {
  return Math.round((aFecha(fecha).getTime() - aFecha(hoy).getTime()) / 86_400_000);
}

/** El paciente solo puede cancelar una cita activa con la anticipación mínima. */
export function puedeCancelar(cita: Appointment, hoy: string): boolean {
  return esProxima(cita, hoy) && diasHasta(cita.date, hoy) >= DIAS_MINIMOS_CANCELACION;
}

/** Una cita es "próxima" mientras esté activa y no haya pasado su día. */
export function esProxima(cita: Appointment, hoy: string): boolean {
  return (cita.status === 'AGENDADA' || cita.status === 'REAGENDADA') && cita.date >= hoy;
}

/** Próximas en orden cronológico; el historial, de la más reciente a la más antigua. */
export function separarCitas(citas: Appointment[], hoy: string) {
  const clave = (cita: Appointment) => `${cita.date}T${cita.startTime}`;
  const proximas = citas
    .filter((cita) => esProxima(cita, hoy))
    .sort((a, b) => clave(a).localeCompare(clave(b)));
  const historial = citas
    .filter((cita) => !esProxima(cita, hoy))
    .sort((a, b) => clave(b).localeCompare(clave(a)));
  return { proximas, historial };
}
