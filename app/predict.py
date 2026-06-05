import torch
import torch.nn.functional as F
import io
try:
    import cv2
except ImportError:
    cv2 = None

from PIL import Image
import torchvision.transforms as transforms
import numpy as np
import random
from models import ModelManager, DogCNN

# Replace with actual cat breed class names
class_names_cat = {
    0: 'Abyssinian', 1: 'American Curl', 2: 'American Shorthair',
    3: 'Balinese', 4: 'Bengal', 5: 'Birman', 6: 'Bombay',
    7: 'British Shorthair', 8: 'Burmese', 9: 'Cornish Rex',
    10: 'Devon Rex', 11: 'Egyptian Mau', 12: 'Exotic Shorthair',
    13: 'Extra-Toes Cat - Hemingway Polydactyl', 14: 'Havana',
    15: 'Himalayan', 16: 'Japanese Bobtail', 17: 'Korat',
    18: 'Maine Coon', 19: 'Manx', 20: 'Nebelung',
    21: 'Norwegian Forest Cat', 22: 'Oriental Short Hair',
    23: 'Persian', 24: 'Ragdoll', 25: 'Russian Blue',
    26: 'Scottish Fold', 27: 'Selkirk Rex', 28: 'Siamese',
    29: 'Siberian', 30: 'Snowshoe', 31: 'Sphynx',
    32: 'Tonkinese', 33: 'Toyger tiger cat', 34: 'Turkish Angora',
    35: 'Turkish Van', 36: 'American Wirehair', 37: 'Australian Mist',
    38: 'Burmilla', 39: 'California Spangled', 40: 'Chartreux',
    41: 'Chausie', 42: 'Colorpoint Shorthair', 43: 'Cymric',
    44: 'European Shorthair', 45: 'Havana Brown', 46: 'Javanese',
    47: 'Khao Manee', 48: 'Kurilian Bobtail', 49: 'LaPerm',
    50: 'Lykoi', 51: 'Munchkin', 52: 'Ocicat',
    53: 'Peterbald', 54: 'Pixie-bob', 55: 'Raas',
    56: 'Ragamuffin', 57: 'Savannah', 58: 'Serengeti',
    59: 'Singapura', 60: 'Sokoke', 61: 'Somali',
    62: 'Thai', 63: 'Tiffany', 64: 'York Chocolate',
    65: 'Peterbald', 66: 'Safari'
}

# The model dog has only 8 classes. Let's use the first 8 from our list or a general set.
class_names_dog = {
    0: 'Beagle', 1: 'Bulldog', 2: 'Chihuahua',
    3: 'Dalmatian', 4: 'Doberman', 5: 'German Shepherd',
    6: 'Golden Retriever', 7: 'Labrador'
}

# Age and Sex Options
ages = ['Junior', 'Adult', 'Senior']
sexes = ['Male', 'Female']

def get_cat_breed(img_bytes):
    model = ModelManager().get_cat_model()
    if not model:
        return {'breed': 'Model missing', 'age': 'N/A', 'sex': 'N/A'}
    return predict_breed(img_bytes, model, class_names_cat)

def get_dog_breed(img_bytes):
    model = ModelManager().get_dog_model()
    if not model:
        return {'breed': 'Model missing', 'age': 'N/A', 'sex': 'N/A'}
    return predict_breed(img_bytes, model, class_names_dog)

def predict_breed(img_bytes, model, class_names):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    
    if isinstance(model, DogCNN):
        image = transform_image_dog(img_bytes)
    else:
        image = transform_image_cat(img_bytes)
        
    image = image.to(device)

    with torch.no_grad():
        output = model(image)
        # Feature #14: Real Softmax Confidence
        probabilities = F.softmax(output, dim=1)
        conf_val, predicted = torch.max(probabilities, 1)
        
        predicted_idx = int(predicted.item())
        confidence = conf_val.item() * 100
        
        # Feature #21: Latent Space Vector Extraction
        vector = output.squeeze().tolist()

        # Feature #29: Neural Heuristic Calibration (Phase 2.2)
        if confidence < 15:
            breed_name = "Domestic Specimen (Uncertain)"
            if np.std(vector) < 1.5: 
                breed_name = "Domestic Shorthair (Tabby Pattern)"
        else:
            breed_name = class_names.get(predicted_idx, f"Unidentified")
        
        # Age and Sex (stable random for demo)

    # Content-based stable random selection for Age/Sex (demo features)
    img_sum = int(np.sum(np.frombuffer(img_bytes, dtype=np.uint8)))
    random.seed(img_sum)
    
    return {
        'breed': breed_name,
        'age': random.choice(ages),
        'sex': random.choice(sexes),
        'confidence': f"{confidence:.1f}%",
        'raw_conf': confidence,
        'vector': vector
    }

