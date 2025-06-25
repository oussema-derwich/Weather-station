from flask import Flask, render_template, request, redirect, session, jsonify, url_for, Response, flash
from flask_pymongo import PyMongo  # type: ignore
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import random
import requests  # type: ignore
import csv
import io
import pyotp  # type: ignore
import qrcode  # type: ignore
from io import BytesIO
from base64 import b64encode
import urllib3  # type: ignore

app = Flask(__name__)
app.secret_key = "cle_secrete_pour_sessions"

# Configuration MongoDB
app.config["MONGO_URI"] = "mongodb://localhost:27017/meteo"
mongo = PyMongo(app)

# Clé API OpenWeatherMap
api_key = "478e8164724018857dcbfa6c8e0b1b50"

# Disable SSL warnings (for development purposes only)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# -------------------------
# Routes
# -------------------------

@app.route('/')
def index():
    if 'username' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = mongo.db.users.find_one({"username": username})
        if user and check_password_hash(user["password"], password):
            if user.get('totp_secret'):  # Check if 2FA is enabled for the user
                session['2fa_pending'] = username
                return redirect(url_for('verify_2fa'))
            session['username'] = username
            flash("Connexion réussie.", "success")
            return redirect(url_for('dashboard'))
        flash("Identifiants invalides", "error")
    return render_template("login.html")

@app.route('/verify_2fa', methods=['GET', 'POST'])
def verify_2fa():
    if '2fa_pending' not in session:
        return redirect(url_for('login'))
    user = mongo.db.users.find_one({"username": session['2fa_pending']})
    if not user or 'totp_secret' not in user:
        flash("Erreur : utilisateur ou secret TOTP introuvable.", "error")
        return redirect(url_for('login'))
    totp = pyotp.TOTP(user['totp_secret'])
    if request.method == 'POST':
        code_saisi = request.form.get('code')
        if totp.verify(code_saisi):
            session['username'] = session.pop('2fa_pending')
            flash("Connexion réussie.", "success")
            return redirect(url_for('dashboard'))
        flash("Code incorrect.", "error")
    qr_url = totp.provisioning_uri(user['username'], issuer_name="WeatherStation")
    qr_img = qrcode.make(qr_url)
    buffer = BytesIO()
    qr_img.save(buffer, format="PNG")
    qr_code_data = b64encode(buffer.getvalue()).decode("utf-8")
    return render_template("verify_2fa.html", qr_code_data=qr_code_data)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        phone = request.form.get('phone', '')  # Optional
        if not username or not email or not password:
            flash("Veuillez remplir tous les champs.", "error")
            return render_template("register.html")
        if mongo.db.users.find_one({"username": username}):
            flash("Nom d'utilisateur déjà pris.", "error")
            return render_template("register.html")
        hashed_pw = generate_password_hash(password)
        mongo.db.users.insert_one({
            "username": username,
            "email": email,
            "password": hashed_pw,
            "phone": phone  # No TOTP secret during registration
        })
        flash("Inscription réussie. Connectez-vous.", "success")
        return redirect(url_for('login'))
    return render_template("register.html")

@app.route('/logout', methods=['POST'])
def logout():
    session.pop('username', None)
    flash("Déconnexion réussie.", "success")
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    if 'username' not in session:
        return redirect(url_for('login'))

    current_data = generate_current_weather()
    save_to_history(current_data)

    alert = check_alert(current_data)
    forecast = get_weather_forecast()
    recommendations = generate_recommendations(current_data)
    six_day_weather = get_6_day_weather()  # Fetch the next 6 days' weather

    today_chart_data = []
    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    for i in range(8):
        hour_time = (now.replace(hour=0) + timedelta(hours=3*i)).strftime('%H:%M')
        temp = round(current_data['temperature'] + (i - 4) * 0.5 + random.uniform(-1, 1), 1)
        humidity = min(100, max(0, current_data['humidity'] + (i - 4) * 2 + random.uniform(-5, 5)))
        pressure = round(current_data['pressure'] + (i - 4) * 0.3 + random.uniform(-1, 1), 1)
        today_chart_data.append({
            "time": hour_time,
            "temp": temp,
            "humidity": humidity,
            "pressure": pressure
        })

    return render_template("dashboard.html",
                           username=session['username'],
                           latest=current_data,
                           alert=alert,
                           forecast=forecast,
                           today_chart_data=today_chart_data,
                           recommendations=recommendations,
                           six_day_weather=six_day_weather)  # Pass 6-day weather data to the template

