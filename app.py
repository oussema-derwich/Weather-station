
from queue import Full
from flask import Flask, render_template, request, redirect, session, jsonify, url_for, Response, flash, make_response
from flask_pymongo import PyMongo
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import random
import requests
import csv
import io
import pyotp
import qrcode
from io import BytesIO
from base64 import b64encode
import urllib3
from PIL import Image
import locale

app = Flask(__name__)
app.secret_key = "cle_secrete_pour_sessions"

# Configuration pour rendre les cookies de session non permanents
app.config['SESSION_COOKIE_PERMANENT'] = False
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_HTTPONLY'] = True

# Configuration MongoDB
app.config["MONGO_URI"] = "mongodb://localhost:27017/meteo"
mongo = PyMongo(app)

# Clé API OpenWeatherMap
api_key = "478e8164724018857dcbfa6c8e0b1b50"

# Désactiver les avertissements SSL (pour le développement uniquement)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Fonction pour obtenir l'utilisateur actuel
def get_current_user():
    if 'username' not in session:
        return None
    return mongo.db.users.find_one({"username": session['username']})

# Fonction pour valider le mot de passe
def validate_password(user, password):
    return user and check_password_hash(user["password"], password)

# Fonction pour mettre à jour le mot de passe
def update_password(user, new_password):
    hashed_password = generate_password_hash(new_password)
    mongo.db.users.update_one(
        {"username": user["username"]},
        {"$set": {
            "password": hashed_password,
            "last_password_change": datetime.now()
        }}
    )

# Routes
@app.route('/raspberry/info', methods=['POST'])
def raspberry_post_info():
    try:
        data = request.get_json()
        if not data:
            return jsonify({"success": False, "message": "Aucune donnée reçue"}), 400

        temperature = data.get("temperature")
        humidity = data.get("humidity")
        pressure = data.get("pressure")

        if temperature is None or humidity is None or pressure is None:
            return jsonify({"success": False, "message": "Données incomplètes (temperature, humidity, pressure requis)"}), 400

        record = {
            "temperature": float(temperature),
            "humidity": float(humidity),
            "pressure": float(pressure),
            "timestamp": datetime.now()
        }
        mongo.db.raspberry.insert_one(record)
        return jsonify({"success": True, "message": "Données enregistrées", "data": record})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500

@app.route('/raspberry/info', methods=['GET'])
def raspberry_get_latest():
    try:
        latest = mongo.db.raspberry.find_one(sort=[("timestamp", -1)])
        if not latest:
            return jsonify({"success": False, "message": "Aucune donnée trouvée"}), 404
        latest["timestamp"] = latest["timestamp"].isoformat()
        return jsonify({"success": True, "data": latest})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500

@app.route('/')
def index():
    print(f"Session username: {session.get('username')}")
    if 'username' in session:
        print("Utilisateur connecté, redirection vers dashboard")
        return redirect(url_for('dashboard'))
    print("Aucun utilisateur connecté, redirection vers login")
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET' and 'username' in session:
        print("Session active détectée lors de l'accès à /login, redirection vers dashboard")
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = mongo.db.users.find_one({"username": username})
        if user and check_password_hash(user["password"], password):
            if user.get('totp_secret'):
                session['2fa_pending'] = username
                return redirect(url_for('verify_2fa'))
            session['username'] = username
            flash("Connexion réussie.", "success")
            print(f"Connexion réussie pour {username}, redirection vers dashboard")
            return redirect(url_for('dashboard'))
        flash("Identifiants invalides", "error")
        print("Échec de la connexion : identifiants invalides")
    return render_template("login.html")

