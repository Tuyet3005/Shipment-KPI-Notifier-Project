"""
BƯỚC 5A: Entry Point — Chạy toàn bộ pipeline 1 lần
======================================================
Đây là file bạn chạy thủ công để test, hoặc để CI/CD trigger.

Chạy: python main.py
      python main.py --date 2024-01-15   # báo cáo ngày cụ thể
      python main.py --dry-run           # xem preview, không gửi Slack
"""

import argparse
import sys


from src.processor import build_report
from src.slack_notifier import send_report


def parse_args():
    parser = argparse.ArgumentParser(
        description="Grab KPI Bot — tạo và gửi báo cáo KPI hàng ngày"
    )
    parser.add_argument(
        "--date",
        type=str,
        default=None,
        help="Ngày báo cáo (YYYY-MM-DD). Mặc định: hôm qua"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Xem preview report mà không gửi Slack"
    )
    return parser.parse_args()


def run_pipeline(date: str = None, dry_run: bool = False):
    """
    Full pipeline:
      1. Lấy và xử lý data (processor.py → queries.py → db.py)
      2. Gửi lên Slack (slack_notifier.py)
    """
    print(f"\n🚀 Bắt đầu chạy pipeline" + (f" cho ngày {date}" if date else ""))
    print("─" * 50)

    # Bước 1: Build report
    print("⏳ [1/2] Đang lấy và xử lý data...")
    try:
        report = build_report(date)
        print(f"✅ Build report thành công — Trạng thái: {report.status}")
    except Exception as e:
        print(f"❌ Lỗi khi build report: {e}")
        sys.exit(1)

    # Bước 2: Gửi Slack
    print(f"⏳ [2/2] Đang gửi lên Slack{' (dry run)' if dry_run else ''}...")
    success = send_report(report, dry_run=dry_run)

    if success:
        print("\n🎉 Pipeline hoàn thành!")
    else:
        print("\n💥 Pipeline thất bại!")
        sys.exit(1)

    return report


if __name__ == "__main__":
    args = parse_args()
    run_pipeline(date=args.date, dry_run=args.dry_run)
