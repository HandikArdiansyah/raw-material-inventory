from app.forms.master import CategoryForm
from app.models import Category
from ._master import make_master

bp = make_master("categories", Category, CategoryForm, "Kategori Material", "Kategori", "category_name",
                 [("Nama kategori", "category_name"), ("Deskripsi", "description")])
