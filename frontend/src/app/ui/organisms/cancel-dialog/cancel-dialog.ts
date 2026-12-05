import {
  Component,
  ElementRef,
  HostListener,
  afterNextRender,
  computed,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';

// Diálogo para cancelar algo dejando la justificación por escrito (p. ej. el paciente cancela su cita).
@Component({
  selector: 'app-cancel-dialog',
  template: `
    <div class="fondo" (click)="cancelar.emit()">
      <div
        class="dialogo"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="cancelar-titulo"
        aria-describedby="cancelar-mensaje"
        (click)="$event.stopPropagation()"
      >
        <h2 id="cancelar-titulo">{{ titulo() }}</h2>
        <p id="cancelar-mensaje">{{ mensaje() }}</p>

        <label for="motivo-cancelacion">
          Motivo de la cancelación<span class="required">*</span>
        </label>
        <textarea
          #campo
          id="motivo-cancelacion"
          rows="3"
          placeholder="Cuéntanos por qué cancelas tu cita"
          [class.invalid]="error()"
          [attr.maxlength]="maximo()"
          [attr.aria-invalid]="error() ? 'true' : null"
          [attr.aria-describedby]="error() ? 'motivo-error' : null"
          [disabled]="ocupado()"
          [value]="motivo()"
          (input)="escribir($event)"
        ></textarea>
        <div class="pie">
          <span id="motivo-error" class="error" role="alert">{{ error() }}</span>
          <span class="contador">{{ motivo().length }}/{{ maximo() }}</span>
        </div>

        <div class="acciones">
          <button type="button" class="secondary" (click)="cancelar.emit()" [disabled]="ocupado()">
            {{ textoCancelar() }}
          </button>
          <button type="button" class="peligro" (click)="enviar()" [disabled]="ocupado()">
            {{ ocupado() ? 'Un momento...' : textoConfirmar() }}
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
      max-width: 29rem;
      padding: 1.75rem;
      background: var(--color-surface);
      border-radius: var(--radius-lg);
      box-shadow: 0 20px 45px rgba(15, 23, 42, 0.18);
    }

    h2 {
      margin: 0 0 0.6rem;
      font-size: 1.2rem;
    }

    p {
      margin: 0 0 1.25rem;
      color: var(--color-text-muted);
    }

    textarea {
      width: 100%;
      resize: vertical;
      min-height: 5.5rem;
      font: inherit;
      font-size: 0.95rem;
      color: var(--color-text);
      background: var(--color-surface);
      border: 1px solid var(--color-border-strong);
      border-radius: var(--radius-sm);
      padding: 0.6rem 0.8rem;

      &::placeholder {
        color: #9aa4b2;
      }

      &:focus {
        outline: none;
        border-color: var(--color-primary);
        box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.12);
      }

      &:disabled {
        background: #f8fafc;
        cursor: not-allowed;
      }

      &.invalid {
        border-color: var(--color-danger);
      }
    }

    .pie {
      display: flex;
      justify-content: space-between;
      gap: 1rem;
      min-height: 1.4rem;
      margin: 0.3rem 0 1.25rem;
      font-size: 0.85rem;
    }

    .error {
      color: var(--color-danger);
    }

    .contador {
      margin-left: auto;
      color: var(--color-text-muted);
    }

    .acciones {
      display: flex;
      justify-content: flex-end;
      gap: 0.75rem;
    }

    .peligro {
      background: var(--color-danger);

      &:hover:not(:disabled) {
        background: #b91c1c;
      }
    }
  `,
})
export class CancelDialog {
  readonly titulo = input.required<string>();
  readonly mensaje = input.required<string>();
  readonly textoConfirmar = input('Confirmar');
  readonly textoCancelar = input('Volver');
  readonly maximo = input(255);
  readonly ocupado = input(false);

  /** Emite la justificación, sin espacios sobrantes, cuando ya hay una escrita. */
  readonly confirmar = output<string>();
  readonly cancelar = output<void>();

  protected readonly motivo = signal('');
  private readonly intentoConfirmar = signal(false);
  private readonly motivoLimpio = computed(() => this.motivo().trim());

  protected readonly error = computed(() =>
    this.intentoConfirmar() && !this.motivoLimpio() ? 'Escribe el motivo de la cancelación.' : '',
  );

  private readonly campo = viewChild<ElementRef<HTMLTextAreaElement>>('campo');

  constructor() {
    afterNextRender(() => this.campo()?.nativeElement.focus());
  }

  protected escribir(evento: Event): void {
    this.motivo.set((evento.target as HTMLTextAreaElement).value);
  }

  protected enviar(): void {
    this.intentoConfirmar.set(true);
    if (this.motivoLimpio()) {
      this.confirmar.emit(this.motivoLimpio());
    } else {
      this.campo()?.nativeElement.focus();
    }
  }

  @HostListener('document:keydown.escape')
  alPresionarEscape(): void {
    if (!this.ocupado()) {
      this.cancelar.emit();
    }
  }
}
