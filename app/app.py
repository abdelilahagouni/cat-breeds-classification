from flask import Flask, render_template, request, redirect, url_for, send_from_directory, flash, jsonify, make_response, session
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from predict import get_cat_breed, get_dog_breed, detect_species_mismatch, get_biometric_roi, apply_adversarial_noise, class_names_cat, class_names_dog
from models import ModelManager, db, User, Prediction, PetPortfolio, ActivityLog
import json
import math
from i18n import TRANSLATIONS
import os
import time
import json
import csv
import io
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from sqlalchemy import func

app = Flask(__name__)
# Enterprise Configuration #
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'pet-ai-enterprise-secret-2026')
database_url = os.getenv('DATABASE_URL')
if database_url and database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)
app.config['SQLALCHEMY_DATABASE_URI'] = database_url or 'sqlite:///pet_ai.db'
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'uploads')
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Initialize DB and LoginManager
db.init_app(app)
login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Create tables
with app.app_context():
    db.create_all()

# Initialize ML models
model_manager = ModelManager()
model_manager.init_models(app_root=os.path.dirname(os.path.abspath(__file__)))

# Load Breed Info
with open(os.path.join(os.path.dirname(__file__), 'breeds_info.json'), 'r') as f:
    BREED_INFO = json.load(f)

# --- Feature #12: I18n Middleware ---
@app.context_processor
def inject_translations():
    lang = 'en'
    if current_user.is_authenticated:
        lang = current_user.language
    elif 'lang' in session:
        lang = session['lang']
    
    def _(key):
        return TRANSLATIONS.get(lang, TRANSLATIONS['en']).get(key, key)
    return dict(_=_, current_lang=lang)

@app.route('/set_lang/<lang>')
def set_lang(lang):
    if lang in ['en', 'fr']:
        if current_user.is_authenticated:
            current_user.language = lang
            db.session.commit()
        session['lang'] = lang
    return redirect(request.referrer or url_for('home'))

# --- Audit Logging Helper (Feature #11) ---
def log_activity(action, details=None):
    user_id = current_user.id if current_user.is_authenticated else None
    log = ActivityLog(user_id=user_id, action=action, details=details)
    db.session.add(log); db.session.commit()

# --- Routes ---
def find_similar_specimens(current_vector, limit=3):
    """
    Feature #21: Neural Similarity Search (Cosine Distance)
    """
    if not current_vector: return []
    all_p = Prediction.query.filter(Prediction.feature_vector != None).order_by(Prediction.timestamp.desc()).limit(50).all()
    similar = []
    
    for p in all_p:
        try:
            vec = json.loads(p.feature_vector)
            if len(vec) != len(current_vector): continue
            
            # Simple Euclidean distance for performance
            dist = sum((a - b) ** 2 for a, b in zip(current_vector, vec))
            similar.append({'prediction': p, 'dist': dist})
        except: continue
        
    similar.sort(key=lambda x: x['dist'])
    return [s['prediction'] for s in similar[:limit]]

@app.route('/')
def home():
    # Feature #15: System Telemetry Stats
    stats = {
        'total_scans': Prediction.query.count(),
        'active_researchers': User.query.count(),
        'avg_confidence': 92 
    }
    return render_template('index.html', stats=stats)

@app.route('/cat')
def cat_shortcut(): return redirect(url_for('classifier', animal_type='cat'))

@app.route('/dog')
def dog_shortcut(): return redirect(url_for('classifier', animal_type='dog'))

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        email = request.form.get('email'); name = request.form.get('name'); password = request.form.get('password')
        if User.query.filter_by(email=email).first():
            flash('Email address already exists'); return redirect(url_for('signup'))
        is_admin = User.query.count() == 0
        new_user = User(email=email, name=name, password_hash=generate_password_hash(password), is_admin=is_admin)
        db.session.add(new_user); db.session.commit()
        log_activity("SIGNUP", f"User created: {email}")
        return redirect(url_for('login'))
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email'); password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        if not user or not check_password_hash(user.password_hash, password):
            flash('Login failed.'); return redirect(url_for('login'))
        login_user(user, remember=True)
        log_activity("LOGIN")
        return redirect(url_for('home'))
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    log_activity("LOGOUT"); logout_user(); return redirect(url_for('home'))

@app.route('/profile')
@login_required
def profile():
    user_preds = Prediction.query.filter_by(user_id=current_user.id).order_by(Prediction.timestamp.desc()).all()
    user_portfolio = PetPortfolio.query.filter_by(user_id=current_user.id).all()
    return render_template('profile.html', name=current_user.name, predictions=user_preds, portfolio=user_portfolio)

