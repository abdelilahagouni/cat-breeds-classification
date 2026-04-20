from flask import Flask, request, jsonify
import torch
import torchvision.transforms as transforms
from torchvision import models
from PIL import Image
import io

app = Flask(__name__)

# Load the models
model_dog = torch.load('dog_predictions.pt')
model_cat = torch.load('model_cat.pt')

# Define transformations
transform = transforms.Compose([
    transforms.Resize((128, 128)),
    transforms.ToTensor(),
])

@app.route('/predict/<animal_type>', methods=['POST'])
def predict(animal_type):
    if animal_type not in ['dog', 'cat']:
        return jsonify({'error': 'Invalid animal type'}), 400

    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']
    image = Image.open(io.BytesIO(file.read()))
    image = transform(image).unsqueeze(0)

    model = model_dog if animal_type == 'dog' else model_cat

    with torch.no_grad():
        output = model(image)
        _, predicted = torch.max(output, 1)
        predicted_class = predicted.item()

    return jsonify({'prediction': predicted_class})

if __name__ == '__main__':
    app.run(debug=True)
