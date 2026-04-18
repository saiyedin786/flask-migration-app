import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')

    # ON-PREM: SQLite file on local disk
    # AWS MIGRATION TARGET: Replace with RDS connection string
    #   DATABASE_URL=postgresql://user:pass@rds-endpoint:5432/mydb
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', 'sqlite:///app.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # ON-PREM: Local uploads folder on same server
    # AWS MIGRATION TARGET: Replace with S3 bucket uploads
    #   UPLOAD_FOLDER=s3://your-bucket-name/uploads
    UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER', 'uploads')

    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB
    ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'csv', 'docx', 'xlsx'}