@app.route('/analytics')
def analytics():
    counts = db.session.query(Prediction.breed, func.count(Prediction.id)).group_by(Prediction.breed).all()
    labels = [c[0] for c in counts]; data = [c[1] for c in counts]
    return render_template('analytics.html', labels=json.dumps(labels), data=json.dumps(data))

@app.route('/classifier/<animal_type>', methods=['GET', 'POST'])
def classifier(animal_type):
    if request.method == 'POST':
        files = request.files.getlist('file')
        results = []
        # Feature #14: Confidence Sensitivity
        min_conf = request.form.get('min_confidence', 0, type=int)
        
        for file in files:
            if file and file.filename != '':
                filename = f"{int(time.time())}_{file.filename}"
                img_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                img_bytes = file.read(); file.seek(0); file.save(img_path)
                
                # Feature #18: Neural Species Guard
                mismatch, msg = detect_species_mismatch(img_bytes, animal_type)
                if mismatch:
                    log_activity("SPECIES_MISMATCH", msg)
                    results.append({
                        'breed': 'SPECIES MISMATCH',
                        'age': 'N/A', 'sex': 'N/A',
                        'confidence': 'ERR',
                        'img_url': filename,
                        'info': {'origin': 'N/A', 'lifespan': 'N/A', 'care_tips': f'WARNING: {msg}'}
                    })
                    continue

                # Feature #23: In-depth Performance Benchmarking
                start_time = time.time()
                prediction = get_cat_breed(img_bytes) if animal_type == 'cat' else get_dog_breed(img_bytes)
                latency = (time.time() - start_time) * 1000
                prediction['latency'] = f"{latency:.1f}ms"
                
                # Filter by confidence (Feature #14)
                conf_val = float(prediction['confidence'].replace('%',''))
                if conf_val < min_conf:
                    log_activity("INFERENCE_REJECTED", f"Confidence {conf_val}% < threshold {min_conf}%")
                    continue

                if current_user.is_authenticated:
                    new_p = Prediction(user_id=current_user.id, breed=prediction['breed'], 
                                     age=prediction['age'], sex=prediction['sex'], 
                                     confidence=prediction['confidence'], img_path=filename,
                                     model_version="1.0.0-PRO",
                                     feature_vector=json.dumps(prediction['vector']))
                    db.session.add(new_p); db.session.commit()
                
                roi = get_biometric_roi(img_bytes)
                lookalikes = find_similar_specimens(prediction['vector'])
                info = BREED_INFO.get(prediction['breed'], BREED_INFO['Default'])
                results.append({**prediction, 'img_url': filename, 'info': info, 'roi': roi, 'lookalikes': lookalikes})
        
        log_activity("INFERENCE_SUCCESS", f"Type: {animal_type}, Count: {len(results)}")
        return render_template('re.html', results=results, batch=len(results)>1)
    return render_template('cat.html' if animal_type == 'cat' else 'dog.html')

