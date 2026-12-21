import { ComponentFixture, TestBed } from '@angular/core/testing';
import { NO_ERRORS_SCHEMA } from '@angular/core';
import { StatisticaComponent } from './statistica.component';

describe('StatisticaComponent', () => {
  let component: StatisticaComponent;
  let fixture: ComponentFixture<StatisticaComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      declarations: [StatisticaComponent],
      schemas: [NO_ERRORS_SCHEMA],
    }).compileComponents();
  });

  beforeEach(() => {
    fixture = TestBed.createComponent(StatisticaComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
