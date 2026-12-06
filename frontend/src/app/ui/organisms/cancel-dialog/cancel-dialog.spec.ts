import { Component, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { CancelDialog } from './cancel-dialog';

@Component({
  imports: [CancelDialog],
  template: `
    <app-cancel-dialog
      titulo="¿Cancelar tu cita?"
      mensaje="Tu cita quedará cancelada."
      textoConfirmar="Sí, cancelar cita"
      textoCancelar="No, conservarla"
      [minimo]="10"
      [ocupado]="ocupado()"
      (confirmar)="motivos.push($event)"
      (cancelar)="descartadas = descartadas + 1"
    />
  `,
})
class Anfitrion {
  readonly ocupado = signal(false);
  descartadas = 0;
  readonly motivos: string[] = [];
}

describe('CancelDialog', () => {
  let fixture: ComponentFixture<Anfitrion>;

  beforeEach(() => {
    fixture = TestBed.createComponent(Anfitrion);
    fixture.detectChanges();
  });

  const raiz = () => fixture.nativeElement as HTMLElement;
  const campo = () => raiz().querySelector<HTMLTextAreaElement>('textarea')!;
  const boton = (texto: string) =>
    [...raiz().querySelectorAll<HTMLButtonElement>('button')].find((b) => b.textContent!.includes(texto))!;

  function escribir(texto: string): void {
    campo().value = texto;
    campo().dispatchEvent(new Event('input'));
    fixture.detectChanges();
  }

  it('shows the title, the message and an empty required field', () => {
    expect(raiz().querySelector('h2')!.textContent).toContain('¿Cancelar tu cita?');
    expect(raiz().textContent).toContain('Tu cita quedará cancelada.');
    expect(raiz().querySelector('label')!.textContent).toContain(
      '¿Por qué cancelas la cita? (obligatorio)',
    );
    expect(campo().placeholder).toBe('Ejemplo: tengo un viaje ese día');
    expect(campo().value).toBe('');
    expect(raiz().textContent).toContain('Mínimo 10 caracteres. Llevas 0.');
  });

  it('does not confirm without a reason and shows the error', () => {
    boton('Sí, cancelar cita').click();
    fixture.detectChanges();

    expect(fixture.componentInstance.motivos).toEqual([]);
    expect(raiz().querySelector('.error')!.textContent).toContain(
      'Escribe el motivo de la cancelación (mínimo 10 caracteres).',
    );
    expect(campo().getAttribute('aria-invalid')).toBe('true');
    expect(campo().classList).toContain('invalid');
  });

  it('does not accept a reason shorter than the minimum', () => {
    escribir('Viaje');

    boton('Sí, cancelar cita').click();
    fixture.detectChanges();

    expect(fixture.componentInstance.motivos).toEqual([]);
    expect(raiz().querySelector('.error')!.textContent).toContain('mínimo 10 caracteres');
  });

  it('does not accept a reason made only of spaces', () => {
    escribir('     ');

    boton('Sí, cancelar cita').click();

    expect(fixture.componentInstance.motivos).toEqual([]);
  });

  it('confirms with the reason written, without the surrounding spaces', () => {
    escribir('  Tengo un viaje de trabajo  ');

    boton('Sí, cancelar cita').click();

    expect(fixture.componentInstance.motivos).toEqual(['Tengo un viaje de trabajo']);
  });

  it('counts the characters that will be saved and limits the reason to 255', () => {
    escribir('  Viaje  ');
    expect(raiz().textContent).toContain('Llevas 5.');
    expect(campo().getAttribute('maxlength')).toBe('255');
  });

  it('closes when the patient decides to keep the appointment', () => {
    boton('No, conservarla').click();

    expect(fixture.componentInstance.descartadas).toBe(1);
  });

  it('closes with the Escape key', () => {
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));

    expect(fixture.componentInstance.descartadas).toBe(1);
  });

  it('blocks everything while the cancellation is being sent', () => {
    fixture.componentInstance.ocupado.set(true);
    fixture.detectChanges();

    expect(campo().disabled).toBe(true);
    expect(boton('Un momento').disabled).toBe(true);
    expect(boton('No, conservarla').disabled).toBe(true);
  });
});