@app.route('/enable_2fa', methods=['GET', 'POST'])
def enable_2fa():
    user = get_current_user()
    if not user:
        flash('Utilisateur non trouvé.', 'error')
        return redirect(url_for('profile'))

    if request.method == 'POST':
        code = request.form.get('code')
        totp = pyotp.TOTP(user.get('2fa_secret'))
        if totp.verify(code):
            mongo.db.users.update_one({"username": session['username']}, {"$set": {"2fa_enabled": True}})
            flash('Authentification à deux facteurs activée avec succès.', 'success')
            return redirect(url_for('profile'))
        else:
            flash('Code incorrect. Veuillez réessayer.', 'error')

    secret = pyotp.random_base32()
    mongo.db.users.update_one({"username": session['username']}, {"$set": {"2fa_secret": secret}})
    otp_uri = pyotp.TOTP(secret).provisioning_uri(user['email'], issuer_name="MétéoSense")
    qr = qrcode.QRCode()
    qr.add_data(otp_uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    qr_code_data = b64encode(buf.getvalue()).decode('utf-8')

    return render_template('verify_2fa.html', qr_code_data=qr_code_data)

@app.route('/disable_2fa', methods=['POST'])
def disable_2fa():
    user = get_current_user()
    if not user:
        return jsonify({'success': False, 'message': 'Utilisateur non trouvé.'})

    mongo.db.users.update_one({"username": session['username']}, {"$set": {"2fa_enabled": False, "2fa_secret": None}})
    return jsonify({'success': True, 'message': 'Authentification à deux facteurs désactivée.'})

@app.route('/verify_2fa', methods=['GET', 'POST'])
def verify_2fa():
    if '2fa_pending' not in session:
        return redirect(url_for('login'))
    user = mongo.db.users.find_one({"username": session['2fa_pending']})
    if not user or '2fa_secret' not in user:
        flash("Erreur : utilisateur ou secret TOTP introuvable.", "error")
        return redirect(url_for('login'))
    totp = pyotp.TOTP(user['2fa_secret'])
    if request.method == 'POST':
        code_saisi = request.form.get('code')
        if totp.verify(code_saisi):
            session['username'] = session.pop('2fa_pending')
            flash("Connexion réussie.", "success")
            return redirect(url_for('dashboard'))
        flash("Code incorrect.", "error")
    return render_template("verify_2fa.html")

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        phone = request.form.get('phone', '')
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
            "phone": phone,
            "created_at": datetime.now(),
            "last_password_change": datetime.now(),
            "2fa_enabled": False
        })
        flash("Inscription réussie. Connectez-vous.", "success")
        return redirect(url_for('login'))
    return render_template("register.html")

@app.route('/logout')
def logout():
    session.pop('username', None)
    session.pop('2fa_pending', None)
    flash("Déconnexion réussie.", "success")
    print("Utilisateur déconnecté, redirection vers login")
    response = make_response(redirect(url_for('login')))
    response.set_cookie('session', '', expires=0)
    return response

@app.route('/dashboard')
def dashboard():
    if 'username' not in session:
        print("Aucun utilisateur connecté, redirection vers login depuis /dashboard")
        return redirect(url_for('login'))

    # Récupérer les données du BME280
    latest = mongo.db.raspberry.find_one(sort=[("timestamp", -1)]) or {}

    # Calculer la tendance de température
    trend_info = "+0°C depuis 1h"
    if latest and 'temperature' in latest:
        one_hour_ago = datetime.now() - timedelta(hours=1)
        previous = mongo.db.raspberry.find_one(
            {"timestamp": {"$lte": one_hour_ago}},
            sort=[("timestamp", -1)]
        )
        if previous and 'temperature' in previous:
            temp_diff = latest['temperature'] - previous['temperature']
            trend_info = f"{ '+' if temp_diff >= 0 else '' }{temp_diff:.1f}°C depuis 1h"

    # Récupérer windSpeed, uvIndex et weathercode depuis Open-Meteo
    latitude = 36.8065  # Tunis
    longitude = 10.1815
    url = f"https://api.open-meteo.com/v1/forecast?latitude={latitude}&longitude={longitude}&current_weather=true&current=windspeed_10m,uv_index,weathercode"
    try:
        response = requests.get(url, verify=False)
        response.raise_for_status()
        weather_data = response.json().get('current_weather', {})
        latest['windSpeed'] = weather_data.get('windspeed', 12)
        latest['uvIndex'] = weather_data.get('uv_index', 5)
        latest['weathercode'] = weather_data.get('weathercode', 0)
    except Exception as e:
        print(f"Erreur lors de la récupération des données Open-Meteo : {e}")
        latest['windSpeed'] = 12
        latest['uvIndex'] = 5
        latest['weathercode'] = 0

    # Sauvegarder dans l'historique
    if latest and all(key in latest for key in ["temperature", "humidity", "pressure"]):
        save_to_history(latest)

    alert = check_alert(latest) if latest else []
    forecast = get_weather_forecast()
    recommendations = generate_recommendations(latest) if latest else []
    six_day_weather = get_6_day_weather()

    response = make_response(render_template("dashboard.html",
                                            username=session['username'],
                                            latest=latest,
                                            alert=alert,
                                            forecast=forecast,
                                            recommendations=recommendations,
                                            six_day_weather=six_day_weather,
                                            trend_info=trend_info))
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, proxy-revalidate, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

