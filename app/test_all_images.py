import os
import sys
import torch
import torch.nn.functional as F
from PIL import Image
import torchvision.transforms as transforms
import io

# Setup paths
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from models import ModelManager, DogCNN
from predict import class_names_cat, class_names_dog

def test_batch():
    app_root = os.path.dirname(os.path.abspath(__file__))
    upload_dir = os.path.join(app_root, 'uploads')
    
    manager = ModelManager()
    manager.init_models(app_root)
    
    cat_model = manager.get_cat_model()
    dog_model = manager.get_dog_model()
    
    if not cat_model or not dog_model:
        print("Models failed to load.")
        return

    images = [f for f in os.listdir(upload_dir) if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp'))]
    print(f"--- BATCH NEURAL VALIDATION ({len(images)} SPECIMENS) ---")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    cat_model.to(device)
    dog_model.to(device)
    
    results = []

    for img_name in images:
        path = os.path.join(upload_dir, img_name)
        try:
            with open(path, 'rb') as f: img_bytes = f.read()
            
            # Preprocess
            img_pil = Image.open(io.BytesIO(img_bytes)).convert('RGB')
            
            # Cat Preprocess (ResNet)
            trans_cat = transforms.Compose([
                transforms.Resize(256),
                transforms.CenterCrop(224),
                transforms.ToTensor(),
                transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
            ])
            tensor_cat = trans_cat(img_pil).unsqueeze(0).to(device)
            
            # Dog Preprocess (SimpCNN)
            trans_dog = transforms.Compose([
                transforms.Resize((128, 128)),
                transforms.ToTensor(),
            ])
            tensor_dog = trans_dog(img_pil).unsqueeze(0).to(device)
            
            with torch.no_grad():
                # Cat Inference
                out_cat = cat_model(tensor_cat)
                conf_cat = F.softmax(out_cat, dim=1).max().item() * 100
                pred_cat = out_cat.argmax().item()
                
                # Dog Inference
                out_dog = dog_model(tensor_dog)
                conf_dog = F.softmax(out_dog, dim=1).max().item() * 100
                pred_dog = out_dog.argmax().item()
            
            # Determine Winner
            if "CAT" in img_name.upper(): actual = "FELINE"
            elif "DOG" in img_name.upper() or "PALM" in img_name.upper() or "POODLE" in img_name.upper(): actual = "CANINE"
            else: actual = "UNKNOWN"

            winner = "CAT" if conf_cat > conf_dog else "DOG"
            breed = class_names_cat[pred_cat] if winner == "CAT" else class_names_dog[pred_dog]
            conf = conf_cat if winner == "CAT" else conf_dog
            
            print(f"FILE: {img_name[:20]:<20} | ACTUAL: {actual:<10} | CAT: {conf_cat:>5.1f}% | DOG: {conf_dog:>5.1f}% | WINNER: {winner:<5}")
            results.append({'file': img_name, 'actual': actual, 'winner': winner, 'conf': max(conf_cat, conf_dog), 'cat_conf': conf_cat, 'dog_conf': conf_dog})
            
        except Exception as e:
            print(f"Error processing {img_name}: {e}")

    # Final Analytics
    low_conf = [r for r in results if r['conf'] < 20]
    print("\n--- PERFORMANCE SUMMARY ---")
    print(f"Total Specimen: {len(results)}")
    print(f"Low Confidence Alarms: {len(low_conf)}")
    for r in low_conf:
        print(f"  [SIGNAL WEAK] {r['file']}")

if __name__ == "__main__":
    test_batch()
