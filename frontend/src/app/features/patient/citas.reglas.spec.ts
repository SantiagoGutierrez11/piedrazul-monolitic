import { Appointment } from '../appointments/models/appointment.model';
import {
  AVISO_CANCELACION_TARDIA,
  MIN_MOTIVO_CANCELACION,
  conArticulo,
  puedeCancelar,
  separarCitas,
} from './citas.reglas';

const HOY = '2026-03-09';

function cita(fecha: string, status: Appointment['status'] = 'AGENDADA'): Appointment {
  return {
    appointmentId: 1,
    patientId: 1,
    patientName: null,
    patientPhone: null,
    doctorId: 1,
    doctorName: 'Dra. Laura Muñoz',
    serviceType: 'CONSULTA_GENERAL',
    date: fecha,
    startTime: '09:00:00',
    endTime: '09:30:00',
    reason: 'Control general',
    status,
  };
}

describe('cancelación de citas del paciente', () => {
  it('asks for a ten-character reason, like the backend', () => {
    expect(MIN_MOTIVO_CANCELACION).toBe(10);
    expect(AVISO_CANCELACION_TARDIA).toContain('La hora de esta cita ya pasó');
  });

  // Las citas de prueba empiezan a las 9:00.
  it.each([
    ['2026-03-09T07:00', true],
    ['2026-03-09T08:59', true],
    ['2026-03-09T09:00', false],
    ['2026-03-09T10:30', false],
    ['2026-03-10T07:00', false],
  ])('an appointment of 2026-03-09 at 9:00 can be cancelled at %s: %s', (ahora, esperado) => {
    expect(puedeCancelar(cita(HOY), ahora)).toBe(esperado);
  });

  it('an appointment of tomorrow can be cancelled late at night', () => {
    expect(puedeCancelar(cita('2026-03-10'), '2026-03-09T23:59')).toBe(true);
  });

  it('a rescheduled appointment can also be cancelled', () => {
    expect(puedeCancelar(cita('2026-03-20', 'REAGENDADA'), `${HOY}T07:00`)).toBe(true);
  });

  it.each(['CANCELADA', 'ATENDIDA'] as const)('a %s appointment cannot be cancelled', (status) => {
    expect(puedeCancelar(cita('2026-03-20', status), `${HOY}T07:00`)).toBe(false);
  });
});

describe('separarCitas', () => {
  const activa = { ...cita('2026-03-20'), appointmentId: 1 };
  const cancelada = { ...cita('2026-03-15', 'CANCELADA'), appointmentId: 2 };
  const pasada = { ...cita('2026-03-01', 'ATENDIDA'), appointmentId: 3 };
  const ids = (citas: Appointment[]) => citas.map((c) => c.appointmentId);

  it('puts the active upcoming appointments first and the rest in the history', () => {
    const { proximas, historial } = separarCitas([pasada, cancelada, activa], HOY);

    expect(ids(proximas)).toEqual([1]);
    expect(ids(historial)).toEqual([2, 3]);
  });

  it('keeps the appointment just cancelled among the upcoming ones, in date order', () => {
    const { proximas, historial } = separarCitas([pasada, cancelada, activa], HOY, 2);

    expect(ids(proximas)).toEqual([2, 1]);
    expect(ids(historial)).toEqual([3]);
  });
});

describe('conArticulo', () => {
  it.each([
    ['Dra. Laura Muñoz', 'la Dra. Laura Muñoz'],
    ['Dr. Juan Pérez', 'el Dr. Juan Pérez'],
    ['Laura Muñoz', 'Laura Muñoz'],
  ])('%s -> %s', (nombre, esperado) => {
    expect(conArticulo(nombre)).toBe(esperado);
  });
});
