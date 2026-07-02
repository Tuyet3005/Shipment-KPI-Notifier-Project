"""
BƯỚC 4: Gửi report lên Slack
==============================
Dùng Slack Webhook (đơn giản, không cần bot token).

Cách lấy Webhook URL:
  1. Vào https://api.slack.com/apps → Create New App
  2. Chọn "Incoming Webhooks" → Activate
  3. Add New Webhook to Workspace → chọn channel
  4. Copy URL dán vào SLACK_WEBHOOK_URL bên dưới

Format dùng Slack Block Kit — cách Grab/các công ty dùng thực tế.
Block Kit cho phép tạo message đẹp với sections, dividers, tables.
"""

import json
import os
import sys
from pathlib import Path
import urllib.request

if __package__ is None or __package__ == "":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


from src.processor import DailyReport, format_vnd

# ── Config ────────────────────────────────────────────────────────────────────
# Thực tế nên để trong biến môi trường, không hardcode vào code
SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL")

if not SLACK_WEBHOOK_URL:
    raise ValueError("SLACK_WEBHOOK_URL is not set.")


# ── Format Slack Blocks ───────────────────────────────────────────────────────
def _build_blocks(report: DailyReport) -> list:
    """
    Build danh sách Slack Block Kit blocks.

    Block Kit có nhiều loại:
    - header  : tiêu đề lớn
    - section : nội dung chính (hỗ trợ markdown)
    - divider : đường kẻ ngang
    - context : text nhỏ ở cuối
    """

    tier_emoji = {"Gold": "🥇", "Silver": "🥈", "Bronze": "🥉"}

    blocks = [
        # ── Header ──────────────────────────────────────────────────────────
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": f"📊 Daily KPI Report — {report.date}",
                "emoji": True
            }
        },

        # ── Status tổng quan ────────────────────────────────────────────────
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": (
                    f"*Trạng thái:* {report.status}\n"
                    + "\n".join(f"> {h}" for h in report.highlights)
                )
            }
        },

        {"type": "divider"},

        # ── Metrics chính (2 cột) ────────────────────────────────────────────
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": "*📈 Tổng quan ngày*"},
        },
        {
            "type": "section",
            "fields": [
                {
                    "type": "mrkdwn",
                    "text": (
                        f"*Tổng chuyến*\n{report.total_trips:,} trips\n"
                        f"✅ {report.completed} hoàn thành\n"
                        f"❌ {report.cancelled} huỷ  |  ⛔ {report.failed} lỗi"
                    )
                },
                {
                    "type": "mrkdwn",
                    "text": (
                        f"*Doanh thu*\n{format_vnd(report.total_revenue)}\n"
                        f"Avg fare: {format_vnd(report.avg_fare)}/trip\n"
                        f"Completion: *{report.completion_rate}%*"
                    )
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Rating trung bình*\n⭐ {report.avg_rating}/5.0"
                },
                {
                    "type": "mrkdwn",
                    "text": f"*SLA Breaches*\n🔔 {report.sla_breaches} vi phạm"
                },
            ]
        },

        {"type": "divider"},

        # ── Top 5 Drivers ────────────────────────────────────────────────────
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": "*🏆 Top 5 Drivers hôm nay*"}
        },
    ]

    # Build bảng top drivers dưới dạng text
    if report.top_drivers:
        driver_lines = []
        for i, d in enumerate(report.top_drivers[:5], 1):
            t_emoji = tier_emoji.get(d.get("tier", ""), "")
            driver_lines.append(
                f"`#{i}` {t_emoji} *{d['driver_name']}* "
                f"({d['zone_name']}) — "
                f"{d['completed_trips']} trips | "
                f"{format_vnd(d['revenue'])} | "
                f"⭐{d['avg_rating']}"
            )
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "\n".join(driver_lines)
            }
        })
    else:
        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": "_Không có dữ liệu_"}
        })

    blocks.append({"type": "divider"})

    # ── Zone Performance ─────────────────────────────────────────────────────
    blocks.append({
        "type": "section",
        "text": {"type": "mrkdwn", "text": "*🗺️ Hiệu suất theo khu vực*"}
    })

    if report.zone_stats:
        zone_lines = []
        for z in report.zone_stats:
            if z.get("total_trips", 0):
                zone_lines.append(
                    f"{z['emoji']} *{z['zone_name']}* ({z['city']}) — "
                    f"{z['total_trips']} trips | "
                    f"{z['completion_rate']}% | "
                    f"{format_vnd(z['revenue'])}"
                )
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "\n".join(zone_lines) if zone_lines else "_Không có dữ liệu_"
            }
        })

    # ── SLA Offenders ────────────────────────────────────────────────────────
    if report.sla_offenders:
        blocks += [
            {"type": "divider"},
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "*🚨 Tài xế vi phạm SLA nhiều*"
                }
            },
        ]
        offender_lines = []
        for o in report.sla_offenders[:5]:
            offender_lines.append(
                f"⚠️ *{o['name']}* ({o['zone_name']}) — "
                f"{o['sla_breaches']}/{o['total_trips']} trips "
                f"({o['sla_breach_rate_pct']}% breach rate)"
            )
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "\n".join(offender_lines)
            }
        })

    # ── Footer ───────────────────────────────────────────────────────────────
    blocks += [
        {"type": "divider"},
        {
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": "🤖 Grab KPI Bot • Tự động gửi lúc 07:00 hằng ngày • Data từ grab.db"
                }
            ]
        }
    ]

    return blocks