@app.route('/history')
def history():
    if 'username' not in session:
        return redirect(url_for('login'))

    last_7_days = list(mongo.db.history.find().sort("timestamp", -1).limit(7))

    history_stats = {
        'temp_avg': None,
        'temp_max': None,
        'temp_min': None,
        'humidity_avg': None,
        'humidity_max': None,
        'humidity_min': None,
        'pressure_avg': None,
        'pressure_max': None,
        'pressure_min': None
    }

    if last_7_days:
        temperatures = [record['temperature'] for record in last_7_days if 'temperature' in record]
        humidities = [record['humidity'] for record in last_7_days if 'humidity' in record]
        pressures = [record['pressure'] for record in last_7_days if 'pressure' in record]

        if temperatures:
            history_stats['temp_avg'] = sum(temperatures) / len(temperatures)
            history_stats['temp_max'] = max(temperatures)
            history_stats['temp_min'] = min(temperatures)
        if humidities:
            history_stats['humidity_avg'] = sum(humidities) / len(humidities)
            history_stats['humidity_max'] = max(humidities)
            history_stats['humidity_min'] = min(humidities)
        if pressures:
            history_stats['pressure_avg'] = sum(pressures) / len(pressures)
            history_stats['pressure_max'] = max(pressures)
            history_stats['pressure_min'] = min(pressures)

    latest = mongo.db.history.find_one(sort=[("timestamp", -1)]) or {}

    return render_template("history.html",
                           username=session['username'],
                           history_stats=history_stats,
                           history=last_7_days,
                           latest=latest)

@app.route('/export_csv')
def export_csv():
    if 'username' not in session:
        return redirect(url_for('login'))

    records = mongo.db.history.find().sort("timestamp", -1)
    si = io.StringIO()
    cw = csv.writer(si)
    cw.writerow(["Date", "Température (°C)", "Humidité (%)", "Pression (hPa)"])

    for r in records:
        date_val = r.get("timestamp")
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
        flash("Utilisateur non trouvé.", "error")
        return redirect(url_for('login'))

    user['created_at'] = user.get('created_at', datetime.now()).strftime('%d/%m/%Y')
    devices = list(mongo.db.devices.find({"user_id": user["_id"]})) or []
    preferences = mongo.db.preferences.find_one({"user_id": user["_id"]}) or {
        "user_id": user["_id"],
        "language": "Français",
        "notifications_enabled": True
    }
    mongo.db.preferences.update_one(
        {"user_id": user["_id"]},
        {"$set": preferences},
        upsert=True
    )
    privacy_settings = mongo.db.privacy.find_one({"user_id": user["_id"]}) or {
        "user_id": user["_id"],
        "data_sharing_enabled": False,
        "data_retention_policy": "30 jours"
    }
    mongo.db.privacy.update_one(
        {"user_id": user["_id"]},
        {"$set": privacy_settings},
        upsert=True
    )
    security_settings = {
        "last_password_change": user.get("last_password_change", datetime.now()).strftime('%d/%m/%Y'),
        "2fa_enabled": user.get("2fa_enabled", False)
    }
    latest = mongo.db.raspberry.find_one(sort=[("timestamp", -1)]) or {}
    now = datetime.now()
    jour = now.strftime('%A')

    return render_template(
        "profile.html",
        username=session['username'],
        user=user,
        devices=devices,
        privacy_settings=privacy_settings,
        preferences=preferences,
        security_settings=security_settings,
        latest=latest,
        now=now,
        jour=jour
    )

@app.route('/settings', methods=['GET', 'POST'])
def settings():
    if 'username' not in session:
        return redirect(url_for('login'))

    user = get_current_user()
    if not user:
        flash("Utilisateur non trouvé.", "error")
        return redirect(url_for('login'))

    preferences = mongo.db.preferences.find_one({"user_id": user["_id"]}) or {
        "user_id": user["_id"],
        "language": "Français",
        "notifications_enabled": True
    }

    if request.method == 'POST':
        language = request.form.get('language')
        notifications_enabled = request.form.get('notifications_enabled') == 'on'
        mongo.db.preferences.update_one(
            {"user_id": user["_id"]},
            {"$set": {
                "language": language,
                "notifications_enabled": notifications_enabled
            }},
            upsert=True
        )
        flash("Paramètres mis à jour avec succès.", "success")
        return redirect(url_for('settings'))

    return render_template(
        "settings.html",
        username=session['username'],
        user=user,
        preferences=preferences
    )

