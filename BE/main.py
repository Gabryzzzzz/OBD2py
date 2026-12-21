import json
import os
import socket
import subprocess
import time
import unicodedata
from pathlib import Path

import eventlet

# Abilita WebSocket asincroni (prima di importare obd/socketio).
eventlet.monkey_patch()

import obd
import socketio

from config import CONFIG_PATH, config as cfg, validate_config
from Database.database_handler import DatabaseHandler
from OBD_Handler import altri_dati, motore_prestazioni
import obd_pb2

# Conditional imports for Raspberry Pi specific modules
led = None
gyroscope = None
if cfg.IS_RASPBERRY_PI:
    from gyroscope import gyroscope
    from led import led

BASE_DIR = Path(__file__).resolve().parent
CONTROLLER_LOG_PATH = BASE_DIR / "ps3_controller" / "controller_log.txt"


def get_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(0)
    try:
        # doesn't even have to be reachable
        s.connect(("10.254.254.254", 1))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


def _allowed_origins():
    raw = os.environ.get("OBD_CORS_ORIGINS", "").strip()
    if raw:
        return [origin.strip() for origin in raw.split(",") if origin.strip()]
    ip = get_ip()
    origins = {"http://localhost:4200", "http://127.0.0.1:4200"}
    if ip:
        origins.add(f"http://{ip}:4200")
    return sorted(origins)


# Crea il server Socket.IO
sio = socketio.Server(cors_allowed_origins=_allowed_origins())
app = socketio.WSGIApp(sio)

AUTH_TOKEN = os.environ.get("OBD_AUTH_TOKEN", "").strip()

# variabili per tenere traccia degli eventlet generati per configure obd e send data
eventlet_obd = None
eventlet_data = None
connection = None

informazioni_richieste = {
    "motore": True,
    "altri_dati": True,
}

db_handler = DatabaseHandler(retention_days=cfg.RETENTION_DAYS)


@sio.event
def connect(sid, environ, auth):
    if AUTH_TOKEN:
        token = auth.get("token") if isinstance(auth, dict) else None
        if token != AUTH_TOKEN:
            raise ConnectionRefusedError("unauthorized")
    print(f"🔌 Client connesso: {sid}")


@sio.event
def disconnect(sid):
    print(f"🔌 Client disconnesso: {sid}")


def send_gyroscope_data():
    while True:
        eventlet.sleep(0.01)
        if gyroscope is None:
            continue
        pitch, roll, temp = gyroscope.get_info()
        proto = obd_pb2.Posizione(pitch=float(pitch), roll=float(roll), temperatura=float(temp))
        sio.emit("posizione", proto.SerializeToString())


# Funzione per inviare dati periodicamente
def send_data():
    if cfg.IS_RASPBERRY_PI:
        eventlet.spawn(send_gyroscope_data)
    while True:
        try:
            if informazioni_richieste["motore"]:
                if cfg.IS_RASPBERRY_PI:
                    motore_prestazioni.leggi_dati(connection, sio, cfg, led, db_handler)
                else:
                    motore_prestazioni.leggi_dati(connection, sio, cfg, None, db_handler)
            if informazioni_richieste["altri_dati"]:
                altri_dati.leggi_dati(connection, sio, db_handler)
        except Exception as e:
            print(f"⚠️ Errore nel loop dati: {e}")
        eventlet.sleep(max(0.05, float(cfg.UPDATE_INTERVAL)))


# Funzione per configurare la connessione OBD
def configure_obd():
    global connection, eventlet_data, eventlet_obd
    print("🔧 Configurazione OBD:")

    # Determine possible ports based on the operating system
    possible_ports = []
    connection = None
    configured_port = getattr(cfg, "OBD_PORT", None)
    if configured_port:
        possible_ports.append(configured_port)
    if os.name == "posix":  # For Linux, macOS, etc.
        print("🐧 Rilevato sistema operativo POSIX (Linux/macOS). Scansione porte /dev/tty...")
        possible_ports.extend([f"/dev/ttyUSB{i}" for i in range(4)])
        possible_ports.extend([f"/dev/ttyACM{i}" for i in range(4)])
    elif os.name == "nt":  # For Windows
        eventlet_data = eventlet.spawn(send_data)
        eventlet_obd = None  # Clear the spawner task as it has completed
        return

    for port in dict.fromkeys(possible_ports):
        print(f"🔄 Tentativo di connessione sulla porta: {port}")
        try:
            connection = obd.OBD(port, fast=True, timeout=10)
            if connection.is_connected():
                print(f"✅ Connessione OBD riuscita sulla porta {port}!")
                break
            print(f"❌ Connessione fallita sulla porta {port}")
            connection.close()
            connection = None
        except Exception as e:
            print(f"⚠️  Errore durante l'inizializzazione di python-obd su {port}: {e}")
            connection = None
            continue

    if connection:
        print("✅ Connessione OBD riuscita!")
        send_success("OBD Success", "Connessione obd riuscita!")
    else:
        print("❌ Errore di connessione all'OBD")
        send_error("OBD Error", "Connessione obd non riuscita, attivo la modalita' di simulazione")

    eventlet_data = eventlet.spawn(send_data)
    eventlet_obd = None  # Clear the spawner task as it has completed


