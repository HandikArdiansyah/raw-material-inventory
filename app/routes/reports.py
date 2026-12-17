from datetime import date
from decimal import Decimal

from flask import Blueprint, abort, render_template, request, send_file
from flask_login import current_user
from markupsafe import Markup

from app.extensions import db
from app.menu import ADM, MGR
from app.models import Category, Material
from app.services.export_service import build_xlsx
from app.services.report_service import REPORTS, Filters
from app.utils.decorators import roles_required
from app.utils.format import fmt_qty
from app.utils.timeutil import fmt_dt, now_wib
from ._crud import STOCK_BADGE, paginate_list, stock_badge

bp = Blueprint("reports", __name__, url_prefix="/reports")


def _date(name):
    try:
        return date.fromisoformat(request.args.get(name, ""))
    except ValueError:
        return None


def _filters():
    return Filters(d_from=_date("date_from"), d_to=_date("date_to"), material=request.args.get("material", type=int),
                   category=request.args.get("category", type=int), q=request.args.get("q", "").strip())


def _describe(f):
    parts = []
    if f.d_from or f.d_to:
        parts.append(f"Periode: {f.d_from.strftime('%d/%m/%Y') if f.d_from else 'awal'} s/d "
                     f"{f.d_to.strftime('%d/%m/%Y') if f.d_to else 'sekarang'}")
    if f.material and (m := db.session.get(Material, f.material)):
        parts.append(f"Material: {m.material_code}")
    if f.category and (c := db.session.get(Category, f.category)):
        parts.append(f"Kategori: {c.category_name}")
    if f.q:
        parts.append(f"Pencarian: {f.q}")
    return parts or ["Semua data"]


def _cell(value, rich=False):
    if rich and isinstance(value, str) and value in STOCK_BADGE:
        return stock_badge(value)
    if isinstance(value, Decimal):
        return fmt_qty(value)
    if hasattr(value, "strftime"):
        return fmt_dt(value)
    return "-" if value is None else value


@bp.route("/")
@roles_required(ADM, MGR)
def index():
    return render_template("reports/index.html", reports=REPORTS)


@bp.route("/<slug>")
@roles_required(ADM, MGR)
def show(slug):
    rep = REPORTS.get(slug) or abort(404)
    f = _filters()
    rows = rep["fetch"](f)
    info = _describe(f)
    args = {k: v for k, v in request.args.items() if k not in ("page", "export", "print") and v}
    if request.args.get("export") == "xlsx":
        meta = info + [f"Dicetak: {fmt_dt(now_wib())} oleh {current_user.full_name}"]
        return send_file(build_xlsx(rep["title"], meta, rep["cols"], rows), as_attachment=True,
                         download_name=f"laporan-{slug}-{now_wib():%Y%m%d}.xlsx",
                         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    if request.args.get("print"):
        return render_template("reports/print.html", rep=rep, rows=[[_cell(v) for v in r] for r in rows], info=info,
                               printed=f"{fmt_dt(now_wib())} oleh {current_user.full_name}", total=len(rows))
    pag = paginate_list(rows)
    return render_template("reports/show.html", rep=rep, slug=slug, pag=pag, args=args, info=info,
                           rows=[[_cell(v, rich=True) for v in r] for r in pag.items],
                           materials=Material.query.order_by(Material.material_code).all(),
                           categories=Category.query.order_by(Category.category_name).all(), f=request.args)
