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
    # Redirection directe vers le dashboard moderne sans vérification de connexion
    return render_template('dashboard_theme_chooser.html')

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

@app.route('/login/modern', methods=['GET', 'POST'])
def login_modern():
    """Version moderne de la page de connexion."""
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
    return render_template("login_modern.html")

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

@app.route('/register/modern', methods=['GET', 'POST'])
def register_modern():
    """Version moderne de la page d'inscription."""
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        phone = request.form.get('phone', '')  # Optional
        if not username or not email or not password:
            flash("Veuillez remplir tous les champs.", "error")
            return render_template("register_modern.html")
        if mongo.db.users.find_one({"username": username}):
            flash("Nom d'utilisateur déjà pris.", "error")
            return render_template("register_modern.html")
        hashed_pw = generate_password_hash(password)
        mongo.db.users.insert_one({
            "username": username,
            "email": email,
            "password": hashed_pw,
            "phone": phone
        })
        flash("Inscription réussie. Connectez-vous.", "success")
        return redirect(url_for('login_modern'))
    return render_template("register_modern.html")

@app.route('/logout', methods=['POST'])
def logout():
    session.pop('username', None)
    flash("Déconnexion réussie.", "success")
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    # Temporairement désactivé la vérification de connexion et la sauvegarde MongoDB
    if True:  # Remplace la vérification de session
        current_data = generate_current_weather()
        # Désactivé temporairement : save_to_history(current_data)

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
                            username="Visiteur",  # Utilisateur par défaut puisque le login est désactivé
                            latest=current_data,
                            alert=alert,
                            forecast=forecast,
                            today_chart_data=today_chart_data,
                            recommendations=recommendations,
                            six_day_weather=six_day_weather)  # Pass 6-day weather data to the template

@app.route('/dashboard/modern')
def dashboard_modern():
    # Utilise le même code que la route dashboard mais avec un template différent
    if True:  # Remplace la vérification de session
        current_data = generate_current_weather()
        # Désactivé temporairement : save_to_history(current_data)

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

        return render_template("dashboard_modern.html",
                            username="Visiteur",  # Utilisateur par défaut puisque le login est désactivé
                            latest=current_data,
                            alert=alert,
                            forecast=forecast,
                            today_chart_data=today_chart_data,
                            recommendations=recommendations,
                            six_day_weather=six_day_weather)  # Pass 6-day weather data to the template

@app.route('/dashboard/minimalist')
def dashboard_minimalist():
    # Utilise le même code que la route dashboard mais avec le template minimaliste
    if True:  # Remplace la vérification de session
        current_data = generate_current_weather()
        # Désactivé temporairement : save_to_history(current_data)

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

        return render_template("dashboard_minimalist.html",
                            username="Visiteur",  # Utilisateur par défaut puisque le login est désactivé
                            latest=current_data,
                            alert=alert,
                            forecast=forecast,
                            today_chart_data=today_chart_data,
                            recommendations=recommendations,
                            six_day_weather=six_day_weather)  # Pass 6-day weather data to the template

@app.route('/history')
def history():
    # Temporairement désactivé la vérification de connexion
    if True:  # Remplace la vérification 'username' in session
        last_7_days = list(mongo.db.history.find().sort("date", -1).limit(7))
        return render_template("history.html", 
                              history=last_7_days,
                              now=datetime.now())  # Ajout de la date actuelle pour l'affichage
    return redirect(url_for('login'))