def send_report(report: DailyReport, dry_run: bool = False) -> bool:
    """
    Gửi DailyReport lên Slack.

    Args:
        report  : object DailyReport từ processor.py
        dry_run : nếu True thì chỉ in ra console, không gửi thật

    Returns:
        True nếu gửi thành công
    """
    blocks = _build_blocks(report)
    payload = {"blocks": blocks}

    if dry_run:
        print("\n" + "=" * 60)
        print("DRY RUN — Nội dung sẽ gửi lên Slack:")
        print("=" * 60)
        # In dạng dễ đọc
        for block in blocks:
            if block["type"] == "header":
                print(f"\n{'='*50}")
                print(f"  {block['text']['text']}")
                print(f"{'='*50}")
            elif block["type"] == "section":
                if "text" in block:
                    # Bỏ markdown syntax để dễ đọc hơn khi in console
                    text = block["text"]["text"]
                    text = text.replace("*", "").replace("`", "")
                    print(text)
                if "fields" in block:
                    for f in block["fields"]:
                        text = f["text"].replace("*", "").replace("`", "")
                        print(f"  {text}")
            elif block["type"] == "divider":
                print("-" * 40)
            elif block["type"] == "context":
                for el in block["elements"]:
                    print(f"\n  [{el['text']}]")
        print("=" * 60)
        return True

    # Gửi thật qua HTTP POST
    if "YOUR/WEBHOOK/URL" in SLACK_WEBHOOK_URL:
        print("⚠️  Chưa cấu hình SLACK_WEBHOOK_URL!")
        print("   Dùng dry_run=True để xem preview, hoặc set env variable:")
        print("   export SLACK_WEBHOOK_URL='https://hooks.slack.com/...'")
        return False

    try:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            SLACK_WEBHOOK_URL,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status == 200:
                print(f"✅ Đã gửi report ngày {report.date} lên Slack!")
                return True
            else:
                print(f"❌ Slack trả về status: {resp.status}")
                return False
    except Exception as e:
        print(f"❌ Lỗi khi gửi Slack: {e}")
        return False


if __name__ == "__main__":
    # Test với dry_run để xem preview không cần Slack thật
    from src.processor import build_report
    report = build_report()
    send_report(report, dry_run=True)
