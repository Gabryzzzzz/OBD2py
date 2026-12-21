import { Component, OnDestroy, OnInit } from '@angular/core';
import { Subscription } from 'rxjs';
import { AltriDatiService } from 'src/app/Services/OBD_Handler/altri_dati.service';
import {
  ApexAxisChartSeries,
  ApexChart,
  ApexDataLabels,
  ApexFill,
  ApexGrid,
  ApexLegend,
  ApexStroke,
  ApexTooltip,
  ApexXAxis,
} from 'ng-apexcharts';
import {
  motore_prestazioni,
  MotorePrestazioniService,
} from 'src/app/Services/OBD_Handler/motore_prestazioni.service';
import { RichiesteCanaliService } from 'src/app/Services/OBD_Handler/richieste_canali.service';
import { SocketRequestsService } from 'src/app/Services/socketRequests.service';

export type ChartOptions = {
  series: ApexAxisChartSeries;
  chart: ApexChart;
  xaxis: ApexXAxis;
  dataLabels: ApexDataLabels;
  stroke: ApexStroke;
  fill: ApexFill;
  grid: ApexGrid;
  legend: ApexLegend;
  tooltip: ApexTooltip;
  colors: string[];
};

type ChartSample = Partial<motore_prestazioni> & { Timestamp?: string };

export interface cruscotto_configuration {
  throttle_data: {
    min: number;
    max: number;
  };
  unit_flag_benzina: boolean;
}

const CONFIG_STORAGE_KEY = 'configuration';
const CONFIG_STORAGE_VERSION = 1;
const MAX_CHART_POINTS = 60;

@Component({
  selector: 'app-cruscotto',
  templateUrl: './cruscotto.component.html',
  styleUrls: ['./cruscotto.component.css'],
  standalone: false,
})
export class CruscottoComponent implements OnInit, OnDestroy {
  public speedThrottleChartOptions: ChartOptions;
  public rpmChartOptions: ChartOptions;

  maxRpm = 7200; // RPM massimo
  rpmPercentage = 0; // Altezza della barra
  rpmColor = 'green'; // Colore iniziale

  throttlePercentage = 0; // Altezza della barra
  throttleColor = 'green'; // Colore iniziale

  speed = 0; // Velocità
  rpm = 0; // RPM
  throttle = 0; // Acceleratore
  setup_throttle_visible = false;

  // test
  test_mode = false;
  test_fixed_throttle = 0;
  test_fixed_rpm = 0;
  test_fixed_speed = 0;
  visible_test_page = false;

  km_A = 0;

  parse_int = parseInt;

  obd_data: motore_prestazioni | undefined;

  configuration: cruscotto_configuration = {
    throttle_data: {
      min: 0,
      max: 100,
    },
    unit_flag_benzina: true,
  };

  local_ip = '';

  private subscriptions = new Subscription();

  constructor(
    private motore: MotorePrestazioniService,
    private altri_dati_service: AltriDatiService,
    private socket_requests: SocketRequestsService,
    private abilita_canali_service: RichiesteCanaliService
  ) {
    this.speedThrottleChartOptions = {
      fill: {
        type: 'gradient',
        gradient: { shadeIntensity: 1, opacityFrom: 0.7, opacityTo: 0.9, stops: [0, 90, 100] },
      },
      series: [
        { name: 'Velocità (km/h)', data: [] },
        { name: 'Acceleratore (%)', data: [] },
      ],
      chart: {
        type: 'line',
        height: 180,
        animations: { enabled: true, easing: 'linear', dynamicAnimation: { speed: 0 } },
        toolbar: { show: false },
      },
      xaxis: { type: 'datetime' },
      dataLabels: { enabled: false },
      stroke: { curve: 'smooth', width: 2 },
      grid: {
        borderColor: '#e7e7e7',
      },
      legend: { show: false },
      tooltip: { enabled: true },
      colors: ['#f44336', '#ff9800', '#4caf50'],
    };
    this.rpmChartOptions = {
      series: [{ name: 'RPM', data: [] }],
      chart: {
        type: 'area',
        height: 180,
        animations: { enabled: true, easing: 'linear', dynamicAnimation: { speed: 0 } },
        toolbar: { show: false },
      },
      xaxis: { type: 'datetime' },
      dataLabels: { enabled: false },
      stroke: { curve: 'smooth', width: 2 },
      fill: {
        type: 'gradient',
        gradient: { shadeIntensity: 1, opacityFrom: 0.7, opacityTo: 0.9, stops: [0, 90, 100] },
      },
      legend: { show: false },
      grid: {
        borderColor: '#e7e7e7',
      },
      tooltip: { enabled: true },
      colors: ['#f44336', '#ff9800', '#4caf50'],
    };
    this.setup_configuration();
  }

  ngOnDestroy(): void {
    this.abilita_canali_service.abilita_canale('motore', false);
    this.abilita_canali_service.abilita_canale('altri_dati', false);
    this.subscriptions.unsubscribe();
  }

  test_led(data: string) {
    this.socket_requests.test_led(data);
  }

  private defaultConfiguration(): cruscotto_configuration {
    return {
      throttle_data: { min: 0, max: 100 },
      unit_flag_benzina: true,
    };
  }

