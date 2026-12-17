from decimal import Decimal

from flask_wtf import FlaskForm
from sqlalchemy import func
from wtforms.validators import Regexp, ValidationError


def max_2_decimals(form, field):
    if field.data is not None and Decimal(field.data).as_tuple().exponent < -2:
        raise ValidationError("Maksimal 2 digit desimal.")


def strip(value):
    return value.strip() if isinstance(value, str) else value


def upper(value):
    return value.strip().upper() if isinstance(value, str) else value


def lower(value):
    return value.strip().lower() if isinstance(value, str) else value


class UniqueForm(FlaskForm):
    """Form dengan pemeriksaan duplikat (tak peka huruf besar/kecil), mengecualikan data yang sedang diubah."""
    _model = None
    _unique = ()

    def __init__(self, *args, obj_id=None, **kwargs):
        self.obj_id = obj_id
        super().__init__(*args, **kwargs)

    def validate(self, extra_validators=None):
        ok = super().validate(extra_validators)
        for name in self._unique:
            field = getattr(self, name)
            if field.errors or not field.data:
                continue
            q = self._model.query.filter(func.lower(getattr(self._model, name)) == str(field.data).lower())
            if self.obj_id:
                q = q.filter(self._model.id != self.obj_id)
            if q.first():
                field.errors.append(f"{field.label.text} sudah digunakan.")
                ok = False
        return ok


# Validasi email sederhana (tidak menolak domain internal seperti .local milik akun seed)
simple_email = Regexp(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", message="Format email tidak valid.")


def not_future(form, field):
    from app.utils.timeutil import now_wib
    if field.data and field.data > now_wib():
        raise ValidationError("Tanggal tidak boleh di masa depan.")
