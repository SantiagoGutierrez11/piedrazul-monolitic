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

        <label for="motivo-cancelacion">{{ etiqueta() }}</label>
        <textarea
          #campo
          id="motivo-cancelacion"
          rows="4"
          [placeholder]="ejemplo()"
          [class.invalid]="error()"
          [attr.maxlength]="maximo()"
          [attr.aria-invalid]="error() ? 'true' : null"
          [attr.aria-describedby]="error() ? 'motivo-ayuda motivo-error' : 'motivo-ayuda'"
          [disabled]="ocupado()"
          [value]="motivo()"
          (input)="escribir($event)"
        ></textarea>
        <p id="motivo-ayuda" class="ayuda">
          Mínimo {{ minimo() }} caracteres. Llevas {{ motivoLimpio().length }}.
        </p>
        <p id="motivo-error" class="error" role="alert">{{ error() }}</p>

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

    #cancelar-mensaje {
      margin: 0 0 1.1rem;
      font-size: 0.9rem;
      line-height: 1.6;
    }

    label {
      display: block;
      margin-bottom: 0.45rem;
      font-size: 0.88rem;
      font-weight: 600;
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
        color: #9ca3af;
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
        border-color: var(--color-danger-dark);
      }
    }

    .ayuda {
      margin: 0.35rem 0 0;
      font-size: 0.8rem;
      color: var(--color-text-muted);
    }

    .error {
      margin: 0.5rem 0 0;
      font-size: 0.85rem;
      font-weight: 500;
      color: var(--color-danger-dark);

      &:empty {
        display: none;
      }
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

    .peligro {
      background: var(--color-danger-dark);

      &:hover:not(:disabled) {
        background: #991b1b;
      }
    }
  `,
})
export class CancelDialog {
  readonly titulo = input.required<string>();
  readonly mensaje = input.required<string>();
  readonly textoConfirmar = input('Confirmar');
  readonly textoCancelar = input('Volver');
  readonly etiqueta = input('¿Por qué cancelas la cita? (obligatorio)');
  readonly ejemplo = input('Ejemplo: tengo un viaje ese día');
  readonly minimo = input(1);
  readonly maximo = input(255);
  readonly ocupado = input(false);

  /** Emite la justificación, sin espacios sobrantes, cuando tiene el mínimo de caracteres. */
  readonly confirmar = output<string>();
  readonly cancelar = output<void>();

  protected readonly motivo = signal('');
  private readonly intentoConfirmar = signal(false);
  protected readonly motivoLimpio = computed(() => this.motivo().trim());
  private readonly motivoValido = computed(() => this.motivoLimpio().length >= this.minimo());

  protected readonly error = computed(() =>
    this.intentoConfirmar() && !this.motivoValido()
      ? `Escribe el motivo de la cancelación (mínimo ${this.minimo()} caracteres).`
      : '',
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
    if (this.motivoValido()) {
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
