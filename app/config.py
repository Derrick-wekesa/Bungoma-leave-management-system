import os
from datetime import timedelta

# Base directory of this file for building SQLite paths
basedir = os.path.abspath(os.path.dirname(__file__))


class Config:
    """Base configuration shared by all environments"""
    SECRET_KEY = os.environ.get('SECRET_KEY', 'default-secret-key')
    
    #Database
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    #JWT
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "default-jwt-key")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=6)   # token expires after 6 hours
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30) # refresh token validity

    #Mailings
    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
    MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "true").lower() == "true"
    MAIL_USE_SSL = os.environ.get("MAIL_USE_SSL", "false").lower() == "true"
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.environ.get("MAc IL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER", "no-reply@bungoma.go.ke")



class DevelopmentConfig(Config):
    """Development-specific configuration"""
    DEBUG = True
    # Prefer env var, otherwise default to SQLite file in the backend/app directory
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DEV_DATABASE_URL',
        f"sqlite:///{os.path.join(basedir, 'instance', 'leave_dev.sqlite')}"
    )


class TestingConfig(Config):
    """Testing-specific configuration"""
    TESTING = True
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'TEST_DATABASE_URL',
        'sqlite:///:memory:'
    )
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=5)


class ProductionConfig(Config):
    """Production-specific configuration"""
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL')


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}