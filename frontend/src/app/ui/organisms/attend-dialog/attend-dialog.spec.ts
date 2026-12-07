import { TestBed } from '@angular/core/testing';
import { ServiceType } from '../../../features/appointments/models/appointment.model';
import { AttendDialog } from './attend-dialog';

function crear() {
  const fixture = TestBed.createComponent(AttendDialog);
  fixture.componentRef.setInput('mensaje', 'María García, 9:00 a. m.');
  fixture.detectChanges();
  const emitidos: (ServiceType | null)[] = [];
  fixture.componentInstance.confirmar.subscribe((servicio) => emitidos.push(servicio));
  const elemento = fixture.nativeElement as HTMLElement;
  const boton = (texto: string) =>
    [...elemento.querySelectorAll('button')].find((b) => b.textContent?.trim() === texto)!;
  return { fixture, elemento, emitidos, boton };
}

describe('AttendDialog', () => {
  it('offers only the specialized services and starts with no authorization', () => {
    const { elemento, emitidos, boton } = crear();

    expect(elemento.textContent).toContain('Fisioterapia');
    expect(elemento.textContent).toContain('Quiropraxia');
    expect(elemento.textContent).toContain('Terapia Neural');
    expect(elemento.textContent).not.toContain('Consulta General');

    boton('Marcar atendida').click();
    expect(emitidos).toEqual([null]);
  });

  it('emits the service the doctor chose', () => {
    const { elemento, emitidos, boton } = crear();

    [...elemento.querySelectorAll<HTMLInputElement>('input')]
      .find((opcion) => opcion.value === 'TERAPIA_NEURAL')!
      .click();
    boton('Marcar atendida').click();

    expect(emitidos).toEqual(['TERAPIA_NEURAL']);
  });

  it('disables the actions while saving', () => {
    const { fixture, boton } = crear();
    fixture.componentRef.setInput('ocupado', true);
    fixture.detectChanges();

    expect(boton('Guardando...').disabled).toBe(true);
    expect(boton('Volver').disabled).toBe(true);
  });
});