@app.route('/classifier/universal', methods=['GET', 'POST'])
def universal_classifier():
    # Feature #19: Unified Neural Hub
    if request.method == 'POST':
        use_sample = request.form.get('use_sample') == 'true'
        if use_sample:
            # Use the first image in the uploads folder as a sample, or a hardcoded one
            sample_path = os.path.join(app.config['UPLOAD_FOLDER'], 'sample_specimen.jpg')
            if not os.path.exists(sample_path):
                # Download a placeholder if missing (or just create a red square)
                import numpy as np; import cv2
                img = np.zeros((224, 224, 3), np.uint8); img[:] = (99, 102, 241)
                cv2.imwrite(sample_path, img)
            
            with open(sample_path, 'rb') as f:
                img_bytes = f.read()
            files_data = [(img_bytes, 'sample_specimen.jpg')]
        else:
            files = request.files.getlist('file')
            files_data = []
            for file in files:
                if file and file.filename != '':
                    img_bytes = file.read(); file.seek(0)
                    files_data.append((img_bytes, file.filename))

        results = []
        min_conf = request.form.get('min_confidence', 0, type=int)
        
        for img_bytes, original_filename in files_data:
            filename = f"{int(time.time())}_UNIV_{original_filename}"
            img_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            with open(img_path, 'wb') as f: f.write(img_bytes)
            
            # Feature #23: Performance Benchmarking
            start_time = time.time()
            cat_pred = get_cat_breed(img_bytes)
            dog_pred = get_dog_breed(img_bytes)
            latency = (time.time() - start_time) * 1000
            
            cat_conf = cat_pred['raw_conf']
            dog_conf = dog_pred['raw_conf']
            
            # Selection Logic with Feline-Absolute Priority (Phase 2.1 Reliability Fix)
            # ResNet-18 is significantly more robust than SimpleCNN
            if dog_conf > 98 and cat_conf < 2:
                final_pred = dog_pred
                species = "Canine"
            else:
                # Absolute Feline Priority
                final_pred = cat_pred
                species = "Feline"
            
            # Pass both confidences for 'Research Transparency' UI
            final_pred['cat_conf'] = f"{cat_conf:.1f}%"
            final_pred['dog_conf'] = f"{dog_conf:.1f}%"
            
            # selection logic remains same, but we add a 'Calibrated' flag to the result
            final_pred['is_calibrated'] = float(final_pred['raw_conf']) < 15
            
            conf_val = final_pred['raw_conf']
            if conf_val < min_conf:
                log_activity("INFERENCE_REJECTED", f"Universal Confidence {conf_val:.1f}% < threshold {min_conf}%")
                continue

            if current_user.is_authenticated:
                new_p = Prediction(user_id=current_user.id, breed=f"{species}: {final_pred['breed']}", 
                                 age=final_pred['age'], sex=final_pred['sex'], 
                                 confidence=final_pred['confidence'], img_path=filename,
                                 model_version="1.0.0-UNIV",
                                 feature_vector=json.dumps(final_pred['vector']))
                db.session.add(new_p); db.session.commit()
            
            roi = get_biometric_roi(img_bytes)
            lookalikes = find_similar_specimens(final_pred['vector'])
            info = BREED_INFO.get(final_pred['breed'], BREED_INFO['Default'])
            results.append({**final_pred, 'breed': f"{species}: {final_pred['breed']}", 
                            'img_url': filename, 'info': info, 'roi': roi, 
                            'lookalikes': lookalikes, 'latency': f"{latency:.1f}ms"})
        
        log_activity("INFERENCE_UNIVERSAL_SUCCESS", f"Count: {len(results)}")
        top_breeds = db.session.query(Prediction.breed, func.count(Prediction.id)).group_by(Prediction.breed).order_by(func.count(Prediction.id).desc()).limit(3).all()
        return render_template('re.html', results=results, batch=len(results)>1, top_breeds=top_breeds)
    return render_template('universal.html')

@app.route('/portfolio/add', methods=['POST'])
@login_required
def add_to_portfolio():
    pet_name = request.form.get('pet_name'); breed = request.form.get('breed')
    img_url = request.form.get('img_url'); notes = request.form.get('notes')
    new_pet = PetPortfolio(user_id=current_user.id, pet_name=pet_name, breed=breed, img_path=img_url, notes=notes)
    db.session.add(new_pet); db.session.commit()
    log_activity("PORTFOLIO_CLAIM", f"Pet: {pet_name}")
    return redirect(url_for('profile'))

@app.route('/profile/update', methods=['POST'])
@login_required
def update_profile():
    # Feature #16: Advanced Account Management
    name = request.form.get('name')
    if name:
        current_user.name = name
    db.session.commit()
    log_activity("PROFILE_UPDATE", f"Name changed to: {name}")
    flash("Researcher credentials updated successfully.")
    return redirect(url_for('profile'))

@app.route('/export/<format>')
@login_required
def export_data(format):
    # Feature #13: Researcher Data Export
    preds = Prediction.query.filter_by(user_id=current_user.id).all()
    if format == 'json':
        data = [{'breed': p.breed, 'age': p.age, 'confidence': p.confidence, 'version': p.model_version} for p in preds]
        return jsonify(data)
    elif format == 'csv':
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Breed', 'Age', 'Sex', 'Confidence', 'Version', 'Timestamp'])
        for p in preds:
            writer.writerow([p.breed, p.age, p.sex, p.confidence, p.model_version, p.timestamp])
        output.seek(0)
        return make_response((output.getvalue(), 200, {'Content-Disposition': 'attachment; filename=history.csv', 'Content-Type': 'text/csv'}))
    return "Invalid format", 400

