
import sqlite3
from pathlib import Path
from datetime import datetime

DB_NAME = Path(__file__).resolve().parent / "ration.db"


# ==========================================
# DATABASE CONNECTION
# ==========================================

def connect_db():
    connection = sqlite3.connect(str(DB_NAME))
    connection.row_factory = sqlite3.Row
    return connection


# ==========================================
# CREATE DATABASE TABLES
# ==========================================

def create_table():
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ration_cards (
            card_number TEXT PRIMARY KEY,
            holder_name TEXT NOT NULL,
            district TEXT NOT NULL,
            shop_number TEXT NOT NULL,
            card_type TEXT NOT NULL,
            status TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS monthly_ration_transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            card_number TEXT NOT NULL,
            month INTEGER NOT NULL,
            year INTEGER NOT NULL,
            commodity TEXT NOT NULL,
            expected_qty REAL NOT NULL DEFAULT 0,
            received_qty REAL NOT NULL DEFAULT 0,
            transaction_status TEXT DEFAULT 'Pending',
            recorded_reason TEXT DEFAULT '',
            data_type TEXT DEFAULT 'DEMO'
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS shortage_verifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            card_number TEXT NOT NULL,
            month INTEGER NOT NULL,
            year INTEGER NOT NULL,
            commodity TEXT NOT NULL,
            expected_qty REAL NOT NULL,
            received_qty REAL NOT NULL,
            shortage_qty REAL NOT NULL,
            reason TEXT NOT NULL,
            evidence_reference TEXT DEFAULT '',
            verification_status TEXT DEFAULT 'Pending',
            admin_remarks TEXT DEFAULT '',
            verified_by TEXT DEFAULT '',
            verified_at TEXT DEFAULT '',
            UNIQUE(card_number, month, year, commodity)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS live_distribution_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_id TEXT NOT NULL UNIQUE,
            card_number TEXT NOT NULL,
            fps_shop TEXT DEFAULT '',
            district TEXT DEFAULT '',
            commodity TEXT NOT NULL,
            quantity REAL NOT NULL,
            event_time TEXT NOT NULL,
            source TEXT DEFAULT 'AUTHORIZED_API',
            created_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_monthly_card_month
        ON monthly_ration_transactions(card_number, month, year)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_shortage_card
        ON shortage_verifications(card_number)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_live_event_time
        ON live_distribution_events(event_time)
    """)

    connection.commit()
    connection.close()


# ==========================================
# SAMPLE RATION CARD DATA
# ==========================================

def insert_sample_data():
    connection = connect_db()
    cursor = connection.cursor()

    sample_cards = [
        ("TG1001", "Ravi Kumar", "Hyderabad", "FPS001", "AAY", "Active"),
        ("TG1002", "Sita Devi", "Warangal", "FPS002", "PHH", "Active"),
        ("TG1003", "Ramesh", "Nalgonda", "FPS003", "PHH", "Active"),
        ("TG1004", "Lakshmi", "Karimnagar", "FPS004", "AAY", "Active"),
        ("TG1005", "Suresh", "Khammam", "FPS005", "PHH", "Inactive")
    ]

    cursor.executemany("""
        INSERT OR IGNORE INTO ration_cards
        (card_number, holder_name, district, shop_number, card_type, status)
        VALUES (?, ?, ?, ?, ?, ?)
    """, sample_cards)

    connection.commit()
    connection.close()


# ==========================================
# SAMPLE MONTHLY RATION DATA
# DEMO DATA ONLY
# ==========================================

def insert_sample_monthly_data():
    connection = connect_db()
    cursor = connection.cursor()

    sample_transactions = [
        ("TG1001", 1, 2025, "Rice", 25, 25, "Received", "", "DEMO"),
        ("TG1001", 1, 2025, "Wheat", 5, 3, "Partial", "Shortage reported", "DEMO"),
        ("TG1001", 2, 2025, "Rice", 25, 20, "Partial", "Shortage reported", "DEMO"),
        ("TG1001", 2, 2025, "Wheat", 5, 5, "Received", "", "DEMO"),
        ("TG1001", 3, 2025, "Rice", 25, 25, "Received", "", "DEMO"),

        ("TG1002", 1, 2025, "Rice", 20, 20, "Received", "", "DEMO"),
        ("TG1002", 1, 2025, "Wheat", 5, 4, "Partial", "Shortage reported", "DEMO"),
        ("TG1002", 2, 2025, "Rice", 20, 15, "Partial", "Shortage reported", "DEMO"),
        ("TG1002", 3, 2025, "Rice", 20, 20, "Received", "", "DEMO"),

        ("TG1003", 1, 2025, "Rice", 20, 18, "Partial", "Shortage reported", "DEMO"),
        ("TG1003", 2, 2025, "Rice", 20, 20, "Received", "", "DEMO"),
        ("TG1003", 3, 2025, "Rice", 20, 20, "Received", "", "DEMO"),

        ("TG1004", 1, 2025, "Rice", 25, 25, "Received", "", "DEMO"),
        ("TG1004", 2, 2025, "Rice", 25, 22, "Partial", "Shortage reported", "DEMO"),
        ("TG1004", 3, 2025, "Rice", 25, 25, "Received", "", "DEMO"),

        ("TG1005", 1, 2025, "Rice", 20, 0, "Not Received", "Demo record", "DEMO")
    ]

    for row in sample_transactions:
        cursor.execute("""
            INSERT INTO monthly_ration_transactions
            (card_number, month, year, commodity, expected_qty,
             received_qty, transaction_status, recorded_reason, data_type)
            SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?
            WHERE NOT EXISTS (
                SELECT 1
                FROM monthly_ration_transactions
                WHERE card_number = ?
                AND month = ?
                AND year = ?
                AND commodity = ?
            )
        """, row + (row[0], row[1], row[2], row[3]))

    connection.commit()
    connection.close()


# ==========================================
# RATION CARD FUNCTIONS
# ==========================================

def get_card_details(card_number):
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT * FROM ration_cards
        WHERE card_number = ?
    """, (card_number,))

    result = cursor.fetchone()
    connection.close()
    return result