@app.route('/update_preferences', methods=['POST'])
def update_preferences():
    if 'username' not in session:
        return jsonify({'success': False, 'message': 'Non authentifié.'}), 401

    user = get_current_user()
    if not user:
        return jsonify({'success': False, 'message': 'Utilisateur non trouvé.'}), 404

    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'message': 'Aucune donnée fournie.'}), 400

    update_data = {}
    if 'language' in data:
        update_data['language'] = data['language']
    if 'notifications_enabled' in data:
        update_data['notifications_enabled'] = data['notifications_enabled']
    if 'data_sharing_enabled' in data:
        mongo.db.privacy.update_one(
            {"user_id": user["_id"]},
            {"$set": {"data_sharing_enabled": data['data_sharing_enabled']}},
            upsert=True
        )

    if update_data:
        mongo.db.preferences.update_one(
            {"user_id": user["_id"]},
            {"$set": update_data},
            upsert=True
        )

    return jsonify({'success': True, 'message': 'Préférences mises à jour.'})

@app.route('/disconnect_device', methods=['POST'])
def disconnect_device():
    if 'username' not in session:
        return jsonify({'success': False, 'message': 'Non authentifié.'}), 401

    user = get_current_user()
    if not user:
        return jsonify({'success': False, 'message': 'Utilisateur non trouvé.'}), 404

    data = request.get_json()
    device_id = data.get('device_id')
    if not device_id:
        return jsonify({'success': False, 'message': 'ID de l\'appareil manquant.'}), 400

    result = mongo.db.devices.delete_one({"_id": device_id, "user_id": user["_id"]})
    if result.deleted_count:
        return jsonify({'success': True, 'message': 'Appareil déconnecté.'})
    return jsonify({'success': False, 'message': 'Appareil non trouvé.'}), 404

@app.route('/delete_data', methods=['POST'])
def delete_data():
    if 'username' not in session:
        return jsonify({'success': False, 'message': 'Non authentifié.'}), 401

    user = get_current_user()
    if not user:
        return jsonify({'success': False, 'message': 'Utilisateur non trouvé.'}), 404

    mongo.db.users.delete_one({"username": session['username']})
    mongo.db.devices.delete_many({"user_id": user["_id"]})
    mongo.db.preferences.delete_one({"user_id": user["_id"]})
    mongo.db.privacy.delete_one({"user_id": user["_id"]})
    session.pop('username', None)
    return jsonify({'success': True, 'message': 'Données supprimées. Vous serez déconnecté.'})

@app.route('/api/history', methods=['GET'])
def fetch_history():
    date_range = request.args.get('date_range', 'month')
    data_type = request.args.get('data_type', 'all')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    query = {}
    if date_range == 'custom' and start_date and end_date:
        query['timestamp'] = {
            '$gte': datetime.strptime(start_date, '%Y-%m-%d'),
            '$lte': datetime.strptime(end_date, '%Y-%m-%d')
        }
    elif date_range == 'day':
        query['timestamp'] = {'$gte': datetime.now() - timedelta(days=1)}
    elif date_range == 'week':
        query['timestamp'] = {'$gte': datetime.now() - timedelta(days=7)}
    elif date_range == 'month':
        query['timestamp'] = {'$gte': datetime.now() - timedelta(days=30)}
    elif date_range == 'year':
        query['timestamp'] = {'$gte': datetime.now() - timedelta(days=365)}

    if data_type != 'all':
        query[data_type] = {'$exists': True}

    history_data = list(mongo.db.history.find(query))
    return jsonify(history_data)

@app.route('/api/weather_history', methods=['GET'])
def weather_history():
    period = request.args.get('period', 'day')
    now = datetime.now()
    if period == 'day':
        start_time = now - timedelta(hours=24)
    elif period == 'week':
        start_time = now - timedelta(days=7)
    elif period == 'month':
        start_time = now - timedelta(days=30)
    else:
        start_time = now - timedelta(hours=24)

    history_data = list(mongo.db.raspberry.find(
        {"timestamp": {"$gte": start_time}},
        sort=[("timestamp", 1)]
    ))

    return jsonify([{
        "timestamp": record["timestamp"].isoformat(),
        "temperature": record["temperature"],
        "humidity": record["humidity"],
        "pressure": record["pressure"]
    } for record in history_data])

