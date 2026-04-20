from fastapi import FastAPI, File, UploadFile
import torch
import torchvision.transforms as transforms
from torchvision import models
from PIL import Image
import io

app = FastAPI()

# Load the models
model_dog = torch.load('dog_predictions.pt')
model_cat = torch.load('model_cat.pt')

# Define transformations
transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])

@app.post("/predict/{animal_type}")
async def predict(animal_type: str, file: UploadFile = File(...)):
    if animal_type not in ['dog', 'cat']:
        return {"error": "Invalid animal type"}

    image = Image.open(io.BytesIO(await file.read()))
    image = transform(image).unsqueeze(0)

    model = model_dog if animal_type == 'dog' else model_cat

    with torch.no_grad():
        output = model(image)
        _, predicted = torch.max(output, 1)
        predicted_class = predicted.item()

    return {"prediction": predicted_class}
