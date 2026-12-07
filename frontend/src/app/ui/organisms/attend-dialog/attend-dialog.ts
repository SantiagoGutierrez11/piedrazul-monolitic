import { Component, HostListener, input, output, signal } from '@angular/core';
import {
  SERVICE_LABELS,
  ServiceType,
} from '../../../features/appointments/models/appointment.model';

// Servicios que el médico puede autorizar al terminar una Consulta General.
const ESPECIALIZADOS: ServiceType[] = ['FISIOTERAPIA', 'QUIROPRAXIA', 'TERAPIA_NEURAL'];

// Diálogo para marcar una consulta como atendida y, si hace falta, autorizar un servicio especializado.
@Component({
  selector: 'app-attend-dialog',
  template: `
    <div class="fondo" (click)="cancelar.emit()">
      <div
        class="dialogo"
        role="dialog"
        aria-modal="true"
        aria-labelledby="atender-titulo"
        (click)="$event.stopPropagation()"
      >
        <h2 id="atender-titulo">Marcar como atendida</h2>
        <p class="mensaje">{{ mensaje() }}</p>

        <fieldset [disabled]="ocupado()">
          <legend>¿Autorizas un servicio especializado?</legend>
          <label class="opcion">
            <input
              type="radio"
              name="autorizacion"
              [checked]="elegido() === null"
              (change)="elegido.set(null)"
            />
            No, solo marcar como atendida
          </label>
          @for (servicio of especializados; track servicio) {
            <label class="opcion">
              <input
                type="radio"
                name="autorizacion"
                [value]="servicio"
                [checked]="elegido() === servicio"
                (change)="elegido.set(servicio)"
              />
              {{ etiquetas[servicio] }}
            </label>
          }
        </fieldset>
        <p class="ayuda">La autorización vale por un mes y se usa en una sola cita.</p>

        <div class="acciones">
          <button type="button" class="secondary" (click)="cancelar.emit()" [disabled]="ocupado()">
            Volver
          </button>
          <button type="button" (click)="confirmar.emit(elegido())" [disabled]="ocupado()">
            {{ ocupado() ? 'Guardando...' : 'Marcar atendida' }}
          </button>
        </div>
      </div>
    </div>
  `,
  styles: `
    .fondo {
      position: fixed;
      inset: 0;
      z-index: 100;
      display: grid;
      place-items: center;
      padding: 1rem;
      background: rgba(15, 23, 42, 0.35);
    }

    .dialogo {
      width: 100%;
      max-width: 28rem;
      padding: 1.5rem;
      background: var(--color-surface);
      border-radius: var(--radius-lg);
      box-shadow: 0 12px 32px rgba(15, 23, 42, 0.18);
    }

    h2 {
      margin: 0 0 0.6rem;
      font-size: 1.2rem;
      font-weight: 600;
    }

    .mensaje {
      margin: 0 0 1.1rem;
      font-size: 0.9rem;
      line-height: 1.6;
    }

    fieldset {
      margin: 0;
      padding: 0;
      border: none;
    }

    legend {
      margin-bottom: 0.5rem;
      font-size: 0.88rem;
      font-weight: 600;
    }

    .opcion {
      display: flex;
      align-items: center;
      gap: 0.55rem;
      padding: 0.45rem 0.6rem;
      border-radius: var(--radius-sm);
      font-size: 0.92rem;
      cursor: pointer;

      &:hover {
        background: var(--color-bg);
      }
    }

    .ayuda {
      margin: 0.6rem 0 0;
      font-size: 0.8rem;
      color: var(--color-text-muted);
    }

    .acciones {
      display: flex;
      justify-content: flex-end;
      gap: 0.6rem;
      margin-top: 1.25rem;

      button {
        padding: 0.55rem 1rem;
        font-size: 0.88rem;
      }

      .secondary {
        border-color: var(--color-border);
      }
    }
  `,
})
export class AttendDialog {
  readonly mensaje = input.required<string>();
  readonly ocupado = input(false);

  /** Emite el servicio autorizado, o null si solo se marca como atendida. */
  readonly confirmar = output<ServiceType | null>();
  readonly cancelar = output<void>();

  protected readonly especializados = ESPECIALIZADOS;
  protected readonly etiquetas = SERVICE_LABELS;
  protected readonly elegido = signal<ServiceType | null>(null);

  @HostListener('document:keydown.escape')
  alPresionarEscape(): void {
    if (!this.ocupado()) {
      this.cancelar.emit();
    }
  }
}
