"""CSV and PDF reports built from the same report dataset."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AwsAccount, Finding, Recommendation
from app.services import analytics, forecast


def build_report_data(db: Session, account: AwsAccount) -> dict[str, Any]:
    summary = analytics.spend_summary(db, account)
    savings = analytics.savings_stats(db, account.id)
    projection = forecast.forecast_account(db, account.id)
    findings = db.scalars(
        select(Finding)
        .where(Finding.account_id == account.id)
        .order_by(Finding.monthly_waste.desc())
    ).all()

    rows: list[dict[str, Any]] = []
    for finding in findings:
        rec = db.scalar(select(Recommendation).where(Recommendation.finding_id == finding.id))
        resource = finding.resource
        rows.append(
            {
                "resource_id": resource.resource_id if resource else "",
                "resource_type": resource.resource_type if resource else "",
                "name": resource.name if resource else "",
                "region": resource.region if resource else "",
                "rule": finding.rule_id,
                "severity": finding.severity,
                "action": rec.action_type if rec else "",
                "monthly_waste": float(finding.monthly_waste or 0),
                "monthly_savings": float(rec.estimated_monthly_savings or 0) if rec else 0.0,
                "annual_savings": float(rec.estimated_annual_savings or 0) if rec else 0.0,
                "status": rec.status if rec else finding.status,
                "ai_provider": rec.ai_provider if rec else "",
            }
        )

    return {
        "account": {
            "name": account.name,
            "account_id": account.aws_account_id,
            "region": account.region,
            "connection_type": account.connection_type,
            "is_demo": account.is_demo,
            "last_scanned_at": account.last_scanned_at.isoformat() if account.last_scanned_at else None,
        },
        "summary": summary,
        "savings": savings,
        "findings": rows,
        "forecast": projection,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def to_csv(data: dict[str, Any]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["AI Cloud Cost Intelligence - Optimization Report"])
    writer.writerow(["Account", data["account"]["name"], "Account ID", data["account"]["account_id"]])
    writer.writerow(["Generated", data["generated_at"]])
    writer.writerow([])
    writer.writerow(["Metric", "Value"])
    summary = data["summary"]
    writer.writerow(["Month to date (USD)", summary["month_to_date"]])
    writer.writerow(["Previous month (USD)", summary["previous_month"]])
    writer.writerow(["Change (%)", summary["change_percent"]])
    writer.writerow(["Identified monthly waste (USD)", summary["identified_monthly_waste"]])
    writer.writerow(["Realized monthly savings (USD)", data["savings"]["realized_monthly_savings"]])
    writer.writerow(["Forecast 12-month total (USD)", data["forecast"]["annual_total"]])
    writer.writerow([])
    writer.writerow(
        [
            "resource_id", "resource_type", "name", "region", "rule", "severity",
            "action", "monthly_waste_usd", "monthly_savings_usd", "annual_savings_usd",
            "status", "ai_provider",
        ]
    )
    for row in data["findings"]:
        writer.writerow(
            [
                row["resource_id"], row["resource_type"], row["name"], row["region"], row["rule"],
                row["severity"], row["action"], row["monthly_waste"], row["monthly_savings"],
                row["annual_savings"], row["status"], row["ai_provider"],
            ]
        )
    writer.writerow([])
    writer.writerow(["Forecast month", "Forecast USD", "Lower", "Upper"])
    for item in data["forecast"]["forecast"]:
        writer.writerow([item["month"], item["forecast"], item["lower"], item["upper"]])
    return buffer.getvalue().encode("utf-8")


def to_pdf(data: dict[str, Any]) -> bytes:
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="Cloud Cost Optimization Report",
        author="AI Cloud Cost Intelligence Platform",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("ReportTitle", parent=styles["Title"], fontSize=18, spaceAfter=4)
    subtitle = ParagraphStyle("Subtitle", parent=styles["Normal"], textColor=colors.HexColor("#475569"))
    heading = ParagraphStyle("Heading2", parent=styles["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=4)
    small = ParagraphStyle("Small", parent=styles["Normal"], fontSize=7.5, leading=9)

    account = data["account"]
    summary = data["summary"]
    savings = data["savings"]

    story: list[Any] = [
        Paragraph("Cloud Cost Optimization Report", title_style),
        Paragraph(
            f"{account['name']} &middot; account {account['account_id'] or 'n/a'} &middot; "
            f"{account['region']} &middot; {'demo data' if account['is_demo'] else 'live data'}",
            subtitle,
        ),
        Paragraph(f"Generated {data['generated_at'][:19].replace('T', ' ')} UTC", subtitle),
        Spacer(1, 8),
        Paragraph("Summary", heading),
    ]

    kpi_rows = [
        ["Month to date", "Previous month", "Change", "Monthly waste", "Realized savings"],
        [
            f"${summary['month_to_date']:,.2f}",
            f"${summary['previous_month']:,.2f}",
            f"{summary['change_percent']:.1f}%",
            f"${summary['identified_monthly_waste']:,.2f}",
            f"${savings['realized_monthly_savings']:,.2f}",
        ],
    ]
    kpi = Table(kpi_rows, colWidths=[34 * mm] * 5)
    kpi.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2ff")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#3730a3")),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5f5")),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story += [kpi, Paragraph("Findings", heading)]

    header = ["Resource", "Rule", "Action", "Monthly", "Annual", "Status"]
    table_rows: list[list[Any]] = [header]
    for row in data["findings"][:24]:
        table_rows.append(
            [
                Paragraph(f"{row['name']}<br/><font size=6 color='#64748b'>{row['resource_id']}</font>", small),
                Paragraph(row["rule"], small),
                Paragraph(row["action"], small),
                f"${row['monthly_savings']:,.2f}",
                f"${row['annual_savings']:,.2f}",
                Paragraph(row["status"], small),
            ]
        )
    if len(table_rows) == 1:
        table_rows.append(["No findings recorded", "", "", "", "", ""])

    findings_table = Table(
        table_rows,
        colWidths=[58 * mm, 34 * mm, 34 * mm, 21 * mm, 22 * mm, 22 * mm],
        repeatRows=1,
    )
    findings_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("ALIGN", (3, 1), (4, -1), "RIGHT"),
            ]
        )
    )
    story += [findings_table, Paragraph("Forecast", heading)]

    projection = data["forecast"]
    story.append(
        Paragraph(
            f"Model {projection['model']}, trend {projection['trend']}, "
            f"12-month total ${projection['annual_total']:,.2f}, "
            f"average ${projection['monthly_average']:,.2f} per month.",
            small,
        )
    )
    forecast_rows = [["Month", "Forecast", "Lower", "Upper"]]
    for item in projection["forecast"]:
        forecast_rows.append(
            [item["month"], f"${item['forecast']:,.2f}", f"${item['lower']:,.2f}", f"${item['upper']:,.2f}"]
        )
    forecast_table = Table(forecast_rows, colWidths=[40 * mm] * 4)
    forecast_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2ff")),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ]
        )
    )
    story += [Spacer(1, 4), forecast_table, Spacer(1, 8)]
    story.append(
        Paragraph(
            "All savings are estimates from a static price table. Every action requires "
            "administrator approval, and destructive actions keep a snapshot.",
            small,
        )
    )
    document.build(story)
    return buffer.getvalue()
