import os
from datetime import timedelta

class Config:
    SECRET_KEY = os.getenv('FLASK_SECRET', 'change-me')
    SQLALCHEMY_DATABASE_URI = 'sqlite:///screentime.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MAX_CONTENT_LENGTH = 256 * 1024 * 1024  # 256MB
    UPLOAD_FOLDER = os.getenv('UPLOAD_FOLDER', 'uploads')
    PHOTO_FOLDER = os.path.join(UPLOAD_FOLDER, 'photos')
    VIDEO_FOLDER = os.path.join(UPLOAD_FOLDER, 'videos')
    ALLOWED_PHOTO_EXT = set((os.getenv('ALLOWED_EXT', 'png,jpg,jpeg')).split(','))
    ALLOWED_VIDEO_EXT = {'mp4', 'mov', 'webm'}
    REMEMBER_COOKIE_DURATION = timedelta(days=30)
