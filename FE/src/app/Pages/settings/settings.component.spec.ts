import { ComponentFixture, TestBed } from '@angular/core/testing';
import { NO_ERRORS_SCHEMA } from '@angular/core';
import { Subject } from 'rxjs';
import { SettingsComponent } from './settings.component';
import { ObdService } from 'src/app/Services/obd.service';

describe('SettingsComponent', () => {
  let component: SettingsComponent;
  let fixture: ComponentFixture<SettingsComponent>;
  let configEvents: Subject<string>;

  beforeEach(async () => {
    configEvents = new Subject();
    await TestBed.configureTestingModule({
      declarations: [SettingsComponent],
      providers: [
        {
          provide: ObdService,
          useValue: {
            configuration_subj: configEvents.asObservable(),
            getConfiguration: () => undefined,
            setConfiguration: () => undefined,
            restart_obd: () => undefined,
            stop_obd: () => undefined,
          },
        },
      ],
      schemas: [NO_ERRORS_SCHEMA],
    }).compileComponents();
  });

  beforeEach(() => {
    fixture = TestBed.createComponent(SettingsComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('parses the config sent by the backend', () => {
    configEvents.next(JSON.stringify({ OBD_PORT: '/dev/ttyUSB0', UPDATE_INTERVAL: 0.5, SHOW_PRINTS: false, LED_CONFIG: 'motore', RETENTION_DAYS: 30 }));
    expect(component.config?.OBD_PORT).toBe('/dev/ttyUSB0');
  });
});