def get_dashboard_stats():
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("SELECT COUNT(*) FROM ration_cards")
    total_cards = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*) FROM ration_cards
        WHERE status = 'Active'
    """)
    active_cards = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*) FROM ration_cards
        WHERE status = 'Inactive'
    """)
    inactive_cards = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(DISTINCT district)
        FROM ration_cards
    """)
    total_districts = cursor.fetchone()[0]

    connection.close()

    return {
        "total_cards": total_cards,
        "active_cards": active_cards,
        "inactive_cards": inactive_cards,
        "total_districts": total_districts
    }


def get_district_card_counts():
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT district, COUNT(*) AS card_count
        FROM ration_cards
        GROUP BY district
        ORDER BY district
    """)

    result = cursor.fetchall()
    connection.close()
    return result


def get_all_cards():
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT * FROM ration_cards
        ORDER BY card_number
    """)

    result = cursor.fetchall()
    connection.close()
    return result


def add_card(card_number, holder_name, district,
             shop_number, card_type, status):

    connection = connect_db()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            INSERT INTO ration_cards
            (card_number, holder_name, district,
             shop_number, card_type, status)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            card_number, holder_name, district,
            shop_number, card_type, status
        ))

        connection.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        connection.close()


def get_card_by_number(card_number):
    return get_card_details(card_number)


def update_card(card_number, holder_name, district,
                shop_number, card_type, status):

    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE ration_cards
        SET holder_name = ?,
            district = ?,
            shop_number = ?,
            card_type = ?,
            status = ?
        WHERE card_number = ?
    """, (
        holder_name, district, shop_number,
        card_type, status, card_number
    ))

    connection.commit()
    connection.close()


