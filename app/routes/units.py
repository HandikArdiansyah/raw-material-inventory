from app.forms.master import UnitForm
from app.models import Unit
from ._master import make_master

bp = make_master("units", Unit, UnitForm, "Satuan Material", "Satuan", "unit_name",
                 [("Nama satuan", "unit_name"), ("Simbol", "unit_symbol")])
