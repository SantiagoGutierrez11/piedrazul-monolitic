import { Appointment } from '../appointments/models/appointment.model';
import { DIAS_MINIMOS_CANCELACION, diasHasta, puedeCancelar } from './citas';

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
  it('requires two days of notice, like the backend', () => {
    expect(DIAS_MINIMOS_CANCELACION).toBe(2);
  });

  it('counts the whole days until the appointment', () => {
    expect(diasHasta('2026-03-09', HOY)).toBe(0);
    expect(diasHasta('2026-03-11', HOY)).toBe(2);
    expect(diasHasta('2026-03-08', HOY)).toBe(-1);
    // Cruza el cambio de mes sin desfases.
    expect(diasHasta('2026-04-01', HOY)).toBe(23);
  });

  it.each([
    ['2026-03-11', true],
    ['2026-03-12', true],
    ['2026-03-10', false],
    ['2026-03-09', false],
    ['2026-03-08', false],
  ])('an active appointment on %s can be cancelled: %s', (fecha, esperado) => {
    expect(puedeCancelar(cita(fecha), HOY)).toBe(esperado);
  });

  it('a rescheduled appointment can also be cancelled', () => {
    expect(puedeCancelar(cita('2026-03-20', 'REAGENDADA'), HOY)).toBe(true);
  });

  it.each(['CANCELADA', 'ATENDIDA'] as const)('a %s appointment cannot be cancelled', (status) => {
    expect(puedeCancelar(cita('2026-03-20', status), HOY)).toBe(false);
  });
});
