"""
BƯỚC 5B: Scheduler — Tự động chạy mỗi ngày
=============================================
Dùng thư viện `schedule` để tạo cron-job bằng Python thuần.

Thực tế ở Grab/công ty lớn người ta dùng Airflow hoặc cron trên Linux.
File này dùng schedule để bạn hiểu concept trước khi học Airflow.

Chạy: python scheduler.py
(Giữ terminal/process này chạy liên tục, ví dụ trong tmux hoặc systemd)

So sánh với crontab (Linux):
  Crontab:    0 7 * * * python /path/to/main.py
  Schedule:   schedule.every().day.at("07:00").do(job)
"""

import schedule
import time
import logging
import sys
from datetime import datetime

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from main import run_pipeline

# ── Logging setup ─────────────────────────────────────────────────────────────
# Thực tế nên ghi log ra file để troubleshoot sau này
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),                          # in ra console
        logging.FileHandler("data/kpi_bot.log"),         # ghi ra file
    ]
)
logger = logging.getLogger(__name__)


# ── Job definitions ───────────────────────────────────────────────────────────
def morning_report():
    """Báo cáo hàng ngày lúc 7:00 sáng."""
    logger.info("🕖 Bắt đầu morning report job")
    try:
        run_pipeline()
        logger.info("✅ Morning report hoàn thành")
    except Exception as e:
        logger.error(f"❌ Morning report thất bại: {e}")


def health_check():
    """Log heartbeat mỗi giờ để biết scheduler vẫn đang chạy."""
    logger.info(f"💓 Scheduler đang hoạt động — {datetime.now().strftime('%H:%M')}")


# ── Schedule setup ────────────────────────────────────────────────────────────
def setup_schedule():
    # Báo cáo chính: 7:00 sáng mỗi ngày
    schedule.every().day.at("07:00").do(morning_report)

    # Heartbeat mỗi 60 phút
    schedule.every(60).minutes.do(health_check)

    logger.info("📅 Schedule đã được thiết lập:")
    logger.info("   - Morning report: 07:00 hằng ngày")
    logger.info("   - Health check  : mỗi 60 phút")


def run():
    setup_schedule()
    logger.info("🤖 Grab KPI Bot scheduler đang chạy... (Ctrl+C để dừng)")

    # Main loop
    while True:
        schedule.run_pending()
        time.sleep(30)  # kiểm tra mỗi 30 giây


if __name__ == "__main__":
    # Để test ngay mà không cần đợi đến 7:00
    import sys
    if "--test" in sys.argv:
        print("🧪 Test mode: chạy job ngay lập tức")
        morning_report()
    else:
        run()
