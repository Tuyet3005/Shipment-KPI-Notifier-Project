"""
BƯỚC 1: Tạo database và mock data
===================================
Mô phỏng 3 bảng của hệ thống Grab:
  - drivers   : thông tin tài xế
  - zones     : khu vực hoạt động
  - trips     : lịch sử chuyến đi (30 ngày gần nhất)

Chạy file này 1 lần duy nhất để khởi tạo DB.
"""

import sqlite3
import random
from datetime import datetime, timedelta
from pathlib import Path

# ── Cấu hình ──────────────────────────────────────────────────────────────────
DB_PATH = Path(__file__).parent / "data" / "grab.db"
SEED = 42          # cố định random để kết quả tái tạo được
N_DRIVERS = 30
N_TRIPS = 500
DAYS_BACK = 30     # sinh data 30 ngày gần nhất

random.seed(SEED)


# ── Tạo bảng ──────────────────────────────────────────────────────────────────
CREATE_TABLES = """
CREATE TABLE IF NOT EXISTS drivers (
    driver_id   TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    tier        TEXT NOT NULL,   -- 'Gold', 'Silver', 'Bronze'
    zone_id     TEXT NOT NULL,
    joined_date TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS zones (
    zone_id   TEXT PRIMARY KEY,
    zone_name TEXT NOT NULL,
    city      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trips (
    trip_id        TEXT PRIMARY KEY,
    driver_id      TEXT NOT NULL,
    zone_id        TEXT NOT NULL,
    status         TEXT NOT NULL,   -- 'completed', 'cancelled', 'failed'
    fare           REAL,            -- VND (nghìn đồng)
    distance_km    REAL,
    rating         REAL,            -- 1.0 – 5.0  (NULL nếu cancelled)
    pickup_time    TEXT NOT NULL,   -- ISO-8601
    dropoff_time   TEXT,            -- NULL nếu cancelled/failed
    sla_breached   INTEGER NOT NULL DEFAULT 0,  -- 1 = trễ SLA
    FOREIGN KEY (driver_id) REFERENCES drivers(driver_id),
    FOREIGN KEY (zone_id)   REFERENCES zones(zone_id)
);
"""


# ── Dữ liệu mẫu ───────────────────────────────────────────────────────────────
ZONE_DATA = [
    ("Z01", "Quận 1",        "HCMC"),
    ("Z02", "Quận 7",        "HCMC"),
    ("Z03", "Thủ Đức",       "HCMC"),
    ("Z04", "Bình Thạnh",    "HCMC"),
    ("Z05", "Hoàn Kiếm",     "Hanoi"),
    ("Z06", "Cầu Giấy",      "Hanoi"),
]

DRIVER_NAMES = [
    "Nguyễn Văn An", "Trần Minh Đức", "Lê Quốc Hùng", "Phạm Thế Vinh",
    "Hoàng Văn Nam", "Vũ Đình Tú", "Đặng Hữu Phúc", "Bùi Thanh Sơn",
    "Đinh Văn Long", "Lý Minh Khoa", "Trương Quang Huy", "Phan Văn Bình",
    "Võ Đức Thắng", "Mai Văn Dũng", "Tô Quang Minh", "Hồ Ngọc Thành",
    "Dương Văn Tâm", "Châu Văn Linh", "Ngô Quốc Bảo", "Lưu Đình Tuấn",
    "Cù Văn Nghĩa", "Trịnh Minh Hòa", "Quách Đức Thọ", "La Văn Cường",
    "Tăng Quang Đạt", "Mạc Văn Lực", "Kiều Quốc Trọng", "Doãn Văn Hải",
    "Âu Dương Phát", "Từ Minh Quân",
]

TIERS = ["Gold", "Silver", "Bronze"]
TIER_WEIGHTS = [0.2, 0.3, 0.5]          # Gold hiếm hơn Bronze
STATUS_WEIGHTS = [0.80, 0.12, 0.08]     # completed / cancelled / failed


def random_date(days_back: int) -> datetime:
    """Trả về datetime ngẫu nhiên trong khoảng days_back ngày trở lại."""
    seconds_back = days_back * 24 * 3600
    offset = random.randint(0, seconds_back)
    return datetime.now() - timedelta(seconds=offset)


def generate_drivers() -> list[tuple]:
    drivers = []
    for i, name in enumerate(DRIVER_NAMES):
        driver_id = f"DRV{i+1:03d}"
        tier = random.choices(TIERS, weights=TIER_WEIGHTS)[0]
        zone = random.choice(ZONE_DATA)[0]
        joined = (datetime.now() - timedelta(days=random.randint(60, 730))).date()
        drivers.append((driver_id, name, tier, zone, str(joined)))
    return drivers


def generate_trips(drivers: list[tuple]) -> list[tuple]:
    trips = []
    driver_ids = [d[0] for d in drivers]

    for i in range(N_TRIPS):
        trip_id = f"TRIP{i+1:05d}"
        driver_id = random.choice(driver_ids)

        # Lấy zone từ driver (hoặc random zone khác đôi khi)
        driver_zone = next(d[3] for d in drivers if d[0] == driver_id)
        zone_id = driver_zone if random.random() < 0.7 else random.choice(ZONE_DATA)[0]

        status = random.choices(
            ["completed", "cancelled", "failed"],
            weights=STATUS_WEIGHTS
        )[0]

        pickup_dt = random_date(DAYS_BACK)
        pickup_str = pickup_dt.strftime("%Y-%m-%d %H:%M:%S")

        if status == "completed":
            distance = round(random.uniform(1.5, 25.0), 2)
            fare = round(distance * random.uniform(8, 14) + random.uniform(5, 20), 2)
            duration_min = random.randint(10, 60)
            dropoff_str = (pickup_dt + timedelta(minutes=duration_min)).strftime("%Y-%m-%d %H:%M:%S")
            rating = round(random.uniform(3.0, 5.0), 1)
            sla_breached = 1 if random.random() < 0.10 else 0   # 10% SLA breach
        else:
            fare, distance, dropoff_str, rating = None, None, None, None
            sla_breached = 0

        trips.append((
            trip_id, driver_id, zone_id, status,
            fare, distance, rating,
            pickup_str, dropoff_str, sla_breached
        ))

    return trips


# ── Main ───────────────────────────────────────────────────────────────────────
def setup():
    DB_PATH.parent.mkdir(exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Tạo bảng
    cursor.executescript(CREATE_TABLES)

    # Xoá data cũ (nếu chạy lại)
    for table in ("trips", "drivers", "zones"):
        cursor.execute(f"DELETE FROM {table}")

    # Insert zones
    cursor.executemany(
        "INSERT INTO zones VALUES (?, ?, ?)",
        ZONE_DATA
    )

    # Insert drivers
    drivers = generate_drivers()
    cursor.executemany(
        "INSERT INTO drivers VALUES (?, ?, ?, ?, ?)",
        drivers
    )

    # Insert trips
    trips = generate_trips(drivers)
    cursor.executemany(
        "INSERT INTO trips VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        trips
    )

    conn.commit()

    # Kiểm tra
    print("✅ Database tạo thành công!")
    print(f"   📁 Path: {DB_PATH}")
    for table in ("zones", "drivers", "trips"):
        count = cursor.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"   📋 {table}: {count} rows")

    conn.close()


if __name__ == "__main__":
    setup()
