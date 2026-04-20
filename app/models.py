import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision.models import resnet18
import os
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    language = db.Column(db.String(5), default='en') # 'en' or 'fr' (Enterprise feature #12)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    predictions = db.relationship('Prediction', backref='owner_rel', lazy=True)
    portfolio = db.relationship('PetPortfolio', backref='owner_rel', lazy=True)
    logs = db.relationship('ActivityLog', backref='user_rel', lazy=True)

class Prediction(db.Model):
    __tablename__ = 'predictions'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    breed = db.Column(db.String(100), nullable=False)
    age = db.Column(db.String(50))
    sex = db.Column(db.String(50))
    confidence = db.Column(db.String(20))
    img_path = db.Column(db.String(255))
    model_version = db.Column(db.String(50), default="1.0.0") # Enterprise feature #17
    feature_vector = db.Column(db.Text) # Feature #21: Latent Space Data (JSON)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class PetPortfolio(db.Model):
    __tablename__ = 'pet_portfolios'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    pet_name = db.Column(db.String(100), nullable=False)
    breed = db.Column(db.String(100), nullable=False)
    notes = db.Column(db.Text)
    img_path = db.Column(db.String(255))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class ActivityLog(db.Model):
    __tablename__ = 'activity_logs' # Enterprise feature #11
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    action = db.Column(db.String(255), nullable=False)
    details = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class MultiHeadResNet(nn.Module):
    def __init__(self, num_breed_classes=67, num_sex_classes=3, has_sex_head=True):
        super().__init__()
        self.base_model = resnet18()
        num_ftrs = self.base_model.fc.in_features
        self.base_model.fc = nn.Identity()
        self.fc_breed = nn.Linear(num_ftrs, num_breed_classes)
        self.has_sex_head = has_sex_head
        if has_sex_head:
            self.fc_sex = nn.Linear(num_ftrs, num_sex_classes)
        
    def forward(self, x):
        features = self.base_model(x)
        breed = self.fc_breed(features)
        return breed

class DogCNN(nn.Module):
    def __init__(self, num_breed_classes=8):
        super(DogCNN, self).__init__()
        self.conv1 = nn.Conv2d(3, 32, 3, padding=1)
        self.conv2 = nn.Conv2d(32, 64, 3, padding=1)
        self.pool = nn.MaxPool2d(2, 2)
        self.fc1 = nn.Linear(64 * 32 * 32, 512)
        self.fc_breed = nn.Linear(512, num_breed_classes)

    def forward(self, x):
        x = self.pool(F.relu(self.conv1(x)))
        x = self.pool(F.relu(self.conv2(x)))
        x = x.view(-1, 64 * 32 * 32)
        x = F.relu(self.fc1(x))
        x = self.fc_breed(x)
        return x

class ModelManager:
    _instance = None
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ModelManager, cls).__new__(cls)
            cls._instance.initialized = False
        return cls._instance

    def init_models(self, app_root):
        if self.initialized: return
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.cat_model = self._load_model(os.path.join(app_root, "model_cat.pt"))
        self.dog_model = self._load_model(os.path.join(app_root, "model_dog.pt"))
        self.initialized = True

    def _load_model(self, path):
        if not os.path.exists(path): return None
        try:
            checkpoint = torch.load(path, map_location=self.device)
            if isinstance(checkpoint, dict):
                if 'conv1.weight' in checkpoint:
                    num_classes = checkpoint['fc_breed.bias'].shape[0]
                    model = DogCNN(num_classes)
                else:
                    num_classes = checkpoint['fc_breed.bias'].shape[0]
                    has_sex = 'fc_sex.bias' in checkpoint
                    num_sex = checkpoint['fc_sex.bias'].shape[0] if has_sex else 3
                    model = MultiHeadResNet(num_classes, num_sex, has_sex)
                model.load_state_dict(checkpoint)
            else:
                model = checkpoint
            model.to(self.device); model.eval()
            return model
        except Exception as e:
            print(f"Failed to load model {path}: {e}")
            return None

    def get_cat_model(self): return self.cat_model
    def get_dog_model(self): return self.dog_model