@app.route('/history/modern')
def history_modern():
    """Version moderne de la page d'historique, sans vérification de connexion."""
    # Récupérer les données d'historique (même code que history())
    last_7_days = list(mongo.db.history.find().sort("date", -1).limit(7))
    
    # Récupérer les données météo actuelles (comme dans dashboard)
    current_data = generate_current_weather()
    alert = check_alert(current_data)
    recommendations = generate_recommendations(current_data)
    six_day_weather = get_6_day_weather()
    
    # Créer des statistiques pour l'historique
    history_stats = {
        "temp_avg": round(sum([record.get('temperature', 0) for record in last_7_days]) / max(len(last_7_days), 1), 1),
        "temp_max": round(max([record.get('temperature', 0) for record in last_7_days] or [25]), 1),
        "temp_min": round(min([record.get('temperature', 0) for record in last_7_days] or [15]), 1),
        "humidity_avg": round(sum([record.get('humidity', 0) for record in last_7_days]) / max(len(last_7_days), 1), 1),
        "humidity_max": round(max([record.get('humidity', 0) for record in last_7_days] or [80]), 1),
        "humidity_min": round(min([record.get('humidity', 0) for record in last_7_days] or [40]), 1),
        "pressure_avg": round(sum([record.get('pressure', 0) for record in last_7_days]) / max(len(last_7_days), 1), 1),
        "pressure_max": round(max([record.get('pressure', 0) for record in last_7_days] or [1020]), 1),
        "pressure_min": round(min([record.get('pressure', 0) for record in last_7_days] or [1000]), 1)
    }
    
    # Rendre le template avec les données actuelles
    return render_template("history_modern.html", 
                          history=last_7_days,
                          history_data=last_7_days,
                          history_stats=history_stats,
                          now=datetime.now(),
                          latest=current_data,
                          username="Visiteur",
                          alert=alert,
                          recommendations=recommendations,
                          six_day_weather=six_day_weather)

@app.route('/export_csv')
def export_csv():
    # Temporairement désactivé la vérification de connexion
    if True:  # Remplace la vérification 'username' in session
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
    # Temporairement désactivé la vérification de connexion
    if True:  # Remplace la vérification 'username' in session
        # Créer un utilisateur fictif pour le développement
        user = {
            "username": "Visiteur",
            "email": "user@example.com",
            "created_at": datetime.now() - timedelta(days=30),  # Inscription il y a 30 jours
            "totp_secret": None  # Pas de 2FA activé
        }
        
        # Statistiques fictives pour le développement
        stats = {
            "days": 30,
            "records": 120,
            "alerts": 5
        }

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

@app.route('/profile/modern')
def profile_modern():
    """Version moderne de la page de profil, sans vérification de connexion."""
    # Créer un utilisateur fictif pour le développement
    user = {
        "username": "Visiteur",
        "email": "user@example.com",
        "created_at": datetime.now() - timedelta(days=30),
        "totp_secret": None  # Pas de 2FA activé
    }
    
    # Statistiques fictives pour le développement
    stats = {
        "days": 30,
        "records": 120,
        "alerts": 5
    }
    
    # Récupérer les données météo actuelles (comme dans dashboard)
    current_data = generate_current_weather()
    alert = check_alert(current_data)
    recommendations = generate_recommendations(current_data)
    six_day_weather = get_6_day_weather()
    
    # Rendre le template moderne avec toutes les données nécessaires
    return render_template("profile_modern.html", 
                          user=user, 
                          qr_code_data=None,
                          stats=stats,
                          now=datetime.now(),
                          latest=current_data,
                          username=user["username"],
                          email=user["email"],
                          join_date="25 mai 2025",
                          phone="Non renseigné",
                          location="Tunisie",
                          password_changed="20 juin 2025",
                          twofa_enabled=False,
                          alert=alert,
                          recommendations=recommendations,
                          six_day_weather=six_day_weather)

def get_latest_weather():
    # Replace with real data retrieval logic if available
    return {"temperature": 22, "humidity": 50, "pressure": 1013}

def get_six_day_forecast():
    """Retourne les prévisions des 6 prochains jours avec un format adapté pour le chatbot"""
    # Récupération des données via l'API existante
    forecast_data = get_6_day_weather()
    
    # S'il n'y a pas de données, retourner des données factices
    if not forecast_data:
        return [
            {"date": "Monday 26 June", "temp_max": 25},
            {"date": "Tuesday 27 June", "temp_max": 24},
            {"date": "Wednesday 28 June", "temp_max": 26},
            {"date": "Thursday 29 June", "temp_max": 27},
            {"date": "Friday 30 June", "temp_max": 23},
            {"date": "Saturday 1 July", "temp_max": 22}
        ]
    
    # Sinon, formater les données pour le chatbot (6 jours maximum)
    formatted_data = []
    for day in forecast_data[:6]:  # Limiter à 6 jours
        formatted_data.append({
            "date": day["date"],
            "temp_max": day["temp_max"],
            "precipitation": day.get("precipitation", "N/A"),
            "humidity": day.get("humidity", "N/A"),
            "pressure": day.get("pressure", "N/A")
        })
    
    return formatted_data