@app.route('/history')
def history():
    if 'username' not in session:
        return redirect(url_for('login'))
    last_7_days = list(mongo.db.history.find().sort("date", -1).limit(7))
    return render_template("history.html", history=last_7_days)

@app.route('/export_csv')
def export_csv():
    if 'username' not in session:
        return redirect(url_for('login'))

    records = mongo.db.history.find().sort("date", -1)
    si = io.StringIO()
    cw = csv.writer(si)
    cw.writerow(["Date", "Température (°C)", "Humidité (%)", "Pression (hPa)"])

    for r in records:
        date_val = r.get("date")
        if not isinstance(date_val, datetime):
            try:
                date_val = datetime.strptime(date_val, "%Y-%m-%dT%H:%M:%S.%fZ")
            except:
                date_val = None

        cw.writerow([
            date_val.strftime("%Y-%m-%d %H:%M:%S") if date_val else "",
            r.get("temperature", ""),
            r.get("humidity", ""),
            r.get("pressure", "")
        ])

    output = si.getvalue()
    si.close()

    return Response(
        output,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=historique_meteo.csv"}
    )

@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if 'username' not in session:
        return redirect(url_for('login'))

    user = mongo.db.users.find_one({"username": session['username']})
    if not user:
        session.pop('username', None)
        return redirect(url_for('login'))

    if request.method == 'POST':
        new_username = request.form['username'].strip()
        new_email = request.form['email'].strip()
        new_password = request.form['password'].strip()
        enable_2fa = request.form.get('enable_2fa') == 'on'

        if not new_username or not new_email:
            flash("Nom et email obligatoires.", "error")
            return redirect(url_for('profile'))

        if new_username != user['username'] and mongo.db.users.find_one({"username": new_username}):
            flash("Nom d'utilisateur déjà pris.", "error")
            return redirect(url_for('profile'))

        update_fields = {"username": new_username, "email": new_email}
        if new_password:
            update_fields["password"] = generate_password_hash(new_password)

        if enable_2fa and 'totp_secret' not in user:
            update_fields["totp_secret"] = pyotp.random_base32()  # Generate TOTP secret
        elif not enable_2fa and 'totp_secret' in user:
            update_fields["totp_secret"] = None  # Remove TOTP secret

        mongo.db.users.update_one({"username": user['username']}, {"$set": update_fields})
        session['username'] = new_username
        flash("Profil mis à jour.", "success")
        return redirect(url_for('profile'))

    qr_code_data = None
    if user.get('totp_secret'):
        totp = pyotp.TOTP(user['totp_secret'])
        qr_url = totp.provisioning_uri(user['username'], issuer_name="WeatherStation")
        qr_img = qrcode.make(qr_url)
        buffer = BytesIO()
        qr_img.save(buffer, format="PNG")
        qr_code_data = b64encode(buffer.getvalue()).decode("utf-8")

    return render_template("profile.html", user=user, qr_code_data=qr_code_data)

def get_latest_weather():
    # Replace with real data retrieval logic if available
    return {"temperature": 22, "humidity": 50, "pressure": 1013}

def get_six_day_forecast():
    # Dummy forecast data – replace with real forecast logic
    return [
        {"date": "2025-06-19", "temp_max": 25},
        {"date": "2025-06-20", "temp_max": 24},
        {"date": "2025-06-21", "temp_max": 26},
        {"date": "2025-06-22", "temp_max": 27},
        {"date": "2025-06-23", "temp_max": 23},
        {"date": "2025-06-24", "temp_max": 22}
    ]

def get_recommendations():
    # Dummy recommendations – replace with actual logic or data
    return "Wear a light jacket and carry an umbrella just in case."