def delete_card(card_number):
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM ration_cards
        WHERE card_number = ?
    """, (card_number,))

    connection.commit()
    connection.close()


# ==========================================
# MONTHLY RATION MONITORING
# ==========================================

def get_monthly_transactions(card_number=None, month=None):
    connection = connect_db()
    cursor = connection.cursor()

    query = """
        SELECT
            t.card_number,
            COALESCE(r.holder_name, '') AS holder_name,
            COALESCE(r.district, '') AS district,
            COALESCE(r.shop_number, '') AS shop_number,
            t.month,
            t.year,
            t.commodity,
            t.expected_qty,
            t.received_qty,
            t.transaction_status,
            t.recorded_reason,
            t.data_type
        FROM monthly_ration_transactions t
        LEFT JOIN ration_cards r
            ON t.card_number = r.card_number
        WHERE 1=1
    """

    parameters = []

    if card_number:
        query += " AND t.card_number = ?"
        parameters.append(card_number)

    if month:
        query += " AND t.month = ?"
        parameters.append(int(month))

    query += """
        ORDER BY t.year DESC, t.month DESC, t.card_number
    """

    cursor.execute(query, parameters)
    result = cursor.fetchall()
    connection.close()
    return result


def get_monitoring_card_numbers():
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT DISTINCT r.card_number, r.holder_name
        FROM ration_cards r
        INNER JOIN monthly_ration_transactions t
            ON r.card_number = t.card_number
        ORDER BY r.card_number
    """)

    result = cursor.fetchall()
    connection.close()
    return result


def add_monthly_transaction(card_number, month, year, commodity,
                            expected_qty, received_qty,
                            transaction_status="Pending",
                            recorded_reason="", data_type="DEMO"):

    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO monthly_ration_transactions
        (card_number, month, year, commodity, expected_qty,
         received_qty, transaction_status, recorded_reason, data_type)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        card_number, month, year, commodity,
        expected_qty, received_qty,
        transaction_status, recorded_reason, data_type
    ))

    connection.commit()
    connection.close()


# ==========================================
# SHORTAGE VERIFICATION
# ==========================================

def save_shortage_verification(
    card_number,
    month,
    year,
    commodity,
    expected_qty,
    received_qty,
    reason,
    evidence_reference="",
    verification_status="Pending",
    admin_remarks="",
    verified_by="admin"
):

    shortage_qty = max(
        0,
        float(expected_qty) - float(received_qty)
    )

    verified_at = ""

    if verification_status in ("Verified", "Rejected"):
        verified_at = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO shortage_verifications (
            card_number, month, year, commodity,
            expected_qty, received_qty, shortage_qty,
            reason, evidence_reference, verification_status,
            admin_remarks, verified_by, verified_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

        ON CONFLICT(card_number, month, year, commodity)
        DO UPDATE SET
            expected_qty = excluded.expected_qty,
            received_qty = excluded.received_qty,
            shortage_qty = excluded.shortage_qty,
            reason = excluded.reason,
            evidence_reference = excluded.evidence_reference,
            verification_status = excluded.verification_status,
            admin_remarks = excluded.admin_remarks,
            verified_by = excluded.verified_by,
            verified_at = excluded.verified_at
    """, (
        card_number, month, year, commodity,
        expected_qty, received_qty, shortage_qty,
        reason, evidence_reference, verification_status,
        admin_remarks, verified_by, verified_at
    ))

    connection.commit()
    connection.close()


def get_shortage_verifications():
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            v.*,
            COALESCE(r.holder_name, '') AS holder_name,
            COALESCE(r.district, '') AS district,
            COALESCE(r.shop_number, '') AS shop_number
        FROM shortage_verifications v
        LEFT JOIN ration_cards r
            ON v.card_number = r.card_number
        ORDER BY v.id DESC
    """)

    result = cursor.fetchall()
    connection.close()
    return result


# ==========================================
# LIVE DISTRIBUTION MONITORING
# ==========================================

def save_live_distribution_event(
    transaction_id,
    card_number,
    commodity,
    quantity,
    event_time,
    fps_shop="",
    district="",
    source="AUTHORIZED_API"
):

    connection = connect_db()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            INSERT INTO live_distribution_events (
                transaction_id,
                card_number,
                fps_shop,
                district,
                commodity,
                quantity,
                event_time,
                source,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            transaction_id,
            card_number,
            fps_shop,
            district,
            commodity,
            quantity,
            event_time,
            source,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

        connection.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        connection.close()


def get_live_distribution_events():
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT *
        FROM live_distribution_events
        ORDER BY event_time DESC
    """)

    result = cursor.fetchall()
    connection.close()
    return result


# ==========================================
# INITIALIZE DATABASE
# ==========================================

create_table()
insert_sample_data()
insert_sample_monthly_data()
