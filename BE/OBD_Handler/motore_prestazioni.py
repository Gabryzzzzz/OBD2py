import random

import obd
import obd_pb2


def _read_value(connection, command):
    """Reads a numeric value from the ECU, returning 0.0 on errors or empty values."""
    try:
        response = connection.query(command)
        if response is None or response.value is None:
            return 0.0
        magnitude = getattr(response.value, "magnitude", response.value)
        return float(magnitude)
    except Exception:
        return 0.0


def _emit_and_save(dati, sio, db_handler):
    proto = obd_pb2.MotoreData(
        rpm=dati["rpm"],
        velocita=dati["velocita"],
        acceleratore=dati["acceleratore"],
        pressione_map=dati["pressione_map"],
        flusso_maf=dati["flusso_maf"],
        simulated=dati["simulated"],
    )
    sio.emit("motore", proto.SerializeToString())
    db_handler.insert_motore_prestazioni_data(dati)


def leggi_dati(connection, sio, cfg, led, db_handler):
    comandi = {
        "rpm": obd.commands.RPM,
        "velocita": obd.commands.SPEED,
        "acceleratore": obd.commands.THROTTLE_POS,
        "pressione_map": obd.commands.MAP,
        "flusso_maf": obd.commands.MAF,
    }

    # se non è connesso simulare i dati
    if not connection or not connection.is_connected():
        simula_dati(sio, cfg, led, db_handler)
        return

    dati = {nome: _read_value(connection, comando) for nome, comando in comandi.items()}
    dati["simulated"] = False

    if cfg.IS_RASPBERRY_PI and cfg.LED_CONFIG == "motore" and led is not None:
        led.show_temperature(led.TMs[0], _read_value(connection, obd.commands.COOLANT_TEMP))
        led.show_number(led.TMs[1], dati["velocita"])
        led.show_number(led.TMs[2], dati["acceleratore"])

    _emit_and_save(dati, sio, db_handler)

    if cfg.SHOW_PRINTS:
        print(f"🚗 Motore: {dati}")


def simula_dati(sio, cfg, led, db_handler):
    dati = {
        "rpm": random.randint(800, 7200),
        "velocita": random.randint(0, 180),
        "acceleratore": random.randint(14, 75),
        "pressione_map": random.randint(0, 100),
        "flusso_maf": random.randint(0, 100),
        "simulated": True,
    }

    if cfg.IS_RASPBERRY_PI and cfg.LED_CONFIG == "motore" and led is not None:
        led.show_temperature(led.TMs[0], random.randint(0, 99))
        led.show_number(led.TMs[1], dati["velocita"])
        led.show_number(led.TMs[2], dati["rpm"])

    _emit_and_save(dati, sio, db_handler)

    if cfg.SHOW_PRINTS:
        print(f"🚗 Motore: {dati}")