def chatbot_answer(query):
    query = query.lower()
    # Handle "tomorrow"/"tommorrow"/"demain": fetch forecast for tomorrow
    if any(word in query for word in ["tomorrow", "tommorrow", "demain"]):
        forecast = get_6_day_weather()
        if forecast:
            tomorrow = datetime.now() + timedelta(days=1)
            for f in forecast:
                if f["date_obj"].date() == tomorrow.date():
                    return ("For {date}: maximum temperature is {temp_max}°C, "
                            "precipitation is {precip} mm, humidity is {humidity}%, "
                            "and pressure is {pressure} hPa."
                            .format(date=f["date"],
                                    temp_max=f["temp_max"],
                                    precip=f.get("precipitation", "N/A"),
                                    humidity=f.get("humidity", "N/A"),
                                    pressure=f.get("pressure", "N/A")))
        return "Sorry, I couldn't retrieve the forecast for tomorrow."
    # Check if the query mentions a weekday to return that day's forecast
    weekday_en = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    weekday_fr = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
    if any(day in query for day in weekday_en + weekday_fr):
        forecast = get_6_day_weather()
        for f in forecast:
            if f["date"].lower() in query:
                return ("For {date}: maximum temperature is {temp_max}°C, "
                        "precipitation is {precip} mm, humidity is {humidity}%, "
                        "and pressure is {pressure} hPa."
                        .format(date=f["date"],
                                temp_max=f["temp_max"],
                                precip=f.get("precipitation", "N/A"),
                                humidity=f.get("humidity", "N/A"),
                                pressure=f.get("pressure", "N/A")))
    # Formal bilingual greetings without informal elements
    if any(word in query for word in ["hey", "hello", "hi"]):
        return "Good day. How may I assist you?"
    elif any(word in query for word in ["salut", "bonjour"]):
        return "Bonjour. Comment puis-je vous assister?"
    # Inquiry about well‑being in both languages
    elif any(phrase in query for phrase in ["how are you", "how you doing", "ça va", "comment ça va"]):
        if "ça va" in query or "comment ça va" in query:
            return "Je vais bien, merci. Et vous ?"
        else:
            return "I am well, thank you. How may I further assist you?"
    # Weather queries (current weather)
    elif any(word in query for word in ["weather", "current weather", "météo"]):
        weather = get_latest_weather()
        if "météo" in query:
            return ("Actuellement, la température est de {}°C, l'humidité à {}% et la pression à {} hPa."
                    .format(weather['temperature'], weather['humidity'], weather['pressure']))
        else:
            return ("Currently, the temperature is {}°C, humidity at {}%, and pressure at {} hPa."
                    .format(weather['temperature'], weather['humidity'], weather['pressure']))
    # Forecast queries (general)
    elif any(word in query for word in ["forecast", "prévisions", "six day"]):
        forecast = get_six_day_forecast()
        forecast_text = "; ".join(["{}: {}°C".format(day['date'], day['temp_max']) for day in forecast])
        if "prévisions" in query:
            return "Les prévisions sur les six prochains jours sont les suivantes : {}.".format(forecast_text)
        else:
            return "Six-day forecast: {}.".format(forecast_text)
    # Recommendations queries
    elif any(word in query for word in ["recommendation", "advice", "conseil", "tips"]):
        rec = get_recommendations()
        if "conseil" in query:
            return "Veuillez suivre ce conseil : {}".format(rec)
        else:
            return "Recommendation: {}.".format(rec)
    # Query about user's name
    elif any(word in query for word in ["my name", "mon nom"]):
        if "mon nom" in query:
            return "Je n'ai pas encore votre nom. Veuillez me le communiquer, s'il vous plaît."
        else:
            return "I do not have your name on record. Please provide it at your convenience."
    # Joke response (formal version)
    elif any(word in query for word in ["joke", "blague", "funny"]):
        if "blague" in query:
            return ("Voici une blague : Pourquoi les plongeurs plongent-ils toujours en arrière et jamais en avant ? "
                    "Parce que, dans ce cas, ils tomberaient dans le bateau.")
        else:
            return "Here is a joke: Why do scientists not trust atoms? Because they constitute everything."
    # Formal fallback response
    else:
        if any(word in query for word in ["quoi", "comment", "pourquoi", "quelle"]):
            return "Je suis désolé, je n'ai pas compris votre question. Pourriez-vous la reformuler, s'il vous plaît ?"
        else:
            return "I'm sorry, I did not understand your question. Could you please rephrase it?"

@app.route("/chatbot")
def chatbot_route():
    query = request.args.get("query", "")
    if query:
        answer = chatbot_answer(query)
        return answer
    return "No query provided", 400

