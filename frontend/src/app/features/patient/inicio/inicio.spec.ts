import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { API_BASE_URL } from '../../../core/api-config';
import { AuthService } from '../../../core/auth/auth.service';
import { aIso } from '../../../shared/fechas';
import { Appointment } from '../../appointments/models/appointment.model';
import { InicioPaciente } from './inicio';

const MIS_CITAS = `${API_BASE_URL}/appointments/me`;
const dias = (n: number) => aIso(new Date(Date.now() + n * 24 * 60 * 60 * 1000));

function cita(id: number, fecha: string, status: Appointment['status'], doctor = 'Dra. Laura Muñoz'): Appointment {
  return {
    appointmentId: id,
    patientId: 1,
    patientName: null,
    patientPhone: null,
    doctorId: 1,
    doctorName: doctor,
    serviceType: 'CONSULTA_GENERAL',
    date: fecha,
    startTime: '09:00:00',
    endTime: '09:30:00',
    reason: 'Control general',
    status,
  };
}

describe('InicioPaciente', () => {
  let fixture: ComponentFixture<InicioPaciente>;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [InicioPaciente],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([]),
        {
          provide: AuthService,
          useValue: {
            user: signal({ id: 'u1', email: 'x', fullName: 'María García', roles: ['paciente'] }),
          },
        },
      ],
    });
    fixture = TestBed.createComponent(InicioPaciente);
    http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();
  });

  function pagina(): HTMLElement {
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  it('greets the patient and shows her next appointment and history', () => {
    http.expectOne(MIS_CITAS).flush([
      cita(1, dias(-10), 'ATENDIDA', 'Dr. Juan Pérez'),
      cita(2, dias(5), 'AGENDADA'),
      cita(3, dias(-20), 'CANCELADA'),
    ]);

    const texto = pagina().textContent!;
    expect(texto).toContain('Hola, María');
    expect(pagina().querySelector('.proxima')!.textContent).toContain('Dra. Laura Muñoz');
    const historial = [...pagina().querySelectorAll('app-cita-item')].map((item) => item.textContent);
    expect(historial.length).toBe(2);
    expect(historial[0]).toContain('Dr. Juan Pérez');
    expect(historial[1]).toContain('Cancelada');
  });

  it('invites to book when there is no upcoming appointment', () => {
    http.expectOne(MIS_CITAS).flush([]);

    expect(pagina().textContent).toContain('No tienes citas programadas');
  });

  function escribirMotivo(texto: string): void {
    const campo = pagina().querySelector<HTMLTextAreaElement>('[role="alertdialog"] textarea')!;
    campo.value = texto;
    campo.dispatchEvent(new Event('input'));
  }

  function confirmarCancelacion(): void {
    [...pagina().querySelectorAll('[role="alertdialog"] button')]
      .find((b) => b.textContent!.includes('Sí, cancelar cita'))!
      .dispatchEvent(new Event('click'));
  }

  it('cancels the next appointment after the patient writes the reason', () => {
    http.expectOne(MIS_CITAS).flush([cita(2, dias(5), 'AGENDADA')]);

    pagina().querySelector<HTMLButtonElement>('.proxima .cancelar')!.click();
    expect(pagina().querySelector('[role="alertdialog"]')!.textContent).toContain('quedará cancelada');

    escribirMotivo('  Tengo un viaje de trabajo  ');
    confirmarCancelacion();
    const peticion = http.expectOne(`${API_BASE_URL}/appointments/me/2/cancel`);
    expect(peticion.request.body).toEqual({ reason: 'Tengo un viaje de trabajo' });
    peticion.flush(cita(2, dias(5), 'CANCELADA'));
    http.expectOne(MIS_CITAS).flush([cita(2, dias(5), 'CANCELADA')]);

    expect(pagina().textContent).toContain('Tu cita fue cancelada.');
    expect(pagina().querySelector('[role="alertdialog"]')).toBeNull();
    expect(pagina().textContent).toContain('No tienes citas programadas');
  });

  it('does not cancel without a reason and asks for it', () => {
    http.expectOne(MIS_CITAS).flush([cita(2, dias(5), 'AGENDADA')]);
    pagina().querySelector<HTMLButtonElement>('.proxima .cancelar')!.click();

    escribirMotivo('    ');
    confirmarCancelacion();

    http.expectNone(`${API_BASE_URL}/appointments/me/2/cancel`);
    expect(pagina().querySelector('[role="alertdialog"]')!.textContent).toContain(
      'Escribe el motivo de la cancelación.',
    );
  });

  it('shows the backend message when the cancellation is refused', () => {
    http.expectOne(MIS_CITAS).flush([cita(2, dias(5), 'AGENDADA')]);
    pagina().querySelector<HTMLButtonElement>('.proxima .cancelar')!.click();
    escribirMotivo('Cambio de planes');
    confirmarCancelacion();

    http
      .expectOne(`${API_BASE_URL}/appointments/me/2/cancel`)
      .flush(
        { message: 'Solo puedes cancelar una cita con al menos 2 días de anticipación' },
        { status: 400, statusText: 'Bad Request' },
      );

    expect(pagina().querySelector('[role="alertdialog"]')).toBeNull();
    expect(pagina().textContent).toContain('al menos 2 días de anticipación');
  });

  it('disables the cancel button when the next appointment is less than two days away', () => {
    http.expectOne(MIS_CITAS).flush([cita(2, dias(1), 'AGENDADA')]);

    const boton = pagina().querySelector<HTMLButtonElement>('.proxima .cancelar')!;
    expect(boton.disabled).toBe(true);
    expect(pagina().querySelector('.proxima__nota')!.textContent).toContain(
      'al menos 2 días de anticipación',
    );
  });

  it('allows cancelling an appointment exactly two days away', () => {
    http.expectOne(MIS_CITAS).flush([cita(2, dias(2), 'AGENDADA')]);

    expect(pagina().querySelector<HTMLButtonElement>('.proxima .cancelar')!.disabled).toBe(false);
    expect(pagina().querySelector('.proxima__nota')).toBeNull();
  });
});
