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

    # Объектные связи для алхимии
    folders = db.relationship('Folder', backref='user', lazy=True)
    files = db.relationship('File', backref='user', lazy=True)


class Folder(db.Model):
    __tablename__ = 'folders'
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(120), nullable=False)

    # ИСПРАВЛЕНО: Связь через user_id вместо email
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)

    parent_id = db.Column(db.String(36), db.ForeignKey('folders.id', ondelete='CASCADE'), nullable=True)

    # Объектные связи
    files = db.relationship('File', backref='folder', lazy=True)
    subfolders = db.relationship('Folder', backref=db.backref('parent', remote_side=[id]))

    def __repr__(self):
        return f'<Folder {self.name}>'


class File(db.Model):
    __tablename__ = 'files'
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    filename = db.Column(db.String(120), nullable=False)
    filesize = db.Column(db.Integer)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

    # ИСПРАВЛЕНО: Связь через user_id (теперь стрелка к юзеру появится)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)

    folder_id = db.Column(db.String(36), db.ForeignKey('folders.id', ondelete='CASCADE'), nullable=True)
