from app.extensions import db

BigPK = db.BigInteger().with_variant(db.Integer, "sqlite")  # autoincrement juga di SQLite (untuk test)
MYSQL = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}


def targs(*items):
    return (*items, MYSQL)


def fk(target):
    return db.ForeignKey(target, ondelete="RESTRICT")
