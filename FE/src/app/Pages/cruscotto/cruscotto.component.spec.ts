import { ComponentFixture, TestBed } from '@angular/core/testing';
import { NO_ERRORS_SCHEMA } from '@angular/core';
import { EMPTY, Subject } from 'rxjs';
import { CruscottoComponent } from './cruscotto.component';
import { MotorePrestazioniService } from 'src/app/Services/OBD_Handler/motore_prestazioni.service';
import { AltriDatiService } from 'src/app/Services/OBD_Handler/altri_dati.service';
import { SocketRequestsService } from 'src/app/Services/socketRequests.service';
import { RichiesteCanaliService } from 'src/app/Services/OBD_Handler/richieste_canali.service';

describe('CruscottoComponent', () => {
  let component: CruscottoComponent;
  let fixture: ComponentFixture<CruscottoComponent>;
  let motoreEvents: Subject<{ rpm: number; velocita: number; acceleratore: number; pressione_map: number; flusso_maf: number; simulated: boolean }>;
  let altriEvents: Subject<{ km_percorsi: number }>;

  beforeEach(async () => {
    motoreEvents = new Subject();
    altriEvents = new Subject();
    await TestBed.configureTestingModule({
      declarations: [CruscottoComponent],
      providers: [
        { provide: MotorePrestazioniService, useValue: { getMessage: () => motoreEvents.asObservable() } },
        { provide: AltriDatiService, useValue: { getMessage: () => altriEvents.asObservable() } },
        {
          provide: SocketRequestsService,
          useValue: {
            get_local_ip_receiver: () => EMPTY,
            getDataRangeResult: () => EMPTY,
            get_local_ip: () => undefined,
            test_led: () => undefined,
          },
        },
        { provide: RichiesteCanaliService, useValue: { abilita_canale: () => undefined } },
      ],
      schemas: [NO_ERRORS_SCHEMA],
    }).compileComponents();
  });

  beforeEach(() => {
    localStorage.removeItem('configuration');
    fixture = TestBed.createComponent(CruscottoComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('appends live chart points from motore events and caps to 60', () => {
    for (let i = 0; i < 70; i++) {
      motoreEvents.next({ rpm: 1000 + i, velocita: 50, acceleratore: 20, pressione_map: 0, flusso_maf: 0, simulated: true });
    }
    expect(component.speed).toBe(50);
    expect(component.rpmChartOptions.series[0].data.length).toBe(60);
    expect(component.speedThrottleChartOptions.series[0].data.length).toBe(60);
  });

  it('merges saved configuration with defaults', () => {
    localStorage.setItem('configuration', JSON.stringify({ throttle_data: { min: 10, max: 90 } }));
    component.setup_configuration();
    expect(component.configuration.throttle_data).toEqual({ min: 10, max: 90 });
    expect(component.configuration.unit_flag_benzina).toBe(true);
  });
});
