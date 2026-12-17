from decimal import Decimal

from wtforms import DecimalField, PasswordField, SelectField, StringField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange, Optional, Regexp

from app.models import Category, Department, Material, Supplier, Unit, User
from ._base import UniqueForm, lower, max_2_decimals, simple_email, strip, upper


class CategoryForm(UniqueForm):
    _model, _unique = Category, ("category_name",)
    category_name = StringField("Nama kategori", filters=[strip], validators=[DataRequired(), Length(max=100)])
    description = TextAreaField("Deskripsi", filters=[strip], validators=[Optional()])


class UnitForm(UniqueForm):
    _model, _unique = Unit, ("unit_name", "unit_symbol")
    unit_name = StringField("Nama satuan", filters=[strip], validators=[DataRequired(), Length(max=30)])
    unit_symbol = StringField("Simbol", filters=[strip], validators=[DataRequired(), Length(max=15)])


class DepartmentForm(UniqueForm):
    _model, _unique = Department, ("department_name",)
    department_name = StringField("Nama departemen", filters=[strip], validators=[DataRequired(), Length(max=100)])


class SupplierForm(UniqueForm):
    _model, _unique = Supplier, ("supplier_code",)
    supplier_code = StringField("Kode supplier", filters=[upper], validators=[DataRequired(), Length(max=30)])
    supplier_name = StringField("Nama supplier", filters=[strip], validators=[DataRequired(), Length(max=150)])
    address = TextAreaField("Alamat", filters=[strip], validators=[Optional()])
    phone = StringField("Telepon", filters=[strip], validators=[Optional(), Length(max=30)])
    email = StringField("Email", filters=[lower], validators=[Optional(), simple_email, Length(max=100)])


class MaterialForm(UniqueForm):
    _model, _unique = Material, ("material_code",)
    material_code = StringField("Kode material", filters=[upper], validators=[DataRequired(), Length(max=30)])
    material_name = StringField("Nama material", filters=[strip], validators=[DataRequired(), Length(max=150)])
    category_id = SelectField("Kategori", coerce=int, validators=[DataRequired()])
    unit_id = SelectField("Satuan", coerce=int, validators=[DataRequired()])
    minimum_stock = DecimalField("Stok minimum", places=2, default=Decimal("0"), validators=[
        DataRequired(message="Isi 0 jika tidak ada batas."), NumberRange(min=0, max=9999999999999.99), max_2_decimals])
    description = TextAreaField("Deskripsi", filters=[strip], validators=[Optional()])


class UserForm(UniqueForm):
    _model, _unique = User, ("username", "email")
    full_name = StringField("Nama lengkap", filters=[strip], validators=[DataRequired(), Length(max=100)])
    username = StringField("Username", filters=[strip], validators=[
        DataRequired(), Length(max=50), Regexp(r"^[A-Za-z0-9_.-]+$", message="Hanya huruf, angka, titik, garis bawah, dan strip.")])
    email = StringField("Email", filters=[lower], validators=[DataRequired(), simple_email, Length(max=100)])
    role_id = SelectField("Role", coerce=int, validators=[DataRequired()])
    password = PasswordField("Password", description="Minimal 8 karakter. Saat mengubah pengguna, kosongkan jika tidak diganti.")

    def validate_password(self, field):
        from wtforms.validators import ValidationError
        if not field.data and self.obj_id is None:
            raise ValidationError("Password wajib diisi.")
        if field.data and len(field.data) < 8:
            raise ValidationError("Password minimal 8 karakter.")


class ProfileForm(UniqueForm):
    _model, _unique = User, ("email",)
    full_name = StringField("Nama lengkap", filters=[strip], validators=[DataRequired(), Length(max=100)])
    email = StringField("Email", filters=[lower], validators=[DataRequired(), simple_email, Length(max=100)])
