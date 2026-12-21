import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

BE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BE_DIR))
sys.path.insert(0, str(BE_DIR / "Database"))

from config import validate_config, DEFAULTS
from database_handler import DatabaseHandler
import obd_pb2


class ConfigTest(unittest.TestCase):
    def test_defaults_and_clamping(self):
        clean = validate_config({
            "UPDATE_INTERVAL": 99,
            "RETENTION_DAYS": 0,
            "LED_CONFIG": "bad",
            "EVIL": 1,
            "SHOW_PRINTS": True,
        })
        self.assertEqual(clean["UPDATE_INTERVAL"], 10.0)
        self.assertEqual(clean["RETENTION_DAYS"], 1)
        self.assertEqual(clean["LED_CONFIG"], "motore")
        self.assertTrue(clean["SHOW_PRINTS"])
        self.assertNotIn("EVIL", clean)

    def test_non_dict_returns_defaults(self):
        self.assertEqual(validate_config(None), DEFAULTS)

    def test_valid_values_are_preserved(self):
        clean = validate_config({
            "OBD_PORT": " /dev/ttyUSB1 ",
            "UPDATE_INTERVAL": 0.2,
            "RETENTION_DAYS": 7,
            "LED_CONFIG": "gyr",
            "SHOW_PRINTS": False,
        })
        self.assertEqual(clean["OBD_PORT"], "/dev/ttyUSB1")
        self.assertEqual(clean["UPDATE_INTERVAL"], 0.2)
        self.assertEqual(clean["RETENTION_DAYS"], 7)
        self.assertEqual(clean["LED_CONFIG"], "gyr")


class DatabaseTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "obd2py_test.db")
        self.db = DatabaseHandler(db_path=self.db_path, retention_days=30)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_wal_sync_and_indexes(self):
        mode = self.db.conn.execute("PRAGMA journal_mode").fetchone()[0]
        sync = self.db.conn.execute("PRAGMA synchronous").fetchone()[0]
        indexes = [
            r[0]
            for r in self.db.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'idx_%'"
            ).fetchall()
        ]
        self.assertEqual(mode.lower(), "wal")
        self.assertEqual(sync, 1)
        self.assertEqual(len(indexes), 4)

    def test_range_query_uses_index(self):
        plan = self.db.conn.execute(
            "EXPLAIN QUERY PLAN SELECT Timestamp, rpm FROM MotorePrestazioniData "
            "WHERE Timestamp BETWEEN 'a' AND 'b' ORDER BY Timestamp ASC"
        ).fetchall()
        plan_txt = " ".join(str(tuple(r)) for r in plan)
        self.assertIn("USING INDEX idx_motore_timestamp", plan_txt)

    def test_insert_and_range(self):
        self.db.insert_motore_prestazioni_data({
            "rpm": 3000,
            "velocita": 50,
            "acceleratore": 20,
            "pressione_map": 100,
            "flusso_maf": 10,
            "simulated": False,
        })
        rows = self.db.get_data_by_category_and_range(
            "motore_prestazioni", "2000-01-01 00:00:00", "2100-01-01 00:00:00"
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["pressione_map"], 100)
        self.assertEqual(rows[0]["flusso_maf"], 10)

    def test_last_km_ignores_simulated_rows(self):
        self.db.insert_altri_dati_data({"km_percorsi": 12.5, "simulated": False})
        self.db.insert_altri_dati_data({"km_percorsi": 999.0, "simulated": True})
        self.assertEqual(self.db.get_last_km(), 12.5)

    def test_prune_old_data(self):
        self.db.insert_motore_prestazioni_data({
            "rpm": 1000,
            "velocita": 10,
            "acceleratore": 5,
            "pressione_map": 50,
            "flusso_maf": 5,
            "simulated": False,
        })
        self.db.conn.execute(
            "INSERT INTO MotorePrestazioniData "
            "(rpm, velocita, acceleratore, pressione_map, flusso_maf, simulated, Timestamp) "
            "VALUES (1, 1, 1, 1, 1, 0, datetime('now', 'localtime', '-90 days'))"
        )
        self.db.conn.commit()
        self.db.prune_old_data(30)
        count = self.db.conn.execute("SELECT COUNT(*) FROM MotorePrestazioniData").fetchone()[0]
        self.assertEqual(count, 1)


class _FakeCommand:
    def __init__(self, name):
        self.name = name


fake_obd = types.ModuleType("obd")
fake_obd.commands = types.SimpleNamespace(
    RPM=_FakeCommand("RPM"),
    SPEED=_FakeCommand("SPEED"),
    THROTTLE_POS=_FakeCommand("THROTTLE_POS"),
    MAP=_FakeCommand("MAP"),
    MAF=_FakeCommand("MAF"),
    COOLANT_TEMP=_FakeCommand("COOLANT_TEMP"),
)
sys.modules.setdefault("obd", fake_obd)

from OBD_Handler import altri_dati, motore_prestazioni


class _FakeSocket:
    def __init__(self):
        self.events = []

    def emit(self, event, payload, **kwargs):
        self.events.append((event, payload, kwargs))


class _FakeDB:
    def __init__(self, last_km=None):
        self.last_km = last_km
        self.motore_inserts = []
        self.altri_inserts = []

    def get_last_km(self):
        return self.last_km

    def insert_motore_prestazioni_data(self, data):
        self.motore_inserts.append(data)

    def insert_altri_dati_data(self, data):
        self.altri_inserts.append(data)


class _FakeValue:
    def __init__(self, magnitude):
        self.magnitude = magnitude

    def to(self, unit):
        return self


