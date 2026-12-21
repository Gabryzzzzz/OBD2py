import { Injectable } from '@angular/core';
import { Socket } from 'ngx-socket-io';
import { map } from 'rxjs/operators';

@Injectable()
export class ObdService {
  configuration_subj = this.socket.fromEvent<string, any>('config').pipe(map((data) => data));

  constructor(private socket: Socket) {}

  // get configuration
  getConfiguration() {
    this.socket.emit('get_config');
  }

  // set configuration
  setConfiguration(config: config_obd) {
    this.socket.emit('set_config', JSON.stringify(config));
  }

  // restart obd request
  restart_obd() {
    this.socket.emit('restart_obd');
  }

  // stop obd
  stop_obd() {
    this.socket.emit('stop_obd');
  }
}

export interface config_obd {
  OBD_PORT: string;
  UPDATE_INTERVAL: number;
  SHOW_PRINTS: boolean;
  LED_CONFIG: string;
  RETENTION_DAYS: number;
}