def sanitize_for_display(text):
    """Removes characters not suitable for the 7-segment display."""
    nfkd_form = unicodedata.normalize("NFKD", text)
    text_without_accents = "".join([c for c in nfkd_form if not unicodedata.combining(c)])
    return "".join(c for c in text_without_accents.upper() if c.isalnum() or c in " -")


# Funzione per popup di errore per non ripeterla nel codice
def send_error(title, message):
    sanitized_message = sanitize_for_display("ERROR " + message)

    # Adjust scroll speed based on message length: a lower delay means faster scrolling.
    delay = max(100, 250 - len(sanitized_message) * 5)
    if led is not None:
        led.clear_blank(led.TMs[1])
        led.clear_blank(led.TMs[2])
        led.show_text(led.TMs[0], sanitized_message, delay=delay)

    sio.emit("popup_channel", {
        "type": "error",
        "title": title,
        "message": message,
        "timestamp": int(time.time() * 1000),
    })


# anche per i popup success
def send_success(title, message):
    sio.emit("popup_channel", {
        "type": "success",
        "title": title,
        "message": message,
        "timestamp": int(time.time() * 1000),
    })


# Funzione per popup di info per non ripeterla nel codice
def send_info(title, message):
    sio.emit("popup_channel", {
        "type": "info",
        "title": title,
        "message": message,
        "timestamp": int(time.time() * 1000),
    })


def update_config_file(config_data):
    """Validates, writes the given data object to config.json and reloads the config."""
    try:
        clean = validate_config(config_data)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(clean, f, indent=4)
        cfg.reload()
        db_handler.prune_old_data(cfg.RETENTION_DAYS)
        send_success("Configurazione", "Configurazione salvata con successo!")
        print("💾 Configurazione salvata.")
    except Exception as e:
        print(f"❌ Errore durante il salvataggio della configurazione: {e}")
        send_error("Config Error", "Impossibile salvare la configurazione.")


data_requested_led = "acc"
display_started = False


def setup_display():
    global display_started
    print("🚀 Avvio setup LED Display...")
    if display_started:
        return
    display_started = True
    if led is not None:
        led.setup_led_display()
    while True:
        try:
            if gyroscope is not None and led is not None:
                if data_requested_led in ("acc", "gyr"):
                    values = getattr(gyroscope, "accelerazione" if data_requested_led == "acc" else "giroscopio", (0, 0, 0))
                    for tm, value in zip(led.TMs, values[:3]):
                        a, b = dividi_numero(value)
                        led.show_digits(tm, int(a), int(b))
                elif data_requested_led == "temp":
                    led.show_number(led.TMs[0], getattr(gyroscope, "temperatura", 0))
        except Exception as e:
            print(f"⚠️ Errore display LED: {e}")
        eventlet.sleep(0.1)


def dividi_numero(valore_float):
    """Splits a float into two 2-digit strings (integer and decimal part)."""
    sign = "-" if valore_float < 0 else ""
    whole, _, frac = f"{abs(valore_float):.2f}".partition(".")
    parte_intera = f"{sign}{whole.zfill(2)}"
    parte_decimale = frac[:2].ljust(2, "0")
    return parte_intera, parte_decimale


# Quando ricevi richiesta da FE manda una stringa di test in un canale di test
@sio.on("test_led")
def test_led(sid, data):
    global data_requested_led
    send_success("TEST LED", "Inizio test")
    if cfg.IS_RASPBERRY_PI:
        if isinstance(data, str) and data:
            data_requested_led = data
        eventlet.spawn(setup_display)
    send_success("TEST LED", "Fine test")


# get the local ip
@sio.on("request_ip")
def request_ip(sid, data):
    ip = get_ip()
    print("📤 IP locale:", ip)
    sio.emit("local_ip", {"ip": ip})