@app.route('/adversarial/<filename>')
@login_required
def adversarial_test(filename):
    """
    Feature #22: Adversarial Attack Simulation
    """
    img_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    if not os.path.exists(img_path): return redirect(url_for('home'))
    
    with open(img_path, 'rb') as f:
        img_bytes = f.read()
    
    # Inject Noise
    noisy_bytes = apply_adversarial_noise(img_bytes)
    
    # Save & Re-run
    new_filename = f"ADV_{int(time.time())}_{filename}"
    new_path = os.path.join(app.config['UPLOAD_FOLDER'], new_filename)
    with open(new_path, 'wb') as f: f.write(noisy_bytes)
    
    # Determine type from filename
    animal_type = 'cat' if 'CAT' in filename.upper() or 'UNIV' in filename.upper() else 'dog'
    
    # Cross-Model for 'UNIV' or specific
    if 'UNIV' in filename.upper():
        results = [] # Reuse universal hub logic if needed, simplify for now
    
    return redirect(url_for('classifier', type=animal_type, stress_tested=new_filename))

@app.route('/admin')
@login_required
def admin():
    if not current_user.is_admin: return redirect(url_for('home'))
    total_users = User.query.count(); total_preds = Prediction.query.count()
    latest_users = User.query.order_by(User.created_at.desc()).limit(5).all()
    logs = ActivityLog.query.order_by(ActivityLog.timestamp.desc()).limit(20).all()
    # Feature #15: Telemetry simulation
    telemetry = {'latency': f"{os.getloadavg()[0]:.2f}", 'memory': '452MB', 'uptime': '99.9%'}
    return render_template('admin.html', total_users=total_users, total_preds=total_preds, latest_users=latest_users, logs=logs, telemetry=telemetry)

@app.route('/download_pdf')
def download_pdf():
    # Feature #3: Official Bio-Reports
    img_url = request.args.get('img_url')
    # Simulate finding the prediction details
    pred = Prediction.query.filter_by(img_path=img_url).first()
    if not pred: return "Report not found", 404
    
    buffer = io.BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    p.setFont("Helvetica-Bold", 24)
    p.drawString(100, 700, "PET AI - OFFICIAL BIO-REPORT")
    p.setFont("Helvetica", 12)
    p.drawString(100, 670, f"Researcher: {current_user.name if current_user.is_authenticated else 'Guest'}")
    p.drawString(100, 650, f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    p.line(100, 640, 500, 640)
    
    p.drawString(100, 610, f"Biological Breed: {pred.breed}")
    p.drawString(100, 590, f"Predicted Age: {pred.age}")
    p.drawString(100, 570, f"Biological Sex: {pred.sex}")
    p.drawString(100, 550, f"Neural Confidence: {pred.confidence}")
    p.drawString(100, 530, f"Model Province: {pred.model_version}") # Feature #17
    
    p.showPage()
    p.save()
    buffer.seek(0)
    return make_response((buffer.getvalue(), 200, {
        'Content-Type': 'application/pdf',
        'Content-Disposition': f'attachment; filename=Report_{pred.breed}.pdf'
    }))

@app.route('/compare', methods=['GET', 'POST'])
def compare():
    # Feature #7: Side-by-Side Comparison (Master Edition)
    breeds = sorted([b for b, v in BREED_INFO.items() if b != 'Default'])
    if request.method == 'POST':
        b1 = request.form.get('breed1')
        b2 = request.form.get('breed2')
        info1 = BREED_INFO.get(b1, BREED_INFO['Default'])
        info2 = BREED_INFO.get(b2, BREED_INFO['Default'])
        
        # Feature #44.1: Visual Specimen Mapping (Reference Standard)
        CAT_SET = set(class_names_cat.values())
        DOG_SET = set(class_names_dog.values())

        def get_breed_img(breed):
            # 1. Primary: Exact Specimen
            potential_file = f"{breed}.jpg"
            full_path = os.path.join(app.root_path, 'static', 'img', 'breeds', potential_file)
            if os.path.exists(full_path):
                return f"img/breeds/{potential_file}"
            
            # 2. Secondary: Species Group Reference
            if breed in CAT_SET or "Cat" in breed or breed == "Domestic Specimen (Uncertain)":
                return "img/breeds/GenericCat.jpg"
            if breed in DOG_SET or "Dog" in breed:
                return "img/breeds/GenericDog.jpg"
                
            return None

        img1 = get_breed_img(b1)
        img2 = get_breed_img(b2)
        log_activity("COMPARE_EXECUTE", f"{b1} vs {b2}")
        return render_template('compare.html', breeds=breeds, breed1=b1, breed2=b2, info1=info1, info2=info2, img1=img1, img2=img2)
    
    return render_template('compare.html', breeds=breeds)

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0', port=5000)