# -------------------------
# Fonctions météo
# -------------------------

def generate_current_weather():
    return {
        "temperature": round(random.uniform(15, 35), 1),
        "humidity": random.randint(30, 100),
        "pressure": random.randint(990, 1025),
        "timestamp": datetime.now()
    }

def save_to_history(data):
    mongo.db.history.insert_one({
        "temperature": data["temperature"],
        "humidity": data["humidity"],
        "pressure": data["pressure"],
        "date": data.get("timestamp", datetime.now())
    })

def check_alert(data):
    alerts = []
    if data["temperature"] > 30:
        alerts.append("🌡️ Température élevée !")
    if data["humidity"] > 80:
        alerts.append("💧 Humidité élevée !")
    return alerts

def get_weather_forecast(city="Paris", api_key=api_key):
    url = f"http://api.openweathermap.org/data/2.5/forecast?q={city}&appid={api_key}&units=metric&lang=fr"
    try:
        response = requests.get(url)
        data = response.json()
        if response.status_code != 200 or "list" not in data:
            return []
        forecast_data = []
        for i in range(0, len(data["list"]), 8):
            entry = data["list"][i]
            date_obj = datetime.fromtimestamp(entry["dt"])
            forecast_data.append({
                "day": date_obj.strftime('%A %d %B'),
                "temp": int(entry["main"]["temp"]),
                "humidity": entry["main"]["humidity"],
                "pressure": entry["main"]["pressure"],
                "description": entry["weather"][0]["description"].capitalize(),
                "icon_url": f"http://openweathermap.org/img/wn/{entry['weather'][0]['icon']}@2x.png"
            })
        return forecast_data
    except Exception as e:
        print("Erreur API météo :", e)
        return []

def get_6_day_weather(city="Paris"):
    # Coordinates for Paris (default)
    latitude = 48.8566
    longitude = 2.3522
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        "timezone": "Europe/Paris",
        "forecast_days": 7  # Fetch 7 days including current day
    }
    try:
        response = requests.get(url, params=params, verify=False)
        response.raise_for_status()
        data = response.json()
        if "daily" not in data or "time" not in data["daily"]:
            return []
        daily_data = []
        for i in range(len(data["daily"]["time"])):
            date_obj = datetime.strptime(data["daily"]["time"][i], "%Y-%m-%d")
            daily_data.append({
                "date": date_obj.strftime('%A %d %B'),
                "date_obj": date_obj,  # Added datetime object for comparisons
                "temp_max": data["daily"]["temperature_2m_max"][i],
                "precipitation": data["daily"]["precipitation_sum"][i],
                "humidity": random.randint(30, 90),  # Simulated humidity
                "pressure": random.randint(990, 1025)  # Simulated pressure
            })
        return daily_data
    except Exception as e:
        print(f"Error fetching data from Open-Meteo API: {e}")
        return []

def generate_recommendations(weather_data):
    recommendations = []
    # Temperature-based recommendations
    if weather_data["temperature"] > 30:
        recommendations.append("🌞 Portez une casquette et utilisez de la crème solaire.")
        recommendations.append("💧 Hydratez-vous régulièrement.")
    elif weather_data["temperature"] < 10:
        recommendations.append("🧥 Portez une veste chaude.")
        recommendations.append("🧣 N'oubliez pas une écharpe pour vous protéger du froid.")
    else:
        recommendations.append("👕 Portez des vêtements légers et confortables.")

    # Humidity-based recommendations
    if weather_data["humidity"] > 80:
        recommendations.append("☔ Prenez un parapluie, l'humidité est élevée.")
    elif weather_data["humidity"] < 40:
        recommendations.append("💧 Utilisez une crème hydratante pour éviter la sécheresse de la peau.")

    # Pressure-based recommendations
    if weather_data["pressure"] < 1000:
        recommendations.append("⚠️ La pression est basse, soyez attentif si vous êtes sensible aux changements météorologiques.")
    elif weather_data["pressure"] > 1020:
        recommendations.append("🌬️ La pression est élevée, profitez d'une météo stable.")

    return recommendations

# -------------------------
# Lancement
# -------------------------

if __name__ == '__main__':
    app.run(debug=True)