@sio.on("set_config")
def request_set_config(sid, data):
    print("📤 Configurazione ricevuta dal client...")
    try:
        config_object = json.loads(data) if isinstance(data, str) else data
        update_config_file(config_object)
    except (json.JSONDecodeError, TypeError, ValueError) as e:
        print(f"❌ Configurazione non valida: {e}")
        send_error("Config Error", "Configurazione non valida.")


@sio.on("enable_channel")
def request_enable_channel(sid, data):
    if isinstance(data, dict) and data.get("canale") in informazioni_richieste:
        informazioni_richieste[data["canale"]] = bool(data.get("abilita"))


@sio.on("get_config")
def request_get_config(sid):
    sio.emit("config", json.dumps(cfg.data))


# Restart obd configuration
@sio.on("restart_obd")
def restart_obd(sid=None):
    global eventlet_obd, eventlet_data
    print("🔄 Ricevuto segnale di riavvio OBD...")

    if eventlet_obd and not eventlet_obd.dead:
        eventlet_obd.kill()
        print("❌ Thread OBD terminato.")

    if eventlet_data and not eventlet_data.dead:
        eventlet_data.kill()
        print("❌ Thread invio dati terminato.")

    eventlet_obd = eventlet.spawn(configure_obd)
    send_success("OBD Restart", "OBD riavviato con successo!")


# stop obd configuration
@sio.on("stop_obd")
def stop_obd(sid=None):
    global eventlet_obd, eventlet_data
    print("🛑 Ricevuto segnale di stop OBD...")

    if eventlet_obd and not eventlet_obd.dead:
        eventlet_obd.kill()
        print("❌ Thread OBD terminato.")

    if eventlet_data and not eventlet_data.dead:
        eventlet_data.kill()
        print("❌ Thread invio dati terminato.")

    send_success("OBD Stop", "OBD fermato con successo!")


def _row_to_proto(category, row):
    """Converts a database row dict into a protobuf RangeRow."""
    timestamp = str(row.get("Timestamp", ""))
    if category == "motore_prestazioni":
        return obd_pb2.RangeRow(
            timestamp=timestamp,
            motore=obd_pb2.MotoreData(
                rpm=float(row.get("rpm") or 0),
                velocita=float(row.get("velocita") or 0),
                acceleratore=float(row.get("acceleratore") or 0),
                pressione_map=float(row.get("pressione_map") or 0),
                flusso_maf=float(row.get("flusso_maf") or 0),
                simulated=bool(row.get("simulated", False)),
            ),
        )
    if category == "altri_dati":
        return obd_pb2.RangeRow(
            timestamp=timestamp,
            altri_dati=obd_pb2.AltriDati(km_percorsi=float(row.get("km_percorsi") or 0)),
        )
    return obd_pb2.RangeRow(timestamp=timestamp, value_json=str(row.get("Value", "")))


@sio.on("get_data_by_range")
def get_data_by_range(sid, data):
    """
    Handles a request for historical data for a category within a date range.
    Expected data: {'category': 'motore_prestazioni', 'startDate': 'YYYY-MM-DD HH:MM:SS', 'endDate': '...'}
    """
    try:
        category = data["category"]
        start_date = data["startDate"]
        end_date = data["endDate"]

        results = db_handler.get_data_by_category_and_range(category, start_date, end_date)
        result_proto = obd_pb2.RangeResult(rows=[_row_to_proto(category, row) for row in results])
        sio.emit("data_range_result", result_proto.SerializeToString(), to=sid)
        print(f"📤 Invio di {len(results)} record per la categoria '{category}' al client {sid}.")
    except (KeyError, TypeError, ValueError) as e:
        print(f"❌ Errore nella richiesta dati storici: {e}")
        sio.emit(
            "popup_channel",
            {"type": "error", "title": "Errore Richiesta", "message": "Formato dati non valido."},
            to=sid,
        )


