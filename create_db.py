
import uuid
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(32), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    role = db.Column(db.String(20), default='user')


class Folder(db.Model):
    __tablename__ = 'folders'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(120), nullable=False)
    user_email = db.Column(db.String(120), nullable=False)
    parent_id = db.Column(db.String, db.ForeignKey('folders.id', ondelete='CASCADE'), nullable=True)

    def __repr__(self):
        return f'<Folder {self.name}>'


class File(db.Model):
    __tablename__ = 'files'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_email = db.Column(db.String(120), nullable=False)
    filename = db.Column(db.String(120), nullable=False)
    filesize = db.Column(db.Integer)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    folder_id = db.Column(db.String(36), db.ForeignKey('folders.id', ondelete='CASCADE'), nullable=True)

# def init_db(path="users.db"):
#     conn = sqlite3.connect(path)
#     cursor = conn.cursor()
#
#     cursor.execute("""
#     CREATE TABLE IF NOT EXISTS news (
#         id INTEGER PRIMARY KEY AUTOINCREMENT,
#         title STRING(300) NOT NULL,
#         text TEXT NOT NULL,
#         created_at DATETIME DEFAULT CURRENT_TIMESTAMP
#     )
#     """)
#
#     # cursor.execute("""
#     # INSERT INTO users (email, password, role) VALUES ("admin@mail.ru", "123123", "admin")""")
#
#     conn.commit()
#     conn.close()



if __name__ == "__main__":
    from flask import Flask
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
    db.init_app(app)

    with app.app_context():
        db.create_all()
        print("DB created")
