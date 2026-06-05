# 🚀 Pet AI Platform: Run Guide (2026)

This guide provides the official instructions for launching the Pet AI Research Portal.

---

## 🏗️ Option A: Docker Execution (Recommended)
This is the most stable method as it ensures all system dependencies (OpenCV, PyTorch, PostgreSQL) are correctly configured.

### Prerequisites:
- Docker Desktop installed and running.

### Launch Commands:
1. Open a terminal in the project root.
2. Run the deployment command:
   ```bash
   docker-compose up --build -d
   ```
3. Access the portal at: **[http://localhost:5000](http://localhost:5000)**

---

## 🐍 Option B: Local Execution (Fast Research)
Use this method if you want to run the project directly on your system without Docker.

### Prerequisites:
- Python 3.11 or later.
- Virtual Environment (highly recommended).

### Launch Commands:
1. **Prepare Environment**:
   ```bash
   .\.venv\Scripts\activate
   ```
2. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
   *Note: If `psycopg2-binary` fails to install on Windows, the system will automatically fallback to SQLite.*
3. **Launch Server**:
   ```bash
   python app/app.py
   ```
4. Access the portal at: **[http://127.0.0.1:5000](http://127.0.0.1:5000)**

---

## 🎓 Quick Start Batch File
For Windows users, you can also use the integrated launch script:
- Double-click **`LAUNCH_RESEARCH_PORTAL.bat`** in the project root.

---

## 🛠️ Troubleshooting
- **Missing Models**: Ensure `model_cat.pt` and `model_dog.pt` are present in the `app/` directory.
- **Database Issues**: If the database fails to initialize, run `python app/db_repair.py`.
- **OpenCV Errors**: I have implemented an automatic fallback for systems without `cv2`. The core classification engine will still function using PIL.
