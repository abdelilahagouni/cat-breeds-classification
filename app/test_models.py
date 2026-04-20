import torch
import torch.nn.functional as F
from PIL import Image
import torchvision.transforms as transforms
import io
import os
import sys

# Mocking parts of models.py to run standalone
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from models import ModelManager, DogCNN, MultiHeadResNet

def test():
    app_root = os.path.dirname(os.path.abspath(__file__))
    manager = ModelManager()
    manager.init_models(app_root)
    
    cat_model = manager.get_cat_model()
    dog_model = manager.get_dog_model()
    
    if not cat_model or not dog_model:
        print("Models failed to load.")
        return

    # Use 'cattto.jpeg' from uploads
    img_path = os.path.join(app_root, 'uploads', 'cattto.jpeg')
    if not os.path.exists(img_path):
        # Fallback to any other file
        img_path = os.path.join(app_root, 'uploads', 'sample_specimen.jpg')
        
    print(f"Testing with image: {img_path}")
    with open(img_path, 'rb') as f:
        img_bytes = f.read()
    
    # Preprocess for Cat (ResNet-18)
    preprocess_cat = transforms.Compose([
        transforms.Resize(256),
        transforms.CenterCrop(224),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])
    img_cat = preprocess_cat(Image.open(io.BytesIO(img_bytes)).convert('RGB')).unsqueeze(0)
    
    # Preprocess for Dog (SimpleCNN)
    preprocess_dog = transforms.Compose([
        transforms.Resize((128, 128)),
        transforms.ToTensor(),
    ])
    img_dog = preprocess_dog(Image.open(io.BytesIO(img_bytes)).convert('RGB')).unsqueeze(0)
    
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    img_cat = img_cat.to(device)
    img_dog = img_dog.to(device)

    # Test Cat Model
    with torch.no_grad():
        out_cat = cat_model(img_cat)
        prob_cat = F.softmax(out_cat, dim=1)
        conf_cat, pred_cat = torch.max(prob_cat, 1)
        print(f"Cat Model (ResNet): Pred={pred_cat.item()}, Conf={conf_cat.item()*100:.2f}%")
        
    # Test Dog Model
    with torch.no_grad():
        out_dog = dog_model(img_dog)
        prob_dog = F.softmax(out_dog, dim=1)
        conf_dog, pred_dog = torch.max(prob_dog, 1)
        print(f"Dog Model (SimpleCNN): Pred={pred_dog.item()}, Conf={conf_dog.item()*100:.2f}%")

if __name__ == "__main__":
    test()
