from datetime import datetime
from zoneinfo import ZoneInfo

WIB = ZoneInfo("Asia/Jakarta")


def now_wib():
    """Waktu WIB tanpa tzinfo (disimpan sebagai DATETIME)."""
    return datetime.now(WIB).replace(tzinfo=None)


def fmt_dt(value):
    return value.strftime("%d/%m/%Y %H:%M") if value else "-"
