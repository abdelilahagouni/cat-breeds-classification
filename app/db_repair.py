import sqlite3
import os

db_paths = [
    'app/instance/pet_ai.db',
    'app/pet_ai.db',
    'instance/pet_ai.db',
    'pet_ai.db'
]

def repair():
    for db_path in db_paths:
        if not os.path.exists(db_path):
            print(f"Skipping {db_path} (not found).")
            continue
            
        print(f"Repairing {db_path}...")
        try:
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            # Check if table exists
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='predictions'")
            if not cursor.fetchone():
                print(f"Table 'predictions' does not exist in {db_path}.")
                conn.close()
                continue
                
            # Check columns
            cursor.execute("PRAGMA table_info(predictions)")
            columns = [col[1] for col in cursor.fetchall()]
            
            if 'feature_vector' not in columns:
                print(f"Adding feature_vector column to {db_path}...")
                cursor.execute("ALTER TABLE predictions ADD COLUMN feature_vector TEXT")
                conn.commit()
                print("Success.")
            else:
                print("Already exists.")
                
            conn.close()
        except Exception as e:
            print(f"Error repairing {db_path}: {e}")

if __name__ == "__main__":
    repair()
