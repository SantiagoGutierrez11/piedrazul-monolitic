import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { API_BASE_URL } from '../../../core/api-config';
import { Role } from '../../../core/auth/auth.models';
import { AuthService } from '../../../core/auth/auth.service';
import { ListarCitas } from './listar-citas';

const LAURA = { doctorId: 1, fullName: 'Dra. Laura Muñoz', specialty: 'Medicina General' };
const JUAN = { doctorId: 2, fullName: 'Dr. Juan Pérez', specialty: 'Fisioterapia' };

function abrirComo(roles: Role[]) {
  TestBed.configureTestingModule({
    imports: [ListarCitas],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: AuthService, useValue: { hasRole: (...r: Role[]) => r.some((x) => roles.includes(x)) } },
    ],
  });
  const fixture = TestBed.createComponent(ListarCitas);
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();
  return { fixture, http };
}

describe('ListarCitas', () => {
  it('shows a doctor only their own agenda', async () => {
    const { fixture, http } = abrirComo(['medico']);

    http.expectOne(`${API_BASE_URL}/medical/doctors/me`).flush(LAURA);
    http.expectNone(`${API_BASE_URL}/medical/doctors`);
    fixture.detectChanges();
    await fixture.whenStable();

    const select = (fixture.nativeElement as HTMLElement).querySelector('select#doctorId') as HTMLSelectElement;
    expect(fixture.componentInstance.selectedDoctorId()).toBe(1);
    expect(select.disabled).toBe(true);
    expect(select.options.length).toBe(1);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Mi agenda');
  });

  it.each([['agendador'], ['administrador']] as Role[][])('lets the %s filter any professional', (rol) => {
    const { fixture, http } = abrirComo([rol]);

    http.expectOne(`${API_BASE_URL}/medical/doctors`).flush([LAURA, JUAN]);
    fixture.detectChanges();

    const select = (fixture.nativeElement as HTMLElement).querySelector('select#doctorId') as HTMLSelectElement;
    expect(fixture.componentInstance.selectedDoctorId()).toBeNull();
    expect(select.disabled).toBe(false);
    expect(select.options.length).toBe(3);
  });
});