@app.route('/api/export', methods=['GET'])
def export_data():
    date_range = request.args.get('date_range', 'month')
    data_type = request.args.get('data_type', 'all')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    query = {}
    if date_range == 'custom' and start_date and end_date:
        query['timestamp'] = {
            '$gte': datetime.strptime(start_date, '%Y-%m-%d'),
            '$lte': datetime.strptime(end_date, '%Y-%m-%d')
        }
    elif date_range == 'day':
        query['timestamp'] = {'$gte': datetime.now() - timedelta(days=1)}
    elif date_range == 'week':
        query['timestamp'] = {'$gte': datetime.now() - timedelta(days=7)}
    elif date_range == 'month':
        query['timestamp'] = {'$gte': datetime.now() - timedelta(days=30)}
    elif date_range == 'year':
        query['timestamp'] = {'$gte': datetime.now() - timedelta(days=365)}

    if data_type != 'all':
        query[data_type] = {'$exists': True}

    history_data = list(mongo.db.history.find(query))

    csv_data = "Date,Heure,Température,Humidité,Pression,Précipitations\n"
    for record in history_data:
        csv_data += f"{record['timestamp'].strftime('%d/%m/%Y')},{record['timestamp'].strftime('%H:%M')},{record.get('temperature', 'N/A')},{record.get('humidity', 'N/A')},{record.get('pressure', 'N/A')},{record.get('precipitation', 'N/A')}\n"

    response = make_response(csv_data)
    response.headers['Content-Disposition'] = 'attachment; filename=historique_meteo.csv'
    response.headers['Content-Type'] = 'text/csv'
    return response

@app.route('/maps')
def maps():
    if 'username' not in session:
        return redirect(url_for('login'))

    latest = mongo.db.raspberry.find_one(sort=[("timestamp", -1)]) or {}
    return render_template('maps.html', username=session['username'], latest=latest)

@app.route('/weather/<city>')
def weather(city):
    url = f"https://api.open-meteo.com/v1/forecast?latitude=48.8566&longitude=2.3522&current_weather=true"
    response = requests.get(url)
    if response.status_code == 200:
        weather_data = response.json()
        return weather_data
    else:
        return {"error": "Failed to fetch weather data"}, response.status_code

@app.route('/change_password', methods=['POST'])
def change_password():
    if 'username' not in session:
        return redirect(url_for('login'))

    current_password = request.form.get('current_password')
    new_password = request.form.get('new_password')
    confirm_password = request.form.get('confirm_password')

    if not current_password or not new_password or not confirm_password:
        flash('Tous les champs sont requis.', 'error')
        return redirect(url_for('profile'))

    if new_password != confirm_password:
        flash('Les mots de passe ne correspondent pas.', 'error')
        return redirect(url_for('profile'))

    user = get_current_user()
    if not user or not validate_password(user, current_password):
        flash('Mot de passe actuel incorrect.', 'error')
        return redirect(url_for('profile'))

    update_password(user, new_password)
    flash('Mot de passe mis à jour avec succès.', 'success')
    return redirect(url_for('profile'))

@app.route('/upload_avatar', methods=['POST'])
def upload_avatar():
    if 'username' not in session:
        return redirect(url_for('login'))

    user = get_current_user()
    if not user:
        flash("Utilisateur non trouvé.", "error")
        return redirect(url_for('profile'))

    if 'avatar' not in request.files:
        flash("Aucun fichier sélectionné.", "error")
        return redirect(url_for('profile'))

    avatar = request.files['avatar']
    if avatar.filename == '':
        flash("Nom de fichier invalide.", "error")
        return redirect(url_for('profile'))

    avatar_path = f"static/uploads/{user['username']}_avatar.png"
    avatar.save(avatar_path)

    mongo.db.users.update_one(
        {"username": session['username']},
        {"$set": {"avatar_url": url_for('static', filename=f"uploads/{user['username']}_avatar.png")}}
    )

    flash("Avatar mis à jour avec succès.", "success")
    return redirect(url_for('profile'))

