from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime, date

db = SQLAlchemy()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    name = db.Column(db.String(80), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    submissions = db.relationship('Submission', backref='user', lazy=True)

class Setting(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(64), unique=True, nullable=False)
    value = db.Column(db.Text, nullable=False)

class Submission(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    date = db.Column(db.Date, default=datetime.utcnow().date, nullable=False)    # the day the entry represents
    minutes = db.Column(db.Integer, nullable=False)                              # total minutes of screen time
    photo_path = db.Column(db.String(255))                                       # may be NULL for backfills
    video_path = db.Column(db.String(255))
    essay = db.Column(db.Text)
    category = db.Column(db.String(16))      # <5, 5-6, 6-8, >8
    feedback = db.Column(db.Text)            # random message assigned at submit time
    is_delayed = db.Column(db.Boolean, default=False)  # user submitted for a past day
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint('user_id', 'date', name='uq_user_date'),
    )

class WeeklyNote(db.Model):
    """Optional admin feedback per user per week."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    week_start = db.Column(db.Date, nullable=False)  # Monday (or chosen start)
    note = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint('user_id', 'week_start', name='uq_weeklynote_user_week'),
    )
