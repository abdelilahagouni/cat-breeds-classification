import unittest
import os
import sys
import io
from PIL import Image

# Add app to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from app import app, db

class TestApp(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        self.app = app.test_client()
        with app.app_context():
            db.create_all()

    def test_home_page(self):
        response = self.app.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Pet AI', response.data)
        self.assertIn(b'Research Platform', response.data)

    def test_admin_access_denied(self):
        # Should redirect to login
        response = self.app.get('/admin')
        self.assertEqual(response.status_code, 302)

    def test_universal_hub_load(self):
        response = self.app.get('/classifier/universal')
        self.assertEqual(response.status_code, 200)

    def test_classification_logic(self):
        # Create a tiny red image for testing
        file = io.BytesIO()
        Image.new('RGB', (224, 224), color = 'red').save(file, 'jpeg')
        file.name = 'test.jpg'
        file.seek(0)
        
        data = {
            'file': (file, 'test.jpg'),
            'min_confidence': 0
        }
        
        response = self.app.post('/classifier/universal', data=data, content_type='multipart/form-data')
        self.assertEqual(response.status_code, 200)
        # Should show results page
        self.assertIn(b'Biological Insights', response.data)

if __name__ == "__main__":
    unittest.main()
