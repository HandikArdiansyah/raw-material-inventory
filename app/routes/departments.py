from app.forms.master import DepartmentForm
from app.models import Department
from ._master import make_master

bp = make_master("departments", Department, DepartmentForm, "Departemen", "Departemen", "department_name",
                 [("Nama departemen", "department_name")])
