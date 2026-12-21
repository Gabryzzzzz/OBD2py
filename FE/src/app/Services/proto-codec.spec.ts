import { create, fromBinary, toBinary } from '@bufbuild/protobuf';
import { MotoreDataSchema, PosizioneSchema, RangeResultSchema } from '../proto/obd_pb';
import { toBytes } from './proto-codec';

describe('proto codec', () => {
  it('round-trips MotoreData through binary socket payload', () => {
    const msg = create(MotoreDataSchema, {
      rpm: 2500,
      velocita: 72.5,
      acceleratore: 33,
      pressioneMap: 101,
      flussoMaf: 12.5,
      simulated: false,
    });
    const bytes = toBinary(MotoreDataSchema, msg);
    const decoded = fromBinary(MotoreDataSchema, toBytes(bytes));
    expect(decoded.rpm).toBe(2500);
    expect(decoded.velocita).toBe(72.5);
    expect(decoded.pressioneMap).toBe(101);
    expect(decoded.simulated).toBeFalse();
  });

  it('accepts ArrayBuffer and number[] payloads', () => {
    const msg = create(PosizioneSchema, { pitch: 1.5, roll: -2.5, temperatura: 30 });
    const bytes = toBinary(PosizioneSchema, msg);
    expect(toBytes(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength))).toEqual(bytes);
    expect(toBytes(Array.from(bytes))).toEqual(bytes);
  });

  it('round-trips a RangeResult with mixed rows', () => {
    const msg = create(RangeResultSchema, {
      rows: [
        { timestamp: '2026-01-01 10:00:00', payload: { case: 'motore', value: create(MotoreDataSchema, { rpm: 900 }) } },
        { timestamp: '2026-01-01 10:00:10', payload: { case: 'altriDati', value: { kmPercorsi: 12.5 } } },
        { timestamp: '2026-01-01 10:00:20', payload: { case: 'valueJson', value: '{"a":1}' } },
      ],
    });
    const decoded = fromBinary(RangeResultSchema, toBytes(toBinary(RangeResultSchema, msg)));
    expect(decoded.rows.length).toBe(3);
    expect(decoded.rows[0].payload.case).toBe('motore');
    expect(decoded.rows[1].payload.case).toBe('altriDati');
  });
});