  setup_configuration() {
    const defaults = this.defaultConfiguration();
    const raw = localStorage.getItem(CONFIG_STORAGE_KEY);
    if (!raw) {
      this.configuration = defaults;
      this.update_configuration();
      return;
    }
    try {
      const saved = JSON.parse(raw) as Partial<cruscotto_configuration> & { version?: number };
      const min = Number(saved?.throttle_data?.min);
      const max = Number(saved?.throttle_data?.max);
      const hasValidThrottle = Number.isFinite(min) && Number.isFinite(max) && max > min;
      this.configuration = {
        throttle_data: hasValidThrottle ? { min, max } : defaults.throttle_data,
        unit_flag_benzina:
          typeof saved?.unit_flag_benzina === 'boolean' ? saved.unit_flag_benzina : defaults.unit_flag_benzina,
      };
      if (saved?.version !== CONFIG_STORAGE_VERSION) {
        this.update_configuration();
      }
    } catch {
      this.configuration = defaults;
      this.update_configuration();
    }
  }

  update_configuration() {
    const payload = { ...this.configuration, version: CONFIG_STORAGE_VERSION };
    localStorage.setItem(CONFIG_STORAGE_KEY, JSON.stringify(payload));
  }

  get_local_ip() {
    this.socket_requests.get_local_ip();
  }

  handle_unit_benzina() {
    this.configuration.unit_flag_benzina = !this.configuration.unit_flag_benzina;
    this.update_configuration();
  }

  handle_rpm() {
    if (!this.obd_data) {
      return;
    }
    const ratio = Math.max(0, this.obd_data.rpm / this.maxRpm);
    this.rpmPercentage = Math.min(100, ratio * 100);
    this.rpm = Math.round(this.obd_data.rpm);

    const red = Math.min(255, Math.floor(ratio * 255));
    const green = Math.max(0, 255 - red);
    this.rpmColor = `rgb(${red}, ${green}, 0)`;
  }

  setup_throttle(fase: number, setup_html: number) {
    if (!this.obd_data) {
      return;
    }
    if (fase === 1) {
      this.configuration.throttle_data.min = setup_html !== 0 ? setup_html : this.obd_data.acceleratore;
    }
    if (fase === 2) {
      this.configuration.throttle_data.max = setup_html !== 0 ? setup_html : this.obd_data.acceleratore;
      this.setup_throttle_visible = false;
    }
    if (this.configuration.throttle_data.max <= this.configuration.throttle_data.min) {
      this.configuration.throttle_data.max = this.configuration.throttle_data.min + 1;
    }
    this.update_configuration();
    this.handle_throttle();
  }

  handle_throttle() {
    if (!this.obd_data) {
      return;
    }
    const { min, max } = this.configuration.throttle_data;
    const span = Math.max(1, max - min);
    const ratio = Math.max(0, Math.min(1, (this.obd_data.acceleratore - min) / span));
    this.throttlePercentage = ratio * 100;
    this.throttle = Math.round(this.obd_data.acceleratore);

    const red = Math.min(255, Math.floor(ratio * 255));
    const green = Math.max(0, 255 - red);
    this.throttleColor = `rgb(${red}, ${green}, 0)`;
  }

  ngOnInit(): void {
    this.abilita_canali_service.abilita_canale('motore', true);
    this.abilita_canali_service.abilita_canale('altri_dati', true);

    this.subscriptions.add(
      this.socket_requests.get_local_ip_receiver().subscribe((data) => {
        this.local_ip = data.ip;
      })
    );
    this.get_local_ip();

    this.subscriptions.add(
      this.altri_dati_service.getMessage().subscribe((res) => {
        this.km_A = res.km_percorsi;
      })
    );

    this.subscriptions.add(
      this.socket_requests.getDataRangeResult().subscribe((rows) => {
        rows.forEach((row) => this.appendChartPoint(row as ChartSample));
      })
    );

    this.subscriptions.add(
      this.motore.getMessage().subscribe((data) => {
        if (this.test_mode) {
          return;
        }
        this.apply_data(data);
        this.appendChartPoint(data);
      })
    );
  }

  private apply_data(data: motore_prestazioni) {
    this.obd_data = data;
    this.speed = Math.round(data.velocita);
    this.handle_rpm();
    this.handle_throttle();
  }

  handle_test_mode() {
    if (!this.test_mode || !this.obd_data) {
      return;
    }
    this.apply_data({
      ...this.obd_data,
      acceleratore: this.test_fixed_throttle,
      rpm: this.test_fixed_rpm,
      velocita: this.test_fixed_speed,
    });
  }

  /**
   * Accoda un campione ai grafici live; nessun polling del DB.
   */
  private appendChartPoint(item: ChartSample) {
    if (item.velocita === undefined || item.acceleratore === undefined || item.rpm === undefined) {
      return;
    }
    const ts = item.Timestamp ? new Date(item.Timestamp).getTime() : Date.now();
    const speedSeries = this.speedThrottleChartOptions.series[0].data as [number, number][];
    const throttleSeries = this.speedThrottleChartOptions.series[1].data as [number, number][];
    const rpmSeries = this.rpmChartOptions.series[0].data as [number, number][];

    speedSeries.push([ts, item.velocita]);
    throttleSeries.push([ts, item.acceleratore]);
    rpmSeries.push([ts, item.rpm]);

    if (rpmSeries.length > MAX_CHART_POINTS) {
      const toRemove = rpmSeries.length - MAX_CHART_POINTS;
      speedSeries.splice(0, toRemove);
      throttleSeries.splice(0, toRemove);
      rpmSeries.splice(0, toRemove);
    }

    this.speedThrottleChartOptions = {
      ...this.speedThrottleChartOptions,
      series: [
        { name: 'Velocità (km/h)', data: [...speedSeries] },
        { name: 'Acceleratore (%)', data: [...throttleSeries] },
      ],
    };
    this.rpmChartOptions = {
      ...this.rpmChartOptions,
      series: [{ name: 'RPM', data: [...rpmSeries] }],
    };
  }
}