@app.route('/update_profile', methods=['POST'])
def update_profile():
    if 'username' not in session:
        return redirect(url_for('login'))

    user = get_current_user()
    if not user:
        flash("Utilisateur non trouvé.", "error")
        return redirect(url_for('profile'))

    email = request.form.get('email')
    phone = request.form.get('phone')

    update_data = {}
    if email:
        update_data['email'] = email
    if phone:
        update_data['phone'] = phone

    if update_data:
        mongo.db.users.update_one(
            {"username": session['username']},
            {"$set": update_data}
        )
        flash("Profil mis à jour avec succès.", "success")
    else:
        flash("Aucune donnée à mettre à jour.", "error")

    return redirect(url_for('profile'))

@app.route('/about')
def about():
    if 'username' not in session:
        return redirect(url_for('login'))

    latest = mongo.db.raspberry.find_one(sort=[("timestamp", -1)]) or {}
    now = datetime.now()
    return render_template('about.html', username=session['username'], latest=latest, now=now)

@app.route("/chatbot")
def chatbot_route():
    query = request.args.get("query", "")
    if query:
        answer = chatbot_answer(query)
        return jsonify({"message": answer})
    return "No query provided", 400

# Fonctions météo
def generate_current_weather():
    latest = mongo.db.raspberry.find_one(sort=[("timestamp", -1)])
    if not latest:
        return {}
    return {
        "temperature": latest["temperature"],
        "humidity": latest["humidity"],
        "pressure": latest["pressure"],
        "timestamp": latest["timestamp"]
    }

def save_to_history(data):
    if data and all(key in data for key in ["temperature", "humidity", "pressure"]):
        mongo.db.history.insert_one({
            "temperature": data["temperature"],
            "humidity": data["humidity"],
            "pressure": data["pressure"],
            "timestamp": data.get("timestamp", datetime.now())
        })

def check_alert(data):
    alerts = []
    if not data:
        return alerts
    if data.get("temperature", 0) > 30:
        alerts.append("🌡️ Température élevée !")
    if data.get("humidity", 0) > 80:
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
    latitude = 48.8566
    longitude = 2.3522
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        "timezone": "Europe/Paris",
        "forecast_days": 7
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
                "date_obj": date_obj,
                "temp_max": data["daily"]["temperature_2m_max"][i],
                "temp_min": data["daily"]["temperature_2m_min"][i],
                "precipitation": data["daily"]["precipitation_sum"][i],
                "humidity": random.randint(30, 90),
                "pressure": random.randint(990, 1025)
            })
        return daily_data
    except Exception as e:
        print(f"Error fetching data from Open-Meteo API: {e}")
        return []

def generate_recommendations(weather_data):
    recommendations = []
    if not weather_data:
        return recommendations
    if weather_data.get("temperature", 0) > 30:
        recommendations.append("🌞 Portez une casquette et utilisez de la crème solaire.")
        recommendations.append("💧 Hydratez-vous régulièrement.")
    elif weather_data.get("temperature", 0) < 10:
        recommendations.append("🧥 Portez une veste chaude.")
        recommendations.append("🧣 N'oubliez pas une écharpe pour vous protéger du froid.")
    else:
        recommendations.append("👕 Portez des vêtements légers et confortables.")

    if weather_data.get("humidity", 0) > 80:
        recommendations.append("☔ Prenez un parapluie, l'humidité est élevée.")
    elif weather_data.get("humidity", 0) < 40:
        recommendations.append("💧 Utilisez une crème hydratante pour éviter la sécheresse de la peau.")

    if weather_data.get("pressure", 0) < 1000:
        recommendations.append("⚠️ La pression est basse, soyez attentif si vous êtes sensible aux changements météorologiques.")
    elif weather_data.get("pressure", 0) > 1020:
        recommendations.append("🌬️ La pression est élevée, profitez d'une météo stable.")

    return recommendations