class _FakeResponse:
    def __init__(self, magnitude):
        self.value = _FakeValue(magnitude)

    def is_null(self):
        return False


class _FakeConnection:
    def __init__(self, values):
        self.values = values

    def is_connected(self):
        return True

    def query(self, command):
        return _FakeResponse(self.values.get(command.name, 0))


class _FakeCfg:
    IS_RASPBERRY_PI = False
    LED_CONFIG = "motore"
    SHOW_PRINTS = False


class HandlerTest(unittest.TestCase):
    def setUp(self):
        altri_dati._initialized = False
        altri_dati.km_percorsi = 0.0
        altri_dati.km_simulati = 0.0
        altri_dati.last_db_log_time = 0.0
        altri_dati.last_time = 0.0

    def test_motore_reads_real_map_and_maf_and_emits_proto(self):
        conn = _FakeConnection({
            "RPM": 2500.5,
            "SPEED": 72,
            "THROTTLE_POS": 33,
            "MAP": 101,
            "MAF": 12.5,
        })
        sio = _FakeSocket()
        db = _FakeDB()
        motore_prestazioni.leggi_dati(conn, sio, _FakeCfg(), None, db)

        self.assertEqual(len(sio.events), 1)
        event, payload, _ = sio.events[0]
        self.assertEqual(event, "motore")
        msg = obd_pb2.MotoreData()
        msg.ParseFromString(payload)
        self.assertAlmostEqual(msg.rpm, 2500.5)
        self.assertEqual(msg.pressione_map, 101)
        self.assertEqual(msg.flusso_maf, 12.5)
        self.assertFalse(msg.simulated)
        self.assertEqual(db.motore_inserts[0]["pressione_map"], 101)
        self.assertEqual(db.motore_inserts[0]["flusso_maf"], 12.5)

    def test_motore_simulates_without_connection(self):
        sio = _FakeSocket()
        db = _FakeDB()
        motore_prestazioni.leggi_dati(None, sio, _FakeCfg(), None, db)
        msg = obd_pb2.MotoreData()
        msg.ParseFromString(sio.events[0][1])
        self.assertTrue(msg.simulated)
        self.assertEqual(len(db.motore_inserts), 1)

    def test_altri_dati_persists_cumulative_km(self):
        conn = _FakeConnection({"SPEED": 60})
        sio = _FakeSocket()
        db = _FakeDB(last_km=100.0)
        with mock.patch.object(altri_dati, "DB_LOG_INTERVAL", 0), \
                mock.patch.object(altri_dati.time, "time", side_effect=[1000.0, 1000.0, 1000.0, 1036.0, 1036.0]):
            altri_dati.leggi_dati(conn, sio, db)
            altri_dati.leggi_dati(conn, sio, db)

        events = [p for e, p, _ in sio.events if e == "altri_dati"]
        self.assertEqual(len(events), 2)
        first = obd_pb2.AltriDati()
        first.ParseFromString(events[0])
        second = obd_pb2.AltriDati()
        second.ParseFromString(events[1])
        self.assertAlmostEqual(first.km_percorsi, 100.0)
        self.assertAlmostEqual(second.km_percorsi, 100.6, places=3)
        self.assertAlmostEqual(db.altri_inserts[-1]["km_percorsi"], 100.6, places=3)
        self.assertFalse(db.altri_inserts[-1]["simulated"])

    def test_altri_dati_simulation_is_not_persisted(self):
        sio = _FakeSocket()
        db = _FakeDB(last_km=50.0)
        with mock.patch.object(altri_dati.time, "time", return_value=2000.0), \
                mock.patch.object(altri_dati.random, "randint", return_value=36):
            altri_dati.leggi_dati(None, sio, db)
        msg = obd_pb2.AltriDati()
        msg.ParseFromString(sio.events[0][1])
        self.assertGreaterEqual(msg.km_percorsi, 50.0)
        self.assertEqual(len(db.altri_inserts), 0)


class ProtoTest(unittest.TestCase):
    def test_motore_roundtrip(self):
        msg = obd_pb2.MotoreData(
            rpm=2500.5,
            velocita=72,
            acceleratore=33,
            pressione_map=101,
            flusso_maf=12.5,
            simulated=False,
        )
        decoded = obd_pb2.MotoreData()
        decoded.ParseFromString(msg.SerializeToString())
        self.assertAlmostEqual(decoded.rpm, 2500.5)
        self.assertEqual(decoded.velocita, 72)
        self.assertFalse(decoded.simulated)

    def test_range_result_roundtrip(self):
        m = obd_pb2.MotoreData(rpm=900)
        a = obd_pb2.AltriDati(km_percorsi=12.5)
        result = obd_pb2.RangeResult(rows=[
            obd_pb2.RangeRow(timestamp="2026-01-01 10:00:00", motore=m),
            obd_pb2.RangeRow(timestamp="2026-01-01 10:00:10", altri_dati=a),
            obd_pb2.RangeRow(timestamp="2026-01-01 10:00:20", value_json='{"x":1}'),
        ])
        decoded = obd_pb2.RangeResult()
        decoded.ParseFromString(result.SerializeToString())
        self.assertEqual(len(decoded.rows), 3)
        self.assertEqual(decoded.rows[0].WhichOneof("payload"), "motore")
        self.assertEqual(decoded.rows[1].WhichOneof("payload"), "altri_dati")
        self.assertEqual(decoded.rows[2].value_json, '{"x":1}')


if __name__ == "__main__":
    unittest.main()
