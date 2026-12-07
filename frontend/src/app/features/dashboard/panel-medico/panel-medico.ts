import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { forkJoin, switchMap } from 'rxjs';
import { AuthService } from '../../../core/auth/auth.service';
import { mensajeDeError } from '../../../shared/error-messages';
import { fechaCompleta, horaAmPm, hoyIso } from '../../../shared/fechas';
import {
  Appointment,
  SERVICE_LABELS,
  ServiceType,
} from '../../appointments/models/appointment.model';
import { AppointmentService } from '../../appointments/services/appointment.service';
import { Doctor, Slot } from '../../medical-staff/models/doctor.model';
import { MedicalStaffService } from '../../medical-staff/services/medical-staff.service';
import { Alert } from '../../../ui/atoms/alert/alert';
import { StatusBadge } from '../../../ui/atoms/status-badge/status-badge';
import { EmptyState } from '../../../ui/molecules/empty-state/empty-state';
import { StatCard } from '../../../ui/molecules/stat-card/stat-card';
import { PageHeader } from '../../../ui/molecules/page-header/page-header';
import { AttendDialog } from '../../../ui/organisms/attend-dialog/attend-dialog';

interface Franja {
  hora: string; // HH:mm
  cita: Appointment | null;
}

const ACTIVAS = ['AGENDADA', 'REAGENDADA'];

// Panel del médico: resumen del día, próxima cita y agenda por franjas.
@Component({
  selector: 'app-panel-medico',
  imports: [RouterLink, Alert, StatusBadge, EmptyState, StatCard, PageHeader, AttendDialog],
  templateUrl: './panel-medico.html',
  styleUrl: './panel-medico.scss',
})
export class PanelMedico implements OnInit {
  private readonly auth = inject(AuthService);
  private readonly citasApi = inject(AppointmentService);
  private readonly medicosApi = inject(MedicalStaffService);

  readonly horaAmPm = horaAmPm;
  readonly servicios = SERVICE_LABELS;
  readonly hoy = fechaCompleta(hoyIso());

  readonly medico = signal<Doctor | null>(null);
  readonly citas = signal<Appointment[] | null>(null);
  private readonly franjasDelDia = signal<Slot[]>([]);
  readonly error = signal('');
  readonly aviso = signal('');
  readonly atendiendo = signal<number | null>(null);
  // Consulta General que se está cerrando en el diálogo (para autorizar un servicio especializado).
  readonly porAtender = signal<Appointment | null>(null);

  readonly saludo = computed(() => {
    const hora = new Date().getHours();
    return hora < 12 ? 'Buenos días' : hora < 19 ? 'Buenas tardes' : 'Buenas noches';
  });
  readonly nombre = computed(() => this.medico()?.fullName ?? this.auth.user()?.fullName ?? '');

  private readonly delDia = computed(() =>
    (this.citas() ?? []).filter((c) => c.status !== 'CANCELADA'),
  );
  readonly atendidas = computed(() => this.delDia().filter((c) => c.status === 'ATENDIDA').length);
  readonly pendientes = computed(() => this.delDia().filter((c) => ACTIVAS.includes(c.status)));
  readonly total = computed(() => this.delDia().length);
  readonly proxima = computed(() => this.pendientes()[0] ?? null);

  // Franjas del horario del médico hoy, cada una con la cita que la ocupa (si hay).
  readonly agenda = computed<Franja[]>(() => {
    const porHora = new Map(this.delDia().map((c) => [c.startTime.slice(0, 5), c]));
    const horas = new Set([...this.franjasDelDia().map((f) => f.time), ...porHora.keys()]);
    return [...horas].sort().map((hora) => ({ hora, cita: porHora.get(hora) ?? null }));
  });

  ngOnInit(): void {
    this.medicosApi
      .myProfile()
      .pipe(
        switchMap((medico) => {
          this.medico.set(medico);
          return forkJoin({
            citas: this.citasApi.listByDoctorAndDate(medico.doctorId, hoyIso()),
            dia: this.medicosApi.getAvailability(medico.doctorId, hoyIso()),
          });
        }),
      )
      .subscribe({
        next: ({ citas, dia }) => {
          this.citas.set(citas);
          this.franjasDelDia.set(dia.slots);
        },
        error: (err) => {
          this.citas.set([]);
          this.error.set(mensajeDeError(err, 'No se pudo cargar tu agenda de hoy.'));
        },
      });
  }

  etiqueta(cita: Appointment): string {
    if (cita.status === 'ATENDIDA') return 'Atendida';
    if (cita.status === 'NO_ASISTIO') return 'No asistió';
    return 'Pendiente';
  }

  /** En una Consulta General se pregunta si autoriza un servicio especializado; en lo demás, no. */
  marcarAtendida(cita: Appointment): void {
    if (cita.serviceType === 'CONSULTA_GENERAL') {
      this.porAtender.set(cita);
    } else {
      this.atender(cita, null);
    }
  }

  mensajeAtencion(cita: Appointment): string {
    const paciente = cita.patientName ?? 'Paciente #' + cita.patientId;
    return `${paciente} (${horaAmPm(cita.startTime)}). Si el paciente necesita un servicio especializado, autorízalo aquí para que pueda agendarlo.`;
  }

  atender(cita: Appointment, servicio: ServiceType | null): void {
    this.atendiendo.set(cita.appointmentId);
    this.error.set('');
    this.aviso.set('');
    this.citasApi.attend(cita.appointmentId, servicio).subscribe({
      next: (actualizada) => {
        this.citas.update((citas) =>
          // La respuesta no trae los datos del paciente: se conservan los que ya se mostraban.
          (citas ?? []).map((c) =>
            c.appointmentId === actualizada.appointmentId ? { ...c, status: actualizada.status } : c,
          ),
        );
        this.atendiendo.set(null);
        this.porAtender.set(null);
        if (servicio) {
          const paciente = cita.patientName ?? 'el paciente';
          this.aviso.set(`Cita atendida. ${paciente} quedó autorizado para ${SERVICE_LABELS[servicio]} durante un mes.`);
        }
      },
      error: (err) => {
        this.atendiendo.set(null);
        this.porAtender.set(null);
        this.error.set(mensajeDeError(err, 'No se pudo marcar la cita como atendida.'));
      },
    });
  }
}
