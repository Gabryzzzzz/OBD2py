import { Injectable } from '@angular/core';
import { Socket } from 'ngx-socket-io';
import { fromBinary } from '@bufbuild/protobuf';
import { map } from 'rxjs/operators';
import { MotoreDataSchema } from '../../proto/obd_pb';
import { toBytes } from '../proto-codec';

@Injectable({ providedIn: 'root' })
export class MotorePrestazioniService {
  constructor(private socket: Socket) {}

  getMessage() {
    return this.socket.fromEvent<Uint8Array | ArrayBuffer, any>('motore').pipe(
      map((raw) => {
        const msg = fromBinary(MotoreDataSchema, toBytes(raw));
        return {
          rpm: msg.rpm,
          velocita: msg.velocita,
          acceleratore: msg.acceleratore,
          pressione_map: msg.pressioneMap,
          flusso_maf: msg.flussoMaf,
          simulated: msg.simulated,
        } as motore_prestazioni;
      })
    );
  }
}

// interface
export interface motore_prestazioni {
  rpm: number;
  velocita: number;
  acceleratore: number;
  pressione_map: number;
  flusso_maf: number;
  simulated: boolean;
}
