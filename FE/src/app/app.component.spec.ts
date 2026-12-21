import { ComponentFixture, TestBed } from '@angular/core/testing';
import { NO_ERRORS_SCHEMA } from '@angular/core';
import { ChildrenOutletContexts } from '@angular/router';
import { EMPTY, Subject } from 'rxjs';
import { AppComponent } from './app.component';
import { AlertService, alert_interface } from './Services/alert.service';
import { ResponsiveService } from './Services/responsive.service';
import { MessageService } from 'primeng/api';

describe('AppComponent', () => {
  let component: AppComponent;
  let fixture: ComponentFixture<AppComponent>;
  let errorsSubject: Subject<alert_interface>;

  beforeEach(async () => {
    errorsSubject = new Subject();
    await TestBed.configureTestingModule({
      declarations: [AppComponent],
      providers: [
        { provide: ChildrenOutletContexts, useValue: {} },
        { provide: MessageService, useValue: { add: () => undefined } },
        {
          provide: AlertService,
          useValue: { getMessage: () => EMPTY, errors_subject: errorsSubject },
        },
        { provide: ResponsiveService, useValue: { setup_platform: () => undefined } },
      ],
      schemas: [NO_ERRORS_SCHEMA],
    }).compileComponents();
  });

  beforeEach(() => {
    fixture = TestBed.createComponent(AppComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('forwards popup errors to PrimeNG messages', () => {
    const messageService = TestBed.inject(MessageService);
    const spy = spyOn(messageService, 'add');
    errorsSubject.next({ type: 'error', title: 'Errore', message: 'Test', timestamp: new Date() });
    expect(spy).toHaveBeenCalled();
  });
});
