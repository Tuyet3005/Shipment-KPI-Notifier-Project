"""
BƯỚC 2A: Kết nối Database
===========================
Module này đóng gói toàn bộ logic kết nối DB.
Lý do tách riêng: nếu sau này đổi từ SQLite → BigQuery/Postgres,
chỉ cần sửa file này, không cần đụng vào code xử lý.

Pattern: Context Manager (dùng with ... as) để tự động đóng kết nối.
"""

import sqlite3
import pandas as pd
from pathlib import Path
from contextlib import contextmanager

DB_PATH = Path(__file__).parent.parent / "data" / "grab.db"


@contextmanager
def get_connection():
    """
    Context manager để kết nối DB.
    Tự động commit và đóng kết nối sau khi xong.

    Cách dùng:
        with get_connection() as conn:
            df = pd.read_sql(sql, conn)
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row   # trả về dict-like thay vì tuple
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def run_query(sql: str, params: tuple = ()) -> pd.DataFrame:
    """
    Chạy một SQL query và trả về DataFrame.

    Args:
        sql    : câu lệnh SQL
        params : tham số để tránh SQL injection, ví dụ ("completed", "2024-01-01")

    Returns:
        pd.DataFrame với kết quả query

    Ví dụ:
        df = run_query("SELECT * FROM trips WHERE status = ?", ("completed",))
    """
    with get_connection() as conn:
        df = pd.read_sql_query(sql, conn, params=params)
    return df


def test_connection() -> bool:
    """Kiểm tra kết nối DB có hoạt động không."""
    try:
        df = run_query("SELECT COUNT(*) as total FROM trips")
        print(f"✅ Kết nối DB thành công — {df['total'][0]} trips trong DB")
        return True
    except Exception as e:
        print(f"❌ Lỗi kết nối DB: {e}")
        return False


if __name__ == "__main__":
    test_connection()
