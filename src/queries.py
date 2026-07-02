"""
BƯỚC 2B: SQL Queries
=====================
Tập trung toàn bộ SQL vào 1 file — đây là best practice.
Lý do: dễ review, dễ optimize, dễ tìm khi cần sửa.

Mỗi function trả về pd.DataFrame để processor.py xử lý tiếp.
Dùng SQL nâng cao: CTE, Window Functions, GROUP BY + HAVING.
"""

from datetime import datetime, timedelta
import sys
from pathlib import Path

if __package__ is None or __package__ == "":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.db import run_query


def get_daily_summary(date: str = None) -> object:
    """
    Tổng quan chuyến xe trong ngày: tổng trips, revenue, tỉ lệ hoàn thành.

    Args:
        date: định dạng 'YYYY-MM-DD', mặc định là hôm qua

    Dùng kỹ thuật:
        - DATE() để lọc theo ngày
        - CASE WHEN để tính conditional count (pivot nhỏ)
        - ROUND() để làm gọn số
    """
    if date is None:
        date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    sql = """
        SELECT
            DATE(pickup_time)                           AS report_date,
            COUNT(*)                                    AS total_trips,
            SUM(CASE WHEN status = 'completed'  THEN 1 ELSE 0 END) AS completed,
            SUM(CASE WHEN status = 'cancelled'  THEN 1 ELSE 0 END) AS cancelled,
            SUM(CASE WHEN status = 'failed'     THEN 1 ELSE 0 END) AS failed,
            ROUND(
                SUM(CASE WHEN status = 'completed' THEN 1.0 ELSE 0 END)
                / COUNT(*) * 100, 1
            )                                           AS completion_rate_pct,
            ROUND(SUM(fare), 0)                         AS total_revenue,
            ROUND(AVG(fare), 1)                         AS avg_fare,
            ROUND(AVG(rating), 2)                       AS avg_rating,
            SUM(sla_breached)                           AS sla_breaches
        FROM trips
        WHERE DATE(pickup_time) = ?
        GROUP BY DATE(pickup_time)
    """
    return run_query(sql, (date,))


def get_driver_kpi(date: str = None, top_n: int = 10) -> object:
    """
    KPI của từng tài xế trong ngày, kèm rank bằng Window Function.

    Dùng kỹ thuật nâng cao:
        - CTE (WITH ...) để tách logic thành các bước rõ ràng
        - RANK() OVER (PARTITION BY ... ORDER BY ...) — Window Function
        - HAVING để lọc sau GROUP BY
    """
    if date is None:
        date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    sql = """
        -- CTE 1: tính KPI thô của mỗi driver
        WITH driver_stats AS (
            SELECT
                t.driver_id,
                d.name                                          AS driver_name,
                d.tier,
                z.zone_name,
                COUNT(*)                                        AS total_trips,
                SUM(CASE WHEN t.status = 'completed' THEN 1 ELSE 0 END) AS completed_trips,
                ROUND(
                    SUM(CASE WHEN t.status = 'completed' THEN 1.0 ELSE 0 END)
                    / COUNT(*) * 100, 1
                )                                               AS completion_rate,
                ROUND(SUM(t.fare), 0)                          AS revenue,
                ROUND(AVG(t.rating), 2)                        AS avg_rating,
                SUM(t.sla_breached)                            AS sla_breaches
            FROM trips t
            JOIN drivers d ON t.driver_id = d.driver_id
            JOIN zones z   ON t.zone_id   = z.zone_id
            WHERE DATE(t.pickup_time) = ?
            GROUP BY t.driver_id, d.name, d.tier, z.zone_name
            HAVING total_trips >= 3   -- lọc driver chạy ít hơn 3 chuyến
        ),

        -- CTE 2: thêm rank doanh thu bằng Window Function
        ranked AS (
            SELECT
                *,
                RANK() OVER (ORDER BY revenue DESC)            AS revenue_rank,
                RANK() OVER (ORDER BY avg_rating DESC)         AS rating_rank
            FROM driver_stats
        )

        SELECT *
        FROM ranked
        ORDER BY revenue DESC
        LIMIT ?
    """
    return run_query(sql, (date, top_n))


def get_zone_performance(date: str = None) -> object:
    """
    So sánh hiệu suất giữa các khu vực (zone).

    Dùng kỹ thuật:
        - Multi-table JOIN (3 bảng)
        - Aggregate function + GROUP BY nhiều cột
    """
    if date is None:
        date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    sql = """
        SELECT
            z.zone_id,
            z.zone_name,
            z.city,
            COUNT(t.trip_id)                                    AS total_trips,
            SUM(CASE WHEN t.status = 'completed' THEN 1 ELSE 0 END) AS completed,
            ROUND(
                SUM(CASE WHEN t.status = 'completed' THEN 1.0 ELSE 0 END)
                / COUNT(*) * 100, 1
            )                                                   AS completion_rate,
            ROUND(SUM(t.fare), 0)                              AS revenue,
            ROUND(AVG(t.rating), 2)                            AS avg_rating,
            COUNT(DISTINCT t.driver_id)                        AS active_drivers
        FROM zones z
        LEFT JOIN trips t ON z.zone_id = t.zone_id
            AND DATE(t.pickup_time) = ?
        GROUP BY z.zone_id, z.zone_name, z.city
        ORDER BY revenue DESC NULLS LAST
    """
    return run_query(sql, (date,))


def get_sla_breach_drivers(date: str = None) -> object:
    """
    Danh sách driver có vi phạm SLA — cần alert ngay.

    Đây là loại query quan trọng trong ops: identify problems nhanh.
    """
    if date is None:
        date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    sql = """
        SELECT
            d.driver_id,
            d.name,
            d.tier,
            z.zone_name,
            COUNT(t.trip_id)       AS total_trips,
            SUM(t.sla_breached)    AS sla_breaches,
            ROUND(
                SUM(t.sla_breached) * 100.0 / COUNT(t.trip_id), 1
            )                      AS sla_breach_rate_pct
        FROM trips t
        JOIN drivers d ON t.driver_id = d.driver_id
        JOIN zones z   ON t.zone_id = z.zone_id
        WHERE DATE(t.pickup_time) = ?
          AND t.status = 'completed'
        GROUP BY d.driver_id, d.name, d.tier, z.zone_name
        HAVING sla_breaches >= 2
        ORDER BY sla_breach_rate_pct DESC
    """
    return run_query(sql, (date,))
