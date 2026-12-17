from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField
from wtforms.validators import DataRequired, EqualTo, Length


class LoginForm(FlaskForm):
    identifier = StringField("Username atau email", validators=[DataRequired(), Length(max=100)])
    password = PasswordField("Password", validators=[DataRequired()])


class ChangePasswordForm(FlaskForm):
    current_password = PasswordField("Password saat ini", validators=[DataRequired()])
    new_password = PasswordField("Password baru", validators=[
        DataRequired(), Length(min=8, message="Password minimal 8 karakter.")])
    confirm_password = PasswordField("Ulangi password baru", validators=[
        DataRequired(), EqualTo("new_password", message="Konfirmasi password tidak sama.")])