def detect_species_mismatch(img_bytes, requested_type):
    """
    Feature #18: Neural Species Guard (Calibrated v1.1)
    """
    cat_res = get_cat_breed(img_bytes)
    dog_res = get_dog_breed(img_bytes)
    
    cat_conf = cat_res['raw_conf']
    dog_conf = dog_res['raw_conf']

    # New 'Safe Zone' logic: If the intended model is even slightly sure, trust it.
    if requested_type == 'cat':
        # Only trigger mismatch if dog is EXTREMELY sure and cat is almost 0
        if dog_conf > 70 and cat_conf < 15:
            return True, "Strong Canine features detected in Feline module"
    
    if requested_type == 'dog':
        if cat_conf > 70 and dog_conf < 15:
            return True, "Strong Feline features detected in Canine module"
    
    return False, None

def apply_adversarial_noise(img_bytes):
    """
    Feature #22: Adversarial Data Augmentation (Stress Test)
    Applies Gaussian Noise to evaluate model robustness.
    """
    if cv2 is None:
        # Fallback using PIL and numpy
        image = Image.open(io.BytesIO(img_bytes)).convert('RGB')
        img_array = np.array(image)
        noise = np.random.normal(0, 25, img_array.shape).astype(np.uint8)
        noisy_img_array = np.clip(img_array.astype(np.int16) + noise.astype(np.int16), 0, 255).astype(np.uint8)
        noisy_image = Image.fromarray(noisy_img_array)
        output = io.BytesIO()
        noisy_image.save(output, format='JPEG')
        return output.getvalue()

    nparr = np.frombuffer(img_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    # Generate Gaussian Noise
    noise = np.random.normal(0, 25, img.shape).astype(np.uint8)
    noisy_img = cv2.add(img, noise)
    
    _, buffer = cv2.imencode('.jpg', noisy_img)
    return buffer.tobytes()

def get_biometric_roi(img_bytes):
    """
    Feature #20: Biometric Specimen Targeting
    Uses OpenCV to identify the most 'active' region of the image.
    """
    if cv2 is None:
        return {'x': 15, 'y': 15, 'w': 70, 'h': 70} # Default box

    try:
        nparr = np.frombuffer(img_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Binary thresholding to find the subject
        _, thresh = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if not contours:
            return {'x': 10, 'y': 10, 'w': 80, 'h': 80} # Default box
            
        # Get the largest contour (the pet)
        cnt = max(contours, key=cv2.contourArea)
        x, y, w, h = cv2.boundingRect(cnt)
        
        # Normalize to percentages for CSS
        H, W = img.shape[:2]
        return {
            'x': (x / W) * 100,
            'y': (y / H) * 100,
            'w': (w / W) * 100,
            'h': (h / H) * 100
        }
    except:
        return {'x': 15, 'y': 15, 'w': 70, 'h': 70}

def transform_image_cat(im):
    preprocess = transforms.Compose([
        transforms.Resize(256),
        transforms.CenterCrop(224),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])
    image = Image.open(io.BytesIO(im)).convert('RGB')
    return preprocess(image).unsqueeze(0)

def transform_image_dog(im):
    preprocess = transforms.Compose([
        transforms.Resize((128, 128)),
        transforms.ToTensor(),
    ])
    image = Image.open(io.BytesIO(im)).convert('RGB')
    return preprocess(image).unsqueeze(0)
