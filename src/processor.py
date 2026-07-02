"""
BƯỚC 3: Xử lý dữ liệu với pandas
====================================
Nhận raw DataFrame từ queries.py → tính toán thêm → trả về dict
chứa tất cả thông tin cần thiết để gửi Slack.

Đây là tầng "business logic": nơi bạn quyết định
- KPI nào quan trọng
- Ngưỡng nào là tốt / xấu
- Cần highlight gì trong report
"""

import pandas as pd
from dataclasses import dataclass, field
if __package__ is None or __package__ == "":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.queries import (
    get_daily_summary,
    get_driver_kpi,
    get_zone_performance,
    get_sla_breach_drivers,
)


# ── Ngưỡng KPI (dễ điều chỉnh khi business thay đổi) ────────────────────────
THRESHOLDS = {
    "completion_rate_good":  85.0,   # % — đạt nếu >= 85
    "completion_rate_warn":  75.0,   # % — cảnh báo nếu < 75
    "avg_rating_good":        4.5,
    "avg_rating_warn":        4.0,
    "sla_breach_max":           5,   # số chuyến breach tối đa chấp nhận
}


# ── Data class chứa kết quả xử lý ─────────────────────────────────────────────
@dataclass
class DailyReport:
    date: str
    # Summary
    total_trips: int = 0
    completed: int = 0
    cancelled: int = 0
    failed: int = 0
    completion_rate: float = 0.0
    total_revenue: float = 0.0
    avg_fare: float = 0.0
    avg_rating: float = 0.0
    sla_breaches: int = 0
    # Đánh giá tổng thể
    status: str = "✅ OK"           # ✅ OK / ⚠️ WARN / 🚨 ALERT
    highlights: list = field(default_factory=list)
    # Top performers
    top_drivers: list = field(default_factory=list)   # list[dict]
    # Zone data
    zone_stats: list = field(default_factory=list)    # list[dict]
    # SLA vi phạm
    sla_offenders: list = field(default_factory=list) # list[dict]


def _evaluate_status(report: DailyReport) -> DailyReport:
    """
    Đánh giá trạng thái tổng thể dựa trên các ngưỡng KPI.
    Thêm highlights để Slack message rõ ràng hơn.
    """
    issues = []
    warnings = []

    # Kiểm tra completion rate
    cr = report.completion_rate
    if cr < THRESHOLDS["completion_rate_warn"]:
        issues.append(f"Completion rate thấp nguy hiểm: {cr}%")
    elif cr < THRESHOLDS["completion_rate_good"]:
        warnings.append(f"Completion rate chưa đạt target: {cr}%")

    # Kiểm tra rating
    ar = report.avg_rating
    if ar and ar < THRESHOLDS["avg_rating_warn"]:
        issues.append(f"Rating trung bình thấp: {ar}/5.0")
    elif ar and ar < THRESHOLDS["avg_rating_good"]:
        warnings.append(f"Rating chưa tốt: {ar}/5.0")

    # Kiểm tra SLA
    if report.sla_breaches > THRESHOLDS["sla_breach_max"]:
        issues.append(f"SLA bị vi phạm {report.sla_breaches} lần!")

    # Xác định status
    if issues:
        report.status = "🚨 ALERT"
        report.highlights = issues
    elif warnings:
        report.status = "⚠️ WARNING"
        report.highlights = warnings
    else:
        report.status = "✅ OK"
        report.highlights = [
            f"Completion rate đạt {cr}% — vượt target",
            f"Rating trung bình {ar}/5.0 — tốt",
        ]

    return report


def build_report(date: str = None) -> DailyReport:
    """
    Hàm chính: lấy data từ tất cả queries → xử lý → trả về DailyReport.

    Đây là hàm mà main.py sẽ gọi.
    """
    from datetime import datetime, timedelta
    if date is None:
        date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    report = DailyReport(date=date)

    # ── 1. Daily summary ──────────────────────────────────────────────────────
    df_summary = get_daily_summary(date)

    if df_summary.empty:
        print(f"⚠️  Không có data cho ngày {date}")
        report.highlights = ["Không có dữ liệu cho ngày này"]
        report.status = "⚠️ WARNING"
        return report

    row = df_summary.iloc[0]
    report.total_trips    = int(row["total_trips"])
    report.completed      = int(row["completed"])
    report.cancelled      = int(row["cancelled"])
    report.failed         = int(row["failed"])
    report.completion_rate = float(row["completion_rate_pct"] or 0)
    report.total_revenue  = float(row["total_revenue"] or 0)
    report.avg_fare       = float(row["avg_fare"] or 0)
    report.avg_rating     = float(row["avg_rating"] or 0)
    report.sla_breaches   = int(row["sla_breaches"] or 0)

    # ── 2. Top drivers ────────────────────────────────────────────────────────
    df_drivers = get_driver_kpi(date, top_n=5)
    report.top_drivers = df_drivers.to_dict(orient="records")

    # ── 3. Zone stats ─────────────────────────────────────────────────────────
    df_zones = get_zone_performance(date)
    # Thêm cột emoji dựa trên completion rate
    def zone_emoji(rate):
        if pd.isna(rate): return "⬜"
        if rate >= 85:    return "🟢"
        if rate >= 75:    return "🟡"
        return "🔴"

    df_zones["emoji"] = df_zones["completion_rate"].apply(zone_emoji)
    report.zone_stats = df_zones.to_dict(orient="records")

    # ── 4. SLA offenders ──────────────────────────────────────────────────────
    df_sla = get_sla_breach_drivers(date)
    report.sla_offenders = df_sla.to_dict(orient="records")

    # ── 5. Đánh giá tổng thể ─────────────────────────────────────────────────
    report = _evaluate_status(report)

    return report


def format_vnd(amount: float) -> str:
    """Format số thành dạng đọc được: 1234567 → '1,234K VND'"""
    if amount is None:
        return "N/A"
    return f"{amount:,.0f}K VND"


if __name__ == "__main__":
    # Test nhanh
    report = build_report()
    print(f"\n📊 Báo cáo ngày {report.date}")
    print(f"   Trạng thái : {report.status}")
    print(f"   Tổng trips : {report.total_trips}")
    print(f"   Completed  : {report.completed} ({report.completion_rate}%)")
    print(f"   Revenue    : {format_vnd(report.total_revenue)}")
    print(f"   Avg rating : {report.avg_rating}/5.0")
    print(f"   SLA breach : {report.sla_breaches}")
    print(f"\n   Highlights:")
    for h in report.highlights:
        print(f"   • {h}")
