export interface GlobalConfiguration {
  weeks: number;
}

export interface DoctorScheduleItem {
  dayOfWeek: number; // 1=Lunes ... 6=Sábado (los domingos no se atiende)
  startTime: string;
  endTime: string;
  intervalMinutes: number;
}
