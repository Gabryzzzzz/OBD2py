import { Injectable } from '@angular/core';
import { Socket } from 'ngx-socket-io';
import { fromBinary } from '@bufbuild/protobuf';
import { map } from 'rxjs/operators';
import { AltriDatiSchema } from '../../proto/obd_pb';
import { toBytes } from '../proto-codec';

@Injectable({ providedIn: 'root' })
export class AltriDatiService {
  constructor(private socket: Socket) {}

  getMessage() {
    return this.socket.fromEvent<Uint8Array | ArrayBuffer, any>('altri_dati').pipe(
      map((raw) => {
        const msg = fromBinary(AltriDatiSchema, toBytes(raw));
        return { km_percorsi: msg.kmPercorsi };
      })
    );
  }
}
