from datetime import datetime
from decimal import Decimal
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


def build_xlsx(title, info_lines, cols, rows):
    """Workbook laporan: angka tetap numerik, tanggal tetap tipe tanggal."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Laporan"
    ws.append([title])
    ws["A1"].font = Font(bold=True, size=13)
    for line in info_lines:
        ws.append([line])
    ws.append([])
    header_row = ws.max_row + 1
    ws.append([name for name, _ in cols])
    for cell in ws[header_row]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="343A40")
        cell.alignment = Alignment(horizontal="center", vertical="center")
    widths = [len(name) + 2 for name, _ in cols]
    for row in rows:
        ws.append([float(v) if isinstance(v, Decimal) else ("-" if v is None else v) for v in row])
        for i, v in enumerate(row):
            cell = ws.cell(row=ws.max_row, column=i + 1)
            if isinstance(v, Decimal):
                cell.number_format = "#,##0.00"
            elif isinstance(v, datetime):
                cell.number_format = "DD/MM/YYYY HH:mm"
            widths[i] = min(max(widths[i], len(v.strftime("%d/%m/%Y %H:%M") if isinstance(v, datetime) else str(v)) + 2), 60)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = ws.cell(row=header_row + 1, column=1)
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf
