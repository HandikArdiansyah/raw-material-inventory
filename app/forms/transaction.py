from flask_wtf import FlaskForm
from wtforms import DateTimeLocalField, SelectField, StringField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional

from app.utils.timeutil import now_wib
from ._base import not_future, strip

DT = ["%Y-%m-%dT%H:%M"]


def _int_or_0(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


class ReceiptForm(FlaskForm):
    receipt_date = DateTimeLocalField("Tanggal penerimaan", format=DT, default=now_wib,
                                      validators=[DataRequired(message="Tanggal wajib diisi."), not_future])
    supplier_id = SelectField("Supplier", coerce=_int_or_0, validate_choice=False)
    reference_number = StringField("No. dokumen referensi", filters=[strip], validators=[Optional(), Length(max=100)])
    notes = TextAreaField("Catatan", filters=[strip], validators=[Optional()])


class IssueForm(FlaskForm):
    issue_date = DateTimeLocalField("Tanggal pengeluaran", format=DT, default=now_wib,
                                    validators=[DataRequired(message="Tanggal wajib diisi."), not_future])
    department_id = SelectField("Departemen tujuan", coerce=_int_or_0, validate_choice=False)
    purpose = StringField("Tujuan penggunaan", description="Opsional, misalnya nomor order produksi.",
                          filters=[strip], validators=[Optional(), Length(max=150)])
    notes = TextAreaField("Catatan", filters=[strip], validators=[Optional()])
