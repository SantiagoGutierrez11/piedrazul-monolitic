import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { API_BASE_URL } from '../../../core/api-config';
import {
  Appointment,
  AppointmentStatus,
  AppointmentSummary,
  MonthlyReport,
  PatientBookingRequest,
  SchedulingOptions,
  ServiceType,
  UpcomingAppointments,
} from '../models/appointment.model';

// Compartido por el listado de citas, el agendamiento y las pantallas del paciente.
@Injectable({ providedIn: 'root' })
export class AppointmentService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${API_BASE_URL}/appointments`;

  listByDoctorAndDate(
    doctorId: number,
    date: string,
    filters: { serviceType?: ServiceType | null; status?: AppointmentStatus | null } = {},
  ) {
    let params = new HttpParams();
    if (filters.serviceType) {
      params = params.set('service_type', filters.serviceType);
    }
    if (filters.status) {
      params = params.set('status', filters.status);
    }

    return this.http.get<Appointment[]>(`${this.baseUrl}/doctor/${doctorId}/date/${date}`, {
      params,
    });
  }

  /** Agenda del profesional en CSV. Responde 204 (sin cuerpo) si no hay citas que exportar. */
  exportCsv(doctorId: number, date: string) {
    return this.http.get(`${this.baseUrl}/doctor/${doctorId}/date/${date}/export`, {
      observe: 'response',
      responseType: 'blob',
    });
  }

  // ---- Personal del centro (paneles)

  listByDate(date: string, doctorId: number | null = null) {
    const params = doctorId ? new HttpParams().set('doctor_id', doctorId) : new HttpParams();
    return this.http.get<Appointment[]>(`${this.baseUrl}/date/${date}`, { params });
  }

  summary() {
    return this.http.get<AppointmentSummary>(`${this.baseUrl}/summary`);
  }

  /** Próximas citas por semana. El médico recibe solo las suyas, sin importar `doctorId`. */
  upcoming(weeks: number, doctorId: number | null = null) {
    let params = new HttpParams().set('weeks', weeks);
    if (doctorId) {
      params = params.set('doctor_id', doctorId);
    }
    return this.http.get<UpcomingAppointments>(`${this.baseUrl}/upcoming`, { params });
  }

  /** Cantidad de citas por mes y profesional en un año (los tres roles del personal). */
  monthlyReport(year: number) {
    return this.http.get<MonthlyReport>(`${this.baseUrl}/report/monthly`, {
      params: new HttpParams().set('year', year),
    });
  }

  cancel(appointmentId: number) {
    return this.http.patch<Appointment>(`${this.baseUrl}/${appointmentId}/cancel`, {});
  }

  /** Marca la cita como atendida; si viene un servicio, el médico se lo autoriza al paciente. */
  attend(appointmentId: number, authorizedServiceType: ServiceType | null = null) {
    return this.http.patch<Appointment>(
      `${this.baseUrl}/${appointmentId}/attend`,
      authorizedServiceType ? { authorizedServiceType } : {},
    );
  }

  listByPatient(patientId: number) {
    return this.http.get<Appointment[]>(`${this.baseUrl}/patient/${patientId}`);
  }

  // ---- Paciente autenticado

  mine() {
    return this.http.get<Appointment[]>(`${this.baseUrl}/me`);
  }

  schedulingOptions() {
    return this.http.get<SchedulingOptions>(`${this.baseUrl}/me/options`);
  }

  scheduleAutonomous(request: PatientBookingRequest) {
    return this.http.post<Appointment>(`${this.baseUrl}/autonomous`, request);
  }

  /** El paciente cancela su cita dejando la justificación (el backend la acepta antes de la hora de la cita). */
  cancelMine(appointmentId: number, reason: string) {
    return this.http.patch<Appointment>(`${this.baseUrl}/me/${appointmentId}/cancel`, { reason });
  }
}