def get_recommendations():
    """Retourne des recommandations météo aléatoires pour le chatbot"""
    recommandations = [
        "N'oubliez pas votre parapluie si vous sortez en soirée, des averses sont prévues.",
        "La journée est idéale pour des activités en plein air, profitez du beau temps !",
        "Pensez à vous hydrater régulièrement avec les températures élevées d'aujourd'hui.",
        "Une veste légère est recommandée pour ce soir, les températures vont baisser.",
        "Protégez-vous du soleil avec un chapeau et de la crème solaire si vous sortez en milieu de journée.",
        "Le vent sera assez fort aujourd'hui, sécurisez les objets légers sur votre terrasse ou balcon.",
        "Conditions parfaites pour faire sécher le linge en extérieur aujourd'hui !",
        "Une journée idéale pour une balade à vélo ou une course à pied matinale.",
        "Les allergiques aux pollens devraient limiter les activités extérieures prolongées aujourd'hui.",
        "Prévoyez des vêtements chauds pour ce soir, la température va considérablement baisser."
    ]
    
    return random.choice(recommandations)

def chatbot_answer(query):
    query = query.lower()
    # Handle "tomorrow"/"tommorrow"/"demain": fetch forecast for tomorrow
    if any(word in query for word in ["tomorrow", "tommorrow", "demain"]):
        forecast = get_6_day_weather()
        if forecast:
            tomorrow = datetime.now() + timedelta(days=1)
            for f in forecast:
                if f["date_obj"].date() == tomorrow.date():
                    if "demain" in query:
                        return (f"Pour {f['date']}: la température maximale sera de {f['temp_max']}°C, "
                                f"les précipitations seront de {f.get('precipitation', 'N/A')} mm, l'humidité de {f.get('humidity', 'N/A')}%, "
                                f"et la pression atmosphérique de {f.get('pressure', 'N/A')} hPa.")
                    else:
                        return (f"For {f['date']}: maximum temperature is {f['temp_max']}°C, "
                                f"precipitation is {f.get('precipitation', 'N/A')} mm, humidity is {f.get('humidity', 'N/A')}%, "
                                f"and pressure is {f.get('pressure', 'N/A')} hPa.")
        return "Désolé, je n'ai pas pu récupérer les prévisions pour demain." if "demain" in query else "Sorry, I couldn't retrieve the forecast for tomorrow."
    # Check if the query mentions a weekday to return that day's forecast
    weekday_en = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    weekday_fr = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
    if any(day in query for day in weekday_en + weekday_fr):
        forecast = get_6_day_weather()
        for f in forecast:
            day_name_lower = f["date"].lower()
            if any(day in day_name_lower for day in weekday_en + weekday_fr):
                is_french = any(day in query for day in weekday_fr)
                if is_french:
                    return (f"Pour {f['date']}: la température maximale sera de {f['temp_max']}°C, "
                            f"les précipitations seront de {f.get('precipitation', 'N/A')} mm, l'humidité de {f.get('humidity', 'N/A')}%, "
                            f"et la pression atmosphérique de {f.get('pressure', 'N/A')} hPa.")
                else:
                    return (f"For {f['date']}: maximum temperature is {f['temp_max']}°C, "
                            f"precipitation is {f.get('precipitation', 'N/A')} mm, humidity is {f.get('humidity', 'N/A')}%, "
                            f"and pressure is {f.get('pressure', 'N/A')} hPa.")
    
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
    elif any(word in query for word in ["weather", "current weather", "météo", "temperature", "température"]):
        weather = get_latest_weather()
        if any(word in query for word in ["météo", "température"]):
            return (f"<strong>Météo actuelle :</strong><br>"
                    f"🌡️ Température: {weather['temperature']}°C<br>"
                    f"💧 Humidité: {weather['humidity']}%<br>"
                    f"🔄 Pression: {weather['pressure']} hPa")
        else:
            return (f"<strong>Current Weather:</strong><br>"
                    f"🌡️ Temperature: {weather['temperature']}°C<br>"
                    f"💧 Humidity: {weather['humidity']}%<br>"
                    f"🔄 Pressure: {weather['pressure']} hPa")
    
    # Forecast queries (general)
    elif any(word in query for word in ["forecast", "prévisions", "previsions", "six day", "semaine"]):
        forecast = get_six_day_forecast()
        forecast_text = "<strong>Prévisions sur 6 jours :</strong><br>" if any(word in query for word in ["prévisions", "previsions", "semaine"]) else "<strong>6-day forecast:</strong><br>"
        
        for day in forecast:
            emoji = "☀️"  # Default sunny
            temp = day['temp_max']
            
            # Simple emoji logic based on temperature
            if temp < 5:
                emoji = "❄️"  # Cold
            elif temp < 15:
                emoji = "☁️"  # Cool/cloudy
            elif temp < 25:
                emoji = "⛅"  # Mild/partly cloudy
            elif temp < 30:
                emoji = "☀️"  # Warm/sunny
            else:
                emoji = "🔥"  # Hot
                
            forecast_text += f"{emoji} {day['date']}: {day['temp_max']}°C<br>"
            
        return forecast_text
    
    # Recommendations queries
    elif any(word in query for word in ["recommendation", "advice", "conseil", "conseils", "tips", "recommandation"]):
        rec = get_recommendations()
        is_french = any(word in query for word in ["conseil", "conseils", "recommandation"])
        
        if is_french:
            return f"<strong>Recommandation du jour :</strong><br>🔍 {rec}"
        else:
            return f"<strong>Daily Recommendation:</strong><br>🔍 {rec}"
    
    # Query about user's name
    elif any(word in query for word in ["my name", "mon nom"]):
        if "mon nom" in query:
            return "Je n'ai pas encore votre nom. Veuillez me le communiquer, s'il vous plaît."
        else:
            return "I do not have your name on record. Please provide it at your convenience."
    # Joke response (formal version)
    elif any(word in query for word in ["joke", "blague", "funny", "humour", "rire"]):
        if any(word in query for word in ["blague", "rire"]):
            jokes_fr = [
                "Pourquoi les plongeurs plongent-ils toujours en arrière et jamais en avant ? Parce que sinon, ils tomberaient dans le bateau !",
                "Quel est le comble pour un météorologue ? Avoir la tête dans les nuages !",
                "Pourquoi dit-on que les nuages ne savent pas nager ? Parce qu'ils coulent toujours !",
                "Quelle est la fête préférée des météorologues ? Noël, car ils peuvent enfin prévoir du temps des cendres !",
                "Comment appelle-t-on un chat tombé dans un pot de peinture le jour de Noël ? Un chat-peint de Noël !"
            ]
            return f"<strong>Voici une blague :</strong><br>😄 {random.choice(jokes_fr)}"
        else:
            jokes_en = [
                "Why don't scientists trust atoms? Because they make up everything!",
                "What's a meteorologist's favorite game? The rain-bow!",
                "How does a weather forecaster stay cool? They use their fans!",
                "What did one raindrop say to the other? Two's company, but three's a cloud!",
                "Why did the scarecrow win an award? Because he was outstanding in his field!"
            ]
            return f"<strong>Here's a joke:</strong><br>😄 {random.choice(jokes_en)}"
    
    # Aide ou commandes disponibles
    elif any(word in query for word in ["help", "aide", "commandes", "commands", "que sais-tu", "what do you know"]):
        if any(word in query for word in ["aide", "que sais-tu"]):
            return ("<strong>Voici ce que vous pouvez me demander :</strong><br>"
                    "• La météo actuelle<br>"
                    "• Les prévisions pour demain<br>"
                    "• Les prévisions pour un jour spécifique (ex: lundi)<br>"
                    "• Les prévisions sur 6 jours<br>"
                    "• Des recommandations<br>"
                    "• Une blague<br>")
        else:
            return ("<strong>Here's what you can ask me:</strong><br>"
                    "• Current weather<br>"
                    "• Forecast for tomorrow<br>"
                    "• Forecast for a specific day (e.g., Monday)<br>"
                    "• 6-day forecast<br>"
                    "• Recommendations<br>"
                    "• A joke<br>")
    
    # Formal fallback response
    else:
        return ("Je suis désolé, je n'ai pas compris votre question. Pourriez-vous la reformuler, s'il vous plaît ?<br>"
                "Vous pouvez demander <strong>\"aide\"</strong> pour voir les commandes disponibles.")

