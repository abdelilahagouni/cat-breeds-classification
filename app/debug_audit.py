import sys
import os
sys.path.append(os.path.join(os.getcwd(), 'app'))
from app import app, db
from models import Prediction, ActivityLog, User

def audit_db():
    with app.app_context():
        print("--- DATABASE AUDIT ---")
        
        # 1. Check for recent errors in ActivityLog
        print("\n[RECENT ACTIVITY LOGS]")
        logs = ActivityLog.query.order_by(ActivityLog.timestamp.desc()).limit(10).all()
        for log in logs:
            print(f"[{log.timestamp}] {log.action}: {log.details[:50]}...")

        # 2. Check for bad outputs in Predictions
        print("\n[RECENT PREDICTIONS]")
        preds = Prediction.query.order_by(Prediction.timestamp.desc()).limit(5).all()
        for p in preds:
            print(f"[{p.timestamp}] Breed: {p.breed} | Conf: {p.confidence}% | User: {p.user_id}")

        # 3. Check for User Count
        print(f"\nTotal Users: {User.query.count()}")
        print(f"Total Predictions: {Prediction.query.count()}")

if __name__ == "__main__":
    audit_db()