def chatbot_answer(query):
    query = query.lower()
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
    weekday_en = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    if any(word in query for word in weekday_en):
        forecast = get_6_day_weather()
        if forecast:
            today = datetime.now()
            for f in forecast:
                if f["date_obj"].date() == today.date():
                    return ("Today, the maximum temperature will be {temp_max}°C, "
                            "with {precipitation} mm of precipitation expected."
                            .format(temp_max=f["temp_max"],
                                    precipitation=f.get("precipitation", "N/A")))
        return "Sorry, I couldn't retrieve today's forecast."
    if any(word in query for word in ["hey", "hello", "hi"]):
        return "Good day. How may I assist you?"
    elif any(word in query for word in ["salut", "bonjour"]):
        return "Bonjour. Comment puis-je vous assister?"
    elif any(phrase in query for phrase in ["how are you", "how you doing", "ça va", "comment ça va"]):
        if "ça va" in query or "comment ça va" in query:
            return "Je vais bien, merci. Et vous ?"
        else:
            return "I am well, thank you. How may I further assist you?"
    elif any(word in query for word in ["weather", "current weather", "météo"]):
        weather = mongo.db.raspberry.find_one(sort=[("timestamp", -1)])
        if not weather:
            return "Désolé, aucune donnée météo actuelle n'est disponible."
        if "météo" in query:
            return ("Actuellement, la température est de {}°C, l'humidité à {}% et la pression à {} hPa."
                    .format(weather['temperature'], weather['humidity'], weather['pressure']))
        else:
            return ("Currently, the temperature is {}°C, humidity at {}%, and pressure at {} hPa."
                    .format(weather['temperature'], weather['humidity'], weather['pressure']))
    elif any(word in query for word in ["forecast", "prévisions", "six day"]):
        forecast = get_six_day_forecast()
        forecast_text = "; ".join(["{}: {}°C".format(day['date'], day['temp_max']) for day in forecast])
        if "prévisions" in query:
            return "Les prévisions sur les six prochains jours sont les suivantes : {}.".format(forecast_text)
        else:
            return "Six-day forecast: {}.".format(forecast_text)
    elif any(word in query for word in ["recommendation", "advice", "conseil", "tips"]):
        rec = get_recommendations()
        if "conseil" in query:
            return "Veuillez suivre ce conseil : {}".format(rec)
        else:
            return "Recommendation: {}.".format(rec)
    elif any(word in query for word in ["my name", "mon nom"]):
        if "mon nom" in query:
            return "Je n'ai pas encore votre nom. Veuillez me le communiquer, s'il vous plaît."
        else:
            return "I do not have your name on record. Please provide it at your convenience."
    elif any(word in query for word in ["joke", "blague", "funny"]):
        if "blague" in query:
            return ("Voici une blague : Pourquoi les plongeurs plongent-ils toujours en arrière et jamais en avant ? "
                    "Parce que, dans ce cas, ils tomberaient dans le bateau.")
        else:
            return "Here is a joke: Why do scientists not trust atoms? Because they constitute everything."
    else:
        if any(word in query for word in ["quoi", "comment", "pourquoi", "quelle"]):
            return "Je suis désolé, je n'ai pas compris votre question. Pourriez-vous la reformuler, s'il vous plaît ?"
        else:
            return "I'm sorry, I did not understand your question. Could you please rephrase it?"

def get_latest_weather():
    return mongo.db.raspberry.find_one(sort=[("timestamp", -1)]) or {}

def get_six_day_forecast():
    return [
        {"date": "2025-06-19", "temp_max": 25, "temp_min": 18, "humidity": 60, "precipitation": 2},
        {"date": "2025-06-20", "temp_max": 24, "temp_min": 17, "humidity": 55, "precipitation": 1},
        {"date": "2025-06-21", "temp_max": 26, "temp_min": 19, "humidity": 65, "precipitation": 3},
        {"date": "2025-06-22", "temp_max": 27, "temp_min": 20, "humidity": 70, "precipitation": 4},
        {"date": "2025-06-23", "temp_max": 23, "temp_min": 16, "humidity": 50, "precipitation": 0},
        {"date": "2025-06-24", "temp_max": 22, "temp_min": 15, "humidity": 45, "precipitation": 0}
    ]

def get_recommendations():
    latest = mongo.db.raspberry.find_one(sort=[("timestamp", -1)]) or {}
    return generate_recommendations(latest)

# Filtre personnalisé pour formater les dates
@app.template_filter('datetime')
def datetime_filter(value, format='%Y-%m-%d %H:%M:%S'):
    if value == 'now':
        value = datetime.now()
    elif isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return None
    return value.strftime(format) if isinstance(value, datetime) else None

app.jinja_env.filters['datetime'] = datetime_filter

if __name__ == '__main__':
    app.run(debug=True)