@app.route("/chatbot")
def chatbot_route():
    query = request.args.get("query", "")
    if query:
        answer = chatbot_answer(query)
        return answer
    return "No query provided", 400

@app.route("/theme-preview/<theme>")
def theme_preview(theme):
    """Renvoie l'aperçu HTML du thème demandé comme image"""
    if theme in ["modern", "minimalist", "classic"]:
        try:
            with open(f"static/icons/{theme}-preview.html", "r", encoding="utf-8") as f:
                html_content = f.read()
            return html_content
        except UnicodeDecodeError:
            # Fallback en cas d'erreur de décodage
            return f"""
            <!DOCTYPE html>
            <html>
            <head>
              <meta charset="UTF-8">
              <style>
                body {{ 
                  margin: 0; padding: 0; 
                  display: flex; justify-content: center; align-items: center;
                  height: 200px; 
                  background: linear-gradient(45deg, #3498db, #9b59b6);
                  color: white; font-family: Arial; text-align: center;
                }}
                h2 {{ font-size: 24px; }}
              </style>
            </head>
            <body>
              <h2>Thème {theme.capitalize()}</h2>
            </body>
            </html>
            """
    return "Thème non trouvé", 404

# -------------------------
# Fonctions météo
# -------------------------

def generate_current_weather():
    # Générer des valeurs de température plus réalistes pour la Tunisie
    # En juin, la température moyenne en Tunisie varie entre 22°C et 32°C
    month = datetime.now().month
    
    # Températures adaptées par saison
    if month in [12, 1, 2]:  # Hiver
        temperature = round(random.uniform(10, 20), 1)
    elif month in [3, 4, 5]:  # Printemps
        temperature = round(random.uniform(15, 25), 1)
    elif month in [6, 7, 8]:  # Été
        temperature = round(random.uniform(25, 35), 1)
    else:  # Automne
        temperature = round(random.uniform(18, 28), 1)
    
    # Ajustement pour l'heure de la journée
    hour = datetime.now().hour
    if 6 <= hour < 12:  # Matin
        temperature -= round(random.uniform(0, 3), 1)
    elif 12 <= hour < 18:  # Après-midi
        temperature += round(random.uniform(0, 2), 1)
    elif 18 <= hour < 22:  # Soir
        temperature -= round(random.uniform(0, 2), 1)
    else:  # Nuit
        temperature -= round(random.uniform(2, 5), 1)
    
    return {
        "temperature": temperature,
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

def get_weather_forecast(city="Tunisie", api_key=api_key):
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

def get_6_day_weather(city="Tunisie"):
    # Coordinates for Tunisie (default)
    latitude = 36.8065  # Tunis, la capitale de la Tunisie
    longitude = 10.1815
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        "timezone": "Africa/Tunis",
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
            # Traduire les jours en français
            jour_en_francais = {
                'Monday': 'Lundi',
                'Tuesday': 'Mardi',
                'Wednesday': 'Mercredi',
                'Thursday': 'Jeudi',
                'Friday': 'Vendredi',
                'Saturday': 'Samedi',
                'Sunday': 'Dimanche'
            }
            jour_en_anglais = date_obj.strftime('%A')
            jour = jour_en_francais.get(jour_en_anglais, jour_en_anglais)
            mois_en_francais = {
                'January': 'janvier',
                'February': 'février',
                'March': 'mars',
                'April': 'avril',
                'May': 'mai',
                'June': 'juin',
                'July': 'juillet',
                'August': 'août',
                'September': 'septembre',
                'October': 'octobre',
                'November': 'novembre',
                'December': 'décembre'
            }
            mois_en_anglais = date_obj.strftime('%B')
            mois = mois_en_francais.get(mois_en_anglais, mois_en_anglais)
            
            daily_data.append({
                "date": f"{jour_en_anglais} {date_obj.day} {mois}",  # Format pour la traduction dans le template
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
        recommendations.append("🕶 N'oubliez pas vos lunettes de soleil pour protéger vos yeux.")
        recommendations.append("👕 Privilégiez des vêtements légers et de couleur claire.")
    elif weather_data["temperature"] > 25:
        recommendations.append("🌤 Temps agréable mais chaud, pensez à vous hydrater.")
        recommendations.append("🧴 Une protection solaire est recommandée.")
        recommendations.append("🥤 Emportez une bouteille d'eau pour vos déplacements.")
    elif weather_data["temperature"] < 10:
        recommendations.append("🧥 Portez une veste chaude.")
        recommendations.append("🧣 N'oubliez pas une écharpe pour vous protéger du froid.")
        recommendations.append("🧤 Des gants peuvent être nécessaires, surtout le matin.")
        recommendations.append("☕ Une boisson chaude est recommandée pour se réchauffer.")
    elif weather_data["temperature"] < 15:
        recommendations.append("🧥 Prévoyez une veste ou un pull, les températures sont fraîches.")
        recommendations.append("🌡 Attention aux variations de température au cours de la journée.")
    else:
        recommendations.append("👕 Portez des vêtements légers et confortables.")
        recommendations.append("🌡 Température modérée, journée agréable en perspective.")

    # Humidity-based recommendations
    if weather_data["humidity"] > 80:
        recommendations.append("☔ Prenez un parapluie, l'humidité est élevée.")
        recommendations.append("💦 L'air est très humide, évitez les activités physiques intenses.")
        recommendations.append("👟 Portez des chaussures imperméables si vous sortez.")
    elif weather_data["humidity"] > 70:
        recommendations.append("💧 Taux d'humidité élevé, risque de pluie dans la journée.")
        recommendations.append("🌂 Avoir un parapluie à portée de main est conseillé.")
    elif weather_data["humidity"] < 40:
        recommendations.append("💧 Utilisez une crème hydratante pour éviter la sécheresse de la peau.")
        recommendations.append("👄 Pensez à hydrater vos lèvres, l'air est sec.")
        recommendations.append("👃 Un humidificateur peut être utile si vous êtes sensible à l'air sec.")
    elif weather_data["humidity"] < 30:
        recommendations.append("🚰 Buvez beaucoup d'eau, l'air est très sec aujourd'hui.")
        recommendations.append("👁 Attention aux irritations des yeux dues à la sécheresse de l'air.")

    # Pressure-based recommendations
    if weather_data["pressure"] < 1000:
        recommendations.append("⚠️ La pression est basse, soyez attentif si vous êtes sensible aux changements météorologiques.")
        recommendations.append("🤕 Si vous êtes sujet aux migraines, prenez vos précautions.")
        recommendations.append("🛌 Accordez-vous des moments de repos si vous ressentez de la fatigue.")
    elif weather_data["pressure"] < 1010:
        recommendations.append("🌦 Pression atmosphérique basse, le temps pourrait changer rapidement.")
        recommendations.append("🧠 Certaines personnes peuvent ressentir des maux de tête légers.")
    elif weather_data["pressure"] > 1020:
        recommendations.append("🌬️ La pression est élevée, profitez d'une météo stable.")
        recommendations.append("☀️ Conditions favorables pour des activités en plein air.")
        recommendations.append("🚶‍♀️ Idéal pour une promenade ou une randonnée.")
    elif weather_data["pressure"] > 1015:
        recommendations.append("🌈 Pression atmosphérique favorable, beau temps en perspective.")
        recommendations.append("📸 Bonnes conditions pour prendre des photos en extérieur.")

    # Recommandations sur les activités selon la saison
    month = datetime.now().month
    if month in [6, 7, 8]:  # Été
        recommendations.append("🏊 C'est la saison idéale pour profiter de la plage ou de la piscine.")
        recommendations.append("🍦 N'oubliez pas de vous rafraîchir avec une glace !")
    elif month in [9, 10, 11]:  # Automne
        recommendations.append("🍂 Profitez des couleurs de l'automne pour une balade en nature.")
        recommendations.append("☕ C'est la saison parfaite pour déguster un thé chaud.")
    elif month in [12, 1, 2]:  # Hiver
        recommendations.append("🧣 Couvrez-vous bien avant de sortir.")
        recommendations.append("🍲 Un plat chaud sera parfait pour se réchauffer.")
    elif month in [3, 4, 5]:  # Printemps
        recommendations.append("🌸 C'est la saison des fleurs, idéale pour des promenades en plein air.")
        recommendations.append("🚴 Conditions idéales pour faire du vélo ou du jogging.")

    # Limiter à maximum 5 recommandations pour ne pas surcharger l'interface
    if len(recommendations) > 5:
        # Mélanger les recommandations pour de la variété
        random.shuffle(recommendations)
        return recommendations[:5]
    return recommendations

# -------------------------
# Lancement
# -------------------------

if __name__ == '__main__':
    app.run(debug=True)