def _handle_controller_command(command):
    global data_requested_led
    if command == "CYCLE_LED_MODE":
        if data_requested_led == "acc":
            data_requested_led = "gyr"
        elif data_requested_led == "gyr":
            data_requested_led = "motore"
        else:
            data_requested_led = "acc"
        message = f"Modalità display LED cambiata in: {data_requested_led.upper()}"
        print(f"🎮 {message}")
        send_success("Controller", message)
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f_config:
                current_config = json.load(f_config)
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            current_config = validate_config({})
        current_config["LED_CONFIG"] = data_requested_led
        update_config_file(current_config)
    elif command == "RETRY_OBD_CONNECTION":
        print("🎮 Comando ricevuto: Riprova connessione OBD.")
        send_info("Controller", "Riprova connessione OBD...")
        if led is not None:
            led.show_text(led.TMs[0], "OBD-RETRY")
        restart_obd(None)
    elif command in ("INTERVAL_UP", "INTERVAL_DOWN"):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f_config:
                current_config = json.load(f_config)
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            current_config = validate_config({})
        current_interval = float(current_config.get("UPDATE_INTERVAL", 0.5))
        if command == "INTERVAL_UP":
            new_interval = max(0.1, current_interval - 0.1)
            action_text = "aumentata"
        else:
            new_interval = current_interval + 0.1
            action_text = "diminuita"
        current_config["UPDATE_INTERVAL"] = round(new_interval, 2)
        update_config_file(current_config)
        message = f"Frequenza di aggiornamento {action_text} a {current_config['UPDATE_INTERVAL']}s"
        print(f"🎮 {message}")
        send_success("Controller", message)
    elif command:
        print(f"🎮 Comando ricevuto dal controller: {command}")
        send_info("🎮 Comando ricevuto dal controller", f"{command}")


def monitor_controller_log():
    """Reads new commands appended to the controller log without rewriting the file."""
    print("🎮 Avvio monitoraggio log controller...")
    offset = 0
    while True:
        try:
            if CONTROLLER_LOG_PATH.exists():
                size = CONTROLLER_LOG_PATH.stat().st_size
                if size < offset:
                    offset = 0  # file troncato/ricreato
                if size > offset:
                    with open(CONTROLLER_LOG_PATH, "r", encoding="utf-8", errors="replace") as f:
                        f.seek(offset)
                        new_content = f.read()
                        offset = f.tell()
                    for line in new_content.splitlines():
                        command = line.strip()
                        if command and not command.startswith("---"):
                            _handle_controller_command(command)
        except OSError:
            pass
        eventlet.sleep(0.1)


def setup_controller():
    print("🎮 Checking for sixad driver...")
    check_sixad = subprocess.run(["pgrep", "sixad"], capture_output=True, text=True)
    if check_sixad.returncode != 0:
        print("⚠️ sixad driver not running. Attempting to start it...")
        send_info("Avvio Servizi", "🎮 Avvio sixad driver...")
        try:
            subprocess.Popen(["sudo", "sixad", "--start"])
            print("✅ sixad driver started. Please connect your controller by pressing the PS button.")
            send_success("Avvio Servizi", "Driver sixad avviato. Connetti il controller.")
            time.sleep(2)
        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            print(f"❌ Failed to start sixad driver: {e}")
            send_error("Driver Error", "Impossibile avviare sixad.")
    else:
        pid = check_sixad.stdout.strip()
        print(f"✅ sixad driver is already running (PID: {pid}).")

    check_process = subprocess.run(["pgrep", "-f", "controller_evdev.py"], capture_output=True, text=True)
    if check_process.returncode == 0:
        pid = check_process.stdout.strip()
        send_info("Avvio Servizi", f"🎮 Trovato controller PS3 in esecuzione (PID: {pid}). Lo chiudo.")
        print(f"🎮 Trovato controller PS3 in esecuzione (PID: {pid}). Lo chiudo.")
        subprocess.run(["kill", pid])
        time.sleep(0.5)

    send_info("Avvio Servizi", "🎮 Avvio nuovo controller PS3 (EVDEV)...")
    subprocess.Popen(["python3", "controller_evdev.py"], cwd=str(BASE_DIR / "ps3_controller"))
    eventlet.spawn(monitor_controller_log)


# Avvia il server
if __name__ == "__main__":
    data_requested_led = cfg.LED_CONFIG

    if cfg.IS_RASPBERRY_PI:
        eventlet.spawn(setup_controller)
        eventlet.spawn(gyroscope.start_gyro)
        time.sleep(2)
        eventlet.spawn(setup_display)

    server_host = os.environ.get("OBD_HOST", "0.0.0.0")
    server_port = int(os.environ.get("OBD_SERVER_PORT", "5000"))
    print(f"🚀 Server WebSocket in esecuzione su {server_host}:{server_port}")
    print("Inizio configurazione OBD...")
    eventlet_obd = eventlet.spawn(configure_obd)

    try:
        eventlet.wsgi.server(eventlet.listen((server_host, server_port)), app)
    finally:
        db_handler.close()
