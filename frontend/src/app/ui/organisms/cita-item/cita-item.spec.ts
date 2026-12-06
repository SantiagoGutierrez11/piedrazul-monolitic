import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Appointment } from '../../../features/appointments/models/appointment.model';
import { CitaItem } from './cita-item';

const CITA: Appointment = {
  appointmentId: 7,
  patientId: 1,
  patientName: null,
  patientPhone: null,
  doctorId: 1,
  doctorName: 'Dra. Laura Muñoz',
  serviceType: 'FISIOTERAPIA',
  date: '2026-11-03',
  startTime: '09:00:00',
  endTime: '09:30:00',
  reason: 'Terapia de rodilla',
  status: 'AGENDADA',
};

@Component({
  imports: [CitaItem],
  template: `
    <app-cita-item [cita]="cita" />
    <app-cita-item
      [cita]="otra"
      [cancelable]="true"
      (cancelar)="pedidas.push($event.appointmentId)"
    />
    <app-cita-item
      [cita]="cita"
      [cancelable]="true"
      motivoNoCancelable="La hora de esta cita ya pasó, por eso no se puede cancelar en línea."
    />
    <app-cita-item [cita]="cancelada" [cancelable]="true" />
  `,
})
class Anfitrion {
  readonly cita = CITA;
  readonly otra: Appointment = { ...CITA, appointmentId: 8 };
  readonly cancelada: Appointment = { ...CITA, appointmentId: 9, status: 'CANCELADA' };
  readonly pedidas: number[] = [];
}

describe('CitaItem', () => {
  function render() {
    const fixture = TestBed.createComponent(Anfitrion);
    fixture.detectChanges();
    return {
      fixture,
      items: [
        ...(fixture.nativeElement as HTMLElement).querySelectorAll<HTMLElement>('app-cita-item'),
      ],
    };
  }

  it('shows the date, the time, the doctor, the service and the status', () => {
    const [item] = render().items;

    expect(item.textContent).toContain('Martes 3 de noviembre de 2026');
    expect(item.textContent).toContain('9:00 a. m.');
    expect(item.textContent).toContain('Dra. Laura Muñoz, Fisioterapia');
    expect(item.querySelector('.estado')!.classList).toContain('estado--agendada');
    expect(item.querySelector('.estado')!.textContent).toBe('Agendada');
  });

  it('only offers to cancel when the list allows it', () => {
    const [sinBoton, conBoton] = render().items;

    expect(sinBoton.querySelector('button.cancelar')).toBeNull();
    expect(conBoton.querySelector<HTMLButtonElement>('button.cancelar')!.textContent).toBe(
      'Cancelar cita',
    );
    expect(conBoton.querySelector<HTMLButtonElement>('button.cancelar')!.disabled).toBe(false);
  });

  it('shows "No disponible" and explains why when the appointment can no longer be cancelled', () => {
    const [, , bloqueada] = render().items;
    const boton = bloqueada.querySelector<HTMLButtonElement>('button.cancelar')!;

    expect(boton.disabled).toBe(true);
    expect(boton.textContent).toBe('No disponible');
    expect(bloqueada.querySelector('.cita__nota')!.textContent).toContain('La hora de esta cita ya pasó');
  });

  it('shows a cancelled appointment without the cancel button', () => {
    const [, , , cancelada] = render().items;

    expect(cancelada.querySelector('.estado')!.classList).toContain('estado--cancelada');
    expect(cancelada.querySelector('.estado')!.textContent).toBe('Cancelada');
    expect(cancelada.querySelector('button')).toBeNull();
  });

  it('asks to cancel the appointment it shows', () => {
    const { fixture, items } = render();

    items[1].querySelector<HTMLButtonElement>('button.cancelar')!.click();

    expect(fixture.componentInstance.pedidas).toEqual([8]);
  });
});
