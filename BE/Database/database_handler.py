import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "obd2py.db"

# Timestamp locali coerenti con l'orologio del Raspberry Pi (niente offset fisso +1h).
NOW_LOCAL = "datetime('now', 'localtime')"


class DatabaseHandler:
    def __init__(self, db_path=None, retention_days=30):
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.conn = None
        self.connect()
        self.create_tables()
        self.prune_old_data(retention_days)

    def connect(self):
        """Establishes a connection to the SQLite database."""
        try:
            self.conn = sqlite3.connect(str(self.db_path))
            self.conn.row_factory = sqlite3.Row  # Access columns by name
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("PRAGMA synchronous=NORMAL")
            print(f"✅ Connesso al database SQLite: {self.db_path}")
        except sqlite3.Error as e:
            print(f"❌ Errore di connessione al database: {e}")
            self.conn = None

    def close(self):
        """Closes the database connection."""
        if self.conn:
            self.conn.close()
            print("🔌 Connessione al database chiusa.")

    def create_tables(self):
        """Creates necessary tables and indexes if they don't exist."""
        if not self.conn:
            print("⚠️ Impossibile creare tabelle: nessuna connessione al database.")
            return

        try:
            cursor = self.conn.cursor()

            # Table for storing categories of data (e.g., 'motore', 'gyroscope')
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Categories (
                    CategoryID INTEGER PRIMARY KEY AUTOINCREMENT,
                    Name TEXT NOT NULL UNIQUE
                )
            """)

            # Table for storing time-series data from any category
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS OBDData (
                    DataID INTEGER PRIMARY KEY AUTOINCREMENT,
                    CategoryID INTEGER NOT NULL,
                    Value TEXT NOT NULL,
                    Timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (CategoryID) REFERENCES Categories (CategoryID)
                )
            """)

            # Table for storing Diagnostic Trouble Codes (DTCs)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS dtc_codes (
                    DTCID INTEGER PRIMARY KEY AUTOINCREMENT,
                    Timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    Code TEXT NOT NULL,
                    Description TEXT,
                    Status TEXT
                )
            """)

            # Table for storing performance engine data
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS MotorePrestazioniData (
                    DataID INTEGER PRIMARY KEY AUTOINCREMENT,
                    Timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    rpm INTEGER,
                    velocita INTEGER,
                    acceleratore INTEGER,
                    pressione_map INTEGER,
                    flusso_maf INTEGER,
                    simulated BOOLEAN NOT NULL
                )
            """)

            # Table for storing other data like km traveled
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS AltriDatiData (
                    DataID INTEGER PRIMARY KEY AUTOINCREMENT,
                    Timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    km_percorsi REAL,
                    simulated BOOLEAN NOT NULL
                )
            """)

            # Indici per le query a intervallo (grafici e storico).
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_motore_timestamp ON MotorePrestazioniData(Timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_altri_timestamp ON AltriDatiData(Timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_obddata_cat_ts ON OBDData(CategoryID, Timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_dtc_timestamp ON dtc_codes(Timestamp)")

            self.conn.commit()
            print("✅ Tabelle e indici del database verificati/creati con successo.")
        except sqlite3.Error as e:
            print(f"❌ Errore durante la creazione delle tabelle: {e}")

    def prune_old_data(self, retention_days):
        """Deletes rows older than retention_days from telemetry tables."""
        if not self.conn:
            return
        try:
            days = int(retention_days)
            if days <= 0:
                return
            cutoff = f"-{days} days"
            cursor = self.conn.cursor()
            removed = 0
            for table in ("MotorePrestazioniData", "AltriDatiData", "OBDData", "dtc_codes"):
                cursor.execute(
                    f"DELETE FROM {table} WHERE Timestamp < datetime('now', 'localtime', ?)",
                    (cutoff,),
                )
                removed += cursor.rowcount
            self.conn.commit()
            if removed:
                print(f"🧹 Rimossi {removed} record più vecchi di {days} giorni.")
        except sqlite3.Error as e:
            print(f"❌ Errore durante la pulizia dei dati vecchi: {e}")

    def get_or_create_category(self, category_name):
        """Gets the ID of a category, creating it if it doesn't exist."""
        if not self.conn:
            return None
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT CategoryID FROM Categories WHERE Name = ?", (category_name,))
            result = cursor.fetchone()
            if result:
                return result["CategoryID"]
            cursor.execute("INSERT INTO Categories (Name) VALUES (?)", (category_name,))
            self.conn.commit()
            return cursor.lastrowid
        except sqlite3.Error as e:
            print(f"❌ Errore in get_or_create_category: {e}")
            return None

    def insert_data(self, category_name, value):
        """Inserts a data point for a specific category."""
        if not self.conn:
            return
        category_id = self.get_or_create_category(category_name)
        if category_id:
            try:
                cursor = self.conn.cursor()
                cursor.execute(
                    f"INSERT INTO OBDData (CategoryID, Value, Timestamp) VALUES (?, ?, {NOW_LOCAL})",
                    (category_id, str(value)),
                )
                self.conn.commit()
            except sqlite3.Error as e:
                print(f"❌ Errore durante l'inserimento dei dati: {e}")

    def insert_motore_prestazioni_data(self, data):
        """Inserts a performance engine data point into the specific table."""
        if not self.conn:
            return
        try:
            cursor = self.conn.cursor()
            query = f"""
                INSERT INTO MotorePrestazioniData
                (rpm, velocita, acceleratore, pressione_map, flusso_maf, simulated, Timestamp)
                VALUES (:rpm, :velocita, :acceleratore, :pressione_map, :flusso_maf, :simulated, {NOW_LOCAL})
            """
            data_to_insert = {
                "rpm": data.get("rpm"),
                "velocita": data.get("velocita"),
                "acceleratore": data.get("acceleratore"),
                "pressione_map": data.get("pressione_map"),
                "flusso_maf": data.get("flusso_maf"),
                "simulated": bool(data.get("simulated", False)),
            }
            cursor.execute(query, data_to_insert)
            self.conn.commit()
        except sqlite3.Error as e:
            print(f"❌ Errore durante l'inserimento dei dati motore: {e}")

    def insert_altri_dati_data(self, data):
        """Inserts other data (like km_percorsi) into the specific table."""
        if not self.conn:
            return
        try:
            cursor = self.conn.cursor()
            query = f"""
                INSERT INTO AltriDatiData
                (km_percorsi, simulated, Timestamp)
                VALUES (:km_percorsi, :simulated, {NOW_LOCAL})
            """
            data_to_insert = {
                "km_percorsi": data.get("km_percorsi"),
                "simulated": bool(data.get("simulated", False)),
            }
            cursor.execute(query, data_to_insert)
            self.conn.commit()
        except sqlite3.Error as e:
            print(f"❌ Errore durante l'inserimento degli 'altri dati': {e}")

    def get_last_km(self):
        """Returns the last persisted cumulative km, or None."""
        if not self.conn:
            return None
        try:
            cursor = self.conn.cursor()
            cursor.execute(
                "SELECT km_percorsi FROM AltriDatiData WHERE simulated = 0 "
                "ORDER BY Timestamp DESC, DataID DESC LIMIT 1"
            )
            row = cursor.fetchone()
            return float(row["km_percorsi"]) if row and row["km_percorsi"] is not None else None
        except sqlite3.Error as e:
            print(f"❌ Errore durante la lettura degli ultimi km: {e}")
            return None

    def insert_dtc(self, code, description, status):
        """Inserts a Diagnostic Trouble Code (DTC) into the database."""
        if not self.conn:
            return
        try:
            cursor = self.conn.cursor()
            cursor.execute(
                f"INSERT INTO dtc_codes (Code, Description, Status, Timestamp) VALUES (?, ?, ?, {NOW_LOCAL})",
                (code, description, status),
            )
            self.conn.commit()
            print(f"✅ DTC Inserito: {code}")
        except sqlite3.Error as e:
            print(f"❌ Errore durante l'inserimento del DTC: {e}")

    def get_data_by_category_and_range(self, category_name, start_date, end_date):
        """
        Retrieves data for a specific category within a given date range.
        Dates should be in 'YYYY-MM-DD HH:MM:SS' format.
        """
        if not self.conn:
            print("⚠️ Impossibile recuperare dati: nessuna connessione al database.")
            return []

        try:
            cursor = self.conn.cursor()
            query = ""

            if category_name == "motore_prestazioni":
                query = """
                    SELECT Timestamp, rpm, velocita, acceleratore, pressione_map, flusso_maf, simulated
                    FROM MotorePrestazioniData
                    WHERE Timestamp BETWEEN ? AND ?
                    ORDER BY Timestamp ASC
                """
            elif category_name == "altri_dati":
                query = """
                    SELECT Timestamp, km_percorsi, simulated
                    FROM AltriDatiData
                    WHERE Timestamp BETWEEN ? AND ?
                    ORDER BY Timestamp ASC
                """
            else:
                # Fallback to the generic OBDData table for other categories
                query = """
                    SELECT d.Timestamp, d.Value
                    FROM OBDData d
                    JOIN Categories c ON d.CategoryID = c.CategoryID
                    WHERE c.Name = ? AND d.Timestamp BETWEEN ? AND ?
                    ORDER BY d.Timestamp ASC
                """

            if category_name in ["motore_prestazioni", "altri_dati"]:
                cursor.execute(query, (start_date, end_date))
            else:
                cursor.execute(query, (category_name, start_date, end_date))

            return [dict(row) for row in cursor.fetchall()]

        except sqlite3.Error as e:
            print(f"❌ Errore durante il recupero dei dati per intervallo: {e}")
            return []
