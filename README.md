# OBD2py

Dashboard OBD-II con backend Python (Socket.IO + SQLite) e frontend Angular 19.

## Struttura

- `BE/` — server Socket.IO, lettura OBD, simulazione, persistenza SQLite, LED/giroscopio su Raspberry Pi.
- `FE/` — dashboard Angular (cruscotto, impostazioni, pagine diagnostica/media/profilo/statistica).
- `proto/obd.proto` — contratto protobuf per gli eventi binari `motore`, `altri_dati`, `posizione`, `data_range_result`.

## Backend

```bash
cd BE
python -m pip install -r requirements.txt
cp config.example.json config.json   # personalizzare OBD_PORT e RETENTION_DAYS
python main.py
```

Variabili d'ambiente:

- `OBD_HOST` (default `0.0.0.0`), `OBD_SERVER_PORT` (default `5000`).
- `OBD_AUTH_TOKEN`: se impostata, il client deve inviare `auth.token` (il frontend legge `obd_token` da localStorage).
- `OBD_CORS_ORIGINS`: lista separata da virgole; default `localhost:4200`, `127.0.0.1:4200` e IP LAN su porta 4200.

Su Raspberry Pi: `python -m pip install -r requirements-pi.txt` (LED TM1637, giroscopio MPU6050, controller PS3).
Il database è in `BE/obd2py.db` (WAL, indici su timestamp, retention configurabile). `config.json` e il database non sono versionati.

## Frontend

```bash
cd FE
npm ci
npm start                 # http://localhost:4200
npm run build -- --configuration production
npm test -- --watch=false --browsers=ChromeHeadless
```

L'URL Socket.IO usa `window.location.hostname` sulla porta 5000. Il token opzionale si imposta con `localStorage.setItem('obd_token', '<token>')`.

## Protobuf

Eventi binari (`motore`, `altri_dati`, `posizione`, `data_range_result`); `config` e `popup_channel` restano JSON.
Con `protoc` 29.3 e il plugin `protoc-gen-es`:

```bash
protoc --python_out=BE --proto_path=proto proto/obd.proto
cd FE
npm run gen:proto
```

I file generati (`BE/obd_pb2.py`, `FE/src/app/proto/obd_pb.ts`) sono versionati.

## CI

`.github/workflows/ci.yml` esegue compile + test backend e build produzione + test frontend.
