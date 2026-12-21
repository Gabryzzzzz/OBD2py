import { ComponentFixture, TestBed } from '@angular/core/testing';
import { NO_ERRORS_SCHEMA } from '@angular/core';
import { Subject } from 'rxjs';
import { HomeComponent } from './home.component';
import { MotorePrestazioniService } from 'src/app/Services/OBD_Handler/motore_prestazioni.service';

describe('HomeComponent', () => {
  let component: HomeComponent;
  let fixture: ComponentFixture<HomeComponent>;
  let motoreEvents: Subject<{ rpm: number; velocita: number; acceleratore: number; pressione_map: number; flusso_maf: number; simulated: boolean }>;

  beforeEach(async () => {
    motoreEvents = new Subject();
    await TestBed.configureTestingModule({
      declarations: [HomeComponent],
      providers: [
        { provide: MotorePrestazioniService, useValue: { getMessage: () => motoreEvents.asObservable() } },
      ],
      schemas: [NO_ERRORS_SCHEMA],
    }).compileComponents();
  });

  beforeEach(() => {
    fixture = TestBed.createComponent(HomeComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('updates rpm and throttle percentages on motore event', () => {
    motoreEvents.next({ rpm: 3600, velocita: 80, acceleratore: 50, pressione_map: 0, flusso_maf: 0, simulated: true });
    expect(component.rpmPercentage).toBe(50);
    expect(component.throttlePercentage).toBe(50);
  });
});
