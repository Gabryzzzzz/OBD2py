import random
import time

import obd
import obd_pb2
from config import config as cfg

# --- Global state ---
km_percorsi = 0.0  # real cumulative km, persisted on DB every DB_LOG_INTERVAL
km_simulati = 0.0  # simulated km when adapter is disconnected, never persisted
last_time = time.time()
last_db_log_time = 0.0
_initialized = False

DB_LOG_INTERVAL = 10  # Log to database every 10 seconds


def _ensure_state(db_handler):
    """Loads the persisted cumulative km once."""
    global _initialized, km_percorsi, last_time
    if not _initialized:
        persisted = db_handler.get_last_km()
        km_percorsi = persisted if persisted is not None else 0.0
        last_time = time.time()
        _initialized = True


def aggiorna_distanza(connection):
    global km_percorsi, km_simulati, last_time

    current_time = time.time()
    delta_t = max(0.0, current_time - last_time)
    last_time = current_time

    if not connection or not connection.is_connected():
        speed = random.randint(0, 180)
        km_simulati += speed * (delta_t / 3600.0)
        if cfg.SHOW_PRINTS:
            print(f"🚗 Totale simulato: {km_percorsi + km_simulati:.2f} km")
        return km_percorsi + km_simulati

    try:
        response = connection.query(obd.commands.SPEED)
    except Exception as e:
        response = None
        if cfg.SHOW_PRINTS:
            print(f"⚠️ Nessun dato sulla velocità: {e}")

    if response is not None and not response.is_null() and response.value is not None:
        try:
            speed = float(response.value.to("km/h").magnitude)
            km_percorsi += speed * (delta_t / 3600.0)
        except Exception as e:
            if cfg.SHOW_PRINTS:
                print(f"⚠️ Velocità non valida: {e}")
    elif cfg.SHOW_PRINTS:
        print("⚠️ Nessun dato sulla velocità")

    return km_percorsi


def leggi_dati(connection, sio, db_handler):
    global last_db_log_time

    _ensure_state(db_handler)
    km_display = aggiorna_distanza(connection)

    proto = obd_pb2.AltriDati(km_percorsi=float(km_display))
    sio.emit("altri_dati", proto.SerializeToString())

    connected = bool(connection and connection.is_connected())
    current_time = time.time()
    if connected and current_time - last_db_log_time > DB_LOG_INTERVAL:
        db_handler.insert_altri_dati_data({
            "km_percorsi": round(km_percorsi, 4),
            "simulated": False,
        })
        last_db_log_time = current_time

    if cfg.SHOW_PRINTS:
        print(f"🚗 Consumi: {km_display:.2f} km")
