import random
from datetime import datetime

def generate_fake_data():
    try:
        return {
            "timestamp": datetime.now(),
            "temperature": random.uniform(15.0, 40.0),  # Température entre 15°C et 40°C
            "humidity": random.uniform(30.0, 90.0),     # Humidité entre 30% et 90%
            "pressure": random.uniform(980.0, 1020.0)   # Pression atmosphérique entre 980 hPa et 1020 hPa
        }
    except Exception as e:
        print(f"Error generating fake data: {e}")
        return None
