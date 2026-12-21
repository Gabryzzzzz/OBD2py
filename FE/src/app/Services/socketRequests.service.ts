import { Injectable } from '@angular/core';
import { Socket } from 'ngx-socket-io';
import { fromBinary } from '@bufbuild/protobuf';
import { map } from 'rxjs/operators';
import { PosizioneSchema, RangeResultSchema } from '../proto/obd_pb';
import { toBytes } from './proto-codec';

@Injectable({ providedIn: 'root' })
export class SocketRequestsService {
  constructor(private socket: Socket) {}

  test_led(data: string) {
    return this.socket.emit('test_led', data);
  }

  get_position() {
    return this.socket.fromEvent<Uint8Array | ArrayBuffer, any>('posizione').pipe(
      map((raw) => {
        const msg = fromBinary(PosizioneSchema, toBytes(raw));
        return {
          pitch: msg.pitch,
          roll: msg.roll,
          temp: msg.temperatura,
        };
      })
    );
  }

  // send local ip request
  get_local_ip() {
    this.socket.emit('request_ip', 'request_ip');
  }

  // local ip receiver
  get_local_ip_receiver() {
    return this.socket.fromEvent<{ ip: string }, any>('local_ip');
  }

  /**
   * Requests historical data for a specific category within a date range.
   */
  requestDataByRange(category: string, startDate: string, endDate: string) {
    const payload = {
      category,
      startDate,
      endDate,
    };
    this.socket.emit('get_data_by_range', payload);
  }

  /**
   * Listens for the result of a data range request (protobuf RangeResult).
   */
  getDataRangeResult() {
    return this.socket.fromEvent<Uint8Array | ArrayBuffer, any>('data_range_result').pipe(
      map((raw) => {
        const result = fromBinary(RangeResultSchema, toBytes(raw));
        return result.rows.map((row) => {
          const out: Record<string, unknown> = { Timestamp: row.timestamp };
          if (row.payload.case === 'motore') {
            const m = row.payload.value;
            out['rpm'] = m.rpm;
            out['velocita'] = m.velocita;
            out['acceleratore'] = m.acceleratore;
            out['pressione_map'] = m.pressioneMap;
            out['flusso_maf'] = m.flussoMaf;
            out['simulated'] = m.simulated;
          } else if (row.payload.case === 'altriDati') {
            out['km_percorsi'] = row.payload.value.kmPercorsi;
          } else if (row.payload.case === 'valueJson') {
            out['Value'] = row.payload.value;
          }
          return out;
        });
      })
    );
  }
}
