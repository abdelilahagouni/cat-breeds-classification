from app import app
from models import db
from sqlalchemy import text
import sys

def migrate():
    with app.app_context():
        try:
            db.session.execute(text("ALTER TABLE predictions ADD COLUMN feature_vector TEXT"))
            db.session.commit()
            print("Successfully added feature_vector column to predictions table.")
        except Exception as e:
            print(f"Migration skipped or already done: {e}")

if __name__ == "__main__":
    migrate()
