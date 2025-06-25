import os

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/weather_db")
ALERT_TEMP_THRESHOLD = float(os.getenv("ALERT_TEMP_THRESHOLD", 30.0))
ALERT_HUMIDITY_THRESHOLD = float(os.getenv("ALERT_HUMIDITY_THRESHOLD", 80.0))
