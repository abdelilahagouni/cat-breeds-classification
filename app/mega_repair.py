import sqlite3
import os

def mega_repair():
    root = 'c:/Users/abdel/OneDrive/Desktop/cat-breeds-classification-website-main'
    db_files = []
    for dirpath, _, filenames in os.walk(root):
        for f in filenames:
            if f.endswith('.db'):
                db_files.append(os.path.join(dirpath, f))
    
    print(f"Found {len(db_files)} database files: {db_files}")
    
    for db_path in db_files:
        print(f"--- Processing {db_path} ---")
        try:
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            # Get tables
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [t[0] for t in cursor.fetchall()]
            if 'predictions' not in tables:
                print(f"Table 'predictions' missing. Tables found: {tables}")
                conn.close()
                continue
            
            # Check column
            cursor.execute("PRAGMA table_info(predictions)")
            cols = [c[1] for c in cursor.fetchall()]
            if 'feature_vector' not in cols:
                print("Adding feature_vector...")
                cursor.execute("ALTER TABLE predictions ADD COLUMN feature_vector TEXT")
                conn.commit()
                print("Success.")
            else:
                print("Column already exists.")
            
            conn.close()
        except Exception as e:
            print(f"Error processing {db_path}: {e}")

if __name__ == "__main__":
    mega_repair()
