import sqlite3


class Database:
    """Data tier: the only place that runs SQL. Plain values in, raw rows out."""

    def __init__(self, path="bloodbank.db"):
        self.conn = sqlite3.connect(path)
        self._run("PRAGMA foreign_keys = ON")
        self._run("""CREATE TABLE IF NOT EXISTS donors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            blood_type TEXT NOT NULL,
            last_donation TEXT,
            phone TEXT NOT NULL UNIQUE)""")
        self._run("""CREATE TABLE IF NOT EXISTS blood_units (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            donor_id INTEGER REFERENCES donors(id),
            blood_type TEXT NOT NULL,
            collected TEXT NOT NULL,
            expires TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'available'
                CHECK (status IN ('available', 'issued', 'expired')))""")
        self._run("""CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            hospital TEXT NOT NULL,
            blood_type TEXT NOT NULL,
            units INTEGER NOT NULL CHECK (units > 0),
            issued INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'pending')""")

    def _run(self, sql, params=()):
        with self.conn:
            return self.conn.execute(sql, params)

    # ---------- donors ----------
    # row: (id, name, blood_type, last_donation, phone)
    def add_donor(self, name, blood_type, phone):
        sql = "INSERT INTO donors (name, blood_type, phone) VALUES (?, ?, ?)"
        return self._run(sql, (name, blood_type, phone)).lastrowid

    def all_donors(self):
        return self._run("SELECT * FROM donors ORDER BY id").fetchall()

    def get_donor(self, did):
        return self._run("SELECT * FROM donors WHERE id=?", (did,)).fetchall()

    def set_last_donation(self, did, day):
        self._run("UPDATE donors SET last_donation=? WHERE id=?", (day, did))

    # ---------- blood units ----------
    # row: (id, donor_id, blood_type, collected, expires, status)
    def add_unit(self, donor_id, blood_type, collected, expires):
        self._run("INSERT INTO blood_units "
                  "(donor_id, blood_type, collected, expires) "
                  "VALUES (?, ?, ?, ?)",
                  (donor_id, blood_type, collected, expires))

    def units_by_status(self, status):
        sql = "SELECT * FROM blood_units WHERE status=? ORDER BY expires"
        return self._run(sql, (status,)).fetchall()

    def count_available(self, today):
        sql = ("SELECT blood_type, COUNT(*) FROM blood_units "
               "WHERE status='available' AND expires >= ? "
               "GROUP BY blood_type")
        return self._run(sql, (today,)).fetchall()

    def count_expiring(self, today, last_day):
        sql = ("SELECT COUNT(*) FROM blood_units "
               "WHERE status='available' AND expires >= ? AND expires <= ?")
        return self._run(sql, (today, last_day)).fetchone()[0]

    def mark_expired(self, today):
        sql = ("UPDATE blood_units SET status='expired' "
               "WHERE status='available' AND expires < ?")
        return self._run(sql, (today,)).rowcount

    def available_of_types(self, types, today):
        marks = ",".join("?" * len(types))
        sql = ("SELECT * FROM blood_units "
               "WHERE status='available' AND expires >= ? "
               "AND blood_type IN (" + marks + ") ORDER BY expires, id")
        return self._run(sql, (today,) + tuple(types)).fetchall()

    def set_unit_status(self, uid, status):
        self._run("UPDATE blood_units SET status=? WHERE id=?", (status, uid))

    # ---------- requests ----------
    # row: (id, hospital, blood_type, units, issued, status)
    def add_request(self, hospital, blood_type, units):
        sql = "INSERT INTO requests (hospital, blood_type, units) VALUES (?, ?, ?)"
        return self._run(sql, (hospital, blood_type, units)).lastrowid

    def all_requests(self):
        return self._run("SELECT * FROM requests ORDER BY id DESC").fetchall()

    def get_request(self, rid):
        return self._run("SELECT * FROM requests WHERE id=?", (rid,)).fetchall()

    def update_request(self, rid, issued, status):
        self._run("UPDATE requests SET issued=?, status=? WHERE id=?",
                  (issued, status, rid))
