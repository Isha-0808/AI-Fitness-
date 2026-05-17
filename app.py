from mailbox import Message
from apscheduler.schedulers.background import BackgroundScheduler
from flask import Flask, render_template, request, redirect, session
from flask import Flask, session, jsonify
from flask_session import Session
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
import random
import smtplib
from datetime import datetime, timedelta
from reportlab.platypus import SimpleDocTemplate, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
import time
import schedule
import os
import uuid
from werkzeug.utils import secure_filename
from email.mime.text import MIMEText
from email.header import Header
import google.generativeai as genai
import sqlite3


app = Flask(__name__)
app.secret_key = 'secret123'# ✅ session stable banane ke liye
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = False   # localhost pe False hi rakho


UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# folder auto create
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

    
# DATABASE CONNECTION
def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="isha082003",
        database="fitness_app"
    )


#==============================gemini========================
genai.configure(api_key="AIzaSyBFQkEOAOauTtP19bYYzOpx3tOuz_9eB-k")
def get_model():
    try:
        for m in genai.list_models():
            # This looks for models that support generating text
            if 'generateContent' in m.supported_generation_methods:
                print(f"✅ Success! Using model: {m.name}")
                return genai.GenerativeModel(m.name)
    except Exception as e:
        print(f"❌ Error listing models: {e}")
    
    # Emergency Fallback if list_models fails
    return genai.GenerativeModel('gemini-1.5-flash')

# Initialize the model
model = get_model()

@app.route('/chat', methods=['POST'])
def chat():
    try:
        data = request.json
        user_msg = data.get('message')
        print(f"User said: {user_msg}") # Check if this appears in terminal

        # Check if API Key is actually there
        if not user_msg:
            return jsonify({"reply": "Type something first! 😊"})

        # Calling Gemini
        response = model.generate_content(user_msg)
        
        if response.text:
            print(f"Gemini replied: {response.text}")
            return jsonify({"reply": response.text})
        else:
            return jsonify({"reply": "Gemini returned an empty response."})

    except Exception as e:
        print(f"ERROR: {e}") # This will tell you the REAL problem in terminal
        return jsonify({"reply": f"Error: {str(e)}"})
    

# =====================================EMAIL OTP FUNCTION===================================
def send_otp(email, otp):
    sender_email = "ftfitness00@gmail.com"
    sender_password = "hxgjqhdjvssbrzvr"

    subject = "OTP Verification"
    body = f"Welcome to Ishu Fitness\n Your OTP is: {otp}\n DO NOT SHARE OTP WITH ANYONE - TEAM Ft"
    message = f"Subject: {subject}\n\n{body}"
    

    server = smtplib.SMTP('smtp.gmail.com', 587)
    server.starttls()
    server.login(sender_email, sender_password)
    server.sendmail(sender_email, email, message)
    server.quit()

def send_alert_email(to_email, alert_msg, user_email):
    sender_email = "ftfitness00@gmail.com"
    sender_password = "hxgjqhdjvssbrzvr"

    subject = "Health Emergency Alert"

    body = f"""
Emergency Alert!

User: {user_email}

Abnormal Vitals Detected:
{alert_msg}

Please check immediately.
"""

    message = f"Subject: {subject}\n\n{body}"

    server = smtplib.SMTP('smtp.gmail.com', 587)
    server.starttls()
    server.login(sender_email, sender_password)
    server.sendmail(sender_email, to_email, message)
    server.quit()




# HOME
@app.route('/')
def home():
    return render_template("index.html")

# ================= OTP REGISTER FLOW =================

@app.route('/send_otp', methods=['GET','POST'])
def send_otp_route():
    name = request.form.get('name')
    email = request.form.get('email')
    password = generate_password_hash(request.form.get('password'))
    age = request.form.get('age')
    gender = request.form.get('gender')
    height = request.form.get('height')
    weight = request.form.get('weight')

    otp = str(random.randint(100000, 999999))

    session['otp'] = otp
    session['name'] = name
    session['email'] = email
    session['password'] = password
    session['age'] = age
    session['gender'] = gender
    session['height'] = height
    session['weight'] = weight

    send_otp(email, otp)
    print("OTP:", otp)

    return redirect('/otp')

@app.route('/otp')
def otp():
    return render_template('otp.html')

@app.route('/verify_otp', methods=['POST'])
def verify_otp():
    user_otp = request.form['otp']

    print("USER OTP:", user_otp)
    print("SESSION OTP:", session.get('otp'))

    # ✅ convert to string & strip spaces
    if str(user_otp).strip() == str(session.get('otp')).strip():

        db = get_db_connection()
        cursor = db.cursor()

        cursor.execute(
            "INSERT INTO users (name,email,password) VALUES (%s,%s,%s)",
            (session['name'], session['email'], session['password'])
        )
        db.commit()

        cursor.close()
        db.close()

        return redirect('/login')
    else:
        return "Wrong OTP"

# ================= LOGIN =================

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()

        cursor.close()
        db.close()

        if user and check_password_hash(user['password'], password):
            session.clear()
            session['email'] = user['email']

            print("LOGIN SESSION:", dict(session))
        
            return redirect('/vitals')
        else:
            return "Invalid Login ❌"

    return render_template("login.html")





# ================= REGISTER =================
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        gender = request.form['gender']
        age = request.form.get('age')
        height = request.form.get('height')
        weight = request.form.get('weight')
        blood = request.form.get('blood_group')
        family_email = request.form.get('family_email')

        password = generate_password_hash(request.form['password'])
        print(name, email, gender, age, height, weight, blood, family_email)
        try:
            db = get_db_connection()
            cursor = db.cursor()

            cursor.execute("""
                INSERT INTO users 
                (name, email, gender, age, height, weight, password, blood_group, family_email) 
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (name, email, gender, age, height, weight, password, blood, family_email))

            db.commit()

            cursor.close()
            db.close()

            return redirect('/login')

        except Exception as e:
            return f"Error: {e}"

    return render_template("register.html")






#==================Resend=================

@app.route('/resend_otp')
def resend_otp():
    otp = str(random.randint(100000, 999999))

    session['otp'] = otp

    send_otp(session['email'], otp)

    return redirect('/otp')








#=============activit==================
@app.route('/activity', methods=['GET', 'POST'])
def activity():

    # 🔐 session check
    if 'email' not in session:
        return redirect('/login')

    if request.method == 'POST':

        email = session.get('email')   # ✅ FIXED

        steps = request.form.get('steps')
        distance = request.form.get('distance')
        calories = request.form.get('calories')
        workout = request.form.get('workout')
        duration = request.form.get('duration')
        date = request.form.get('date')

        db = get_db_connection()
        cursor = db.cursor()

        cursor.execute(
            """INSERT INTO activity_data 
            (email, steps, distance, calories, workout_type, duration, date) 
            VALUES (%s,%s,%s,%s,%s,%s,%s)""",
            (email, steps, distance, calories, workout, duration, date)
        )

        db.commit()
        cursor.close()
        db.close()

        # 🔥 IMPORTANT FIX
        return redirect('/diet')

    return render_template('activity.html')






#========================diet==================================

@app.route('/diet', methods=['GET', 'POST'])
def diet():

    # 🔐 session check
    if 'email' not in session:
        return redirect('/login')

    if request.method == 'GET':
        return render_template('diet.html')

    elif request.method == 'POST':
        print("DIET ROUTE HIT")

        email = session.get('email')

        meal = request.form.get('meal')
        food = request.form.get('food')
        custom_food = request.form.get('custom_food')

        # 👉 custom food logic
        if food == 'other' and custom_food:
            food = custom_food

        db = get_db_connection()
        cursor = db.cursor()

        cursor.execute(
            "INSERT INTO diet_data (email, meal_type, food_item) VALUES (%s, %s, %s)",
            (email, meal, food)
        )

        db.commit()
        cursor.close()
        db.close()

        print("Saved & Redirecting to Dashboard")

        return redirect('/dashboard')   # ✅ CORRECT



#======================== Vitals Route===============================

@app.route('/vitals', methods=['GET', 'POST'])
def vitals():

    if 'email' not in session:
        return redirect('/login')

    if request.method == 'POST':
        email = session.get('email')

        heart = int(request.form.get('heart'))
        bp_raw = request.form.get('bp')   # input
        weight = request.form.get('weight')
        sleep = request.form.get('sleep')
        water = request.form.get('water')
        date = request.form.get('date')

        print("RAW BP:", bp_raw)  # 🔍 debug

        # ✅ SAFE BP PARSING
        bp_sys, bp_dia = None, None

        if bp_raw:
            bp = bp_raw.strip().replace(" ", "")

            if "/" in bp:
                parts = bp.split('/')
                if len(parts) == 2:
                    try:
                        bp_sys = int(parts[0])
                        bp_dia = int(parts[1])
                    except:
                        pass
            else:
                try:
                    bp_sys = int(bp)   # single value case
                except:
                    pass

        print("PARSED BP:", bp_sys, bp_dia)

        db = get_db_connection()
        cursor = db.cursor()

        # ✅ SAVE ORIGINAL VALUE (important)
        cursor.execute("""
            INSERT INTO vitals_data
            (email, heart_rate, blood_pressure, weight, sleep_hours, water_intake, date)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, (email, heart, bp_raw, weight, sleep, water, date))

        # 🔴 NORMAL RANGE
        NORMAL_HR = (60, 100)

        is_critical = False
        alert_msg = ""

        # ❤️ Heart check
        if heart < NORMAL_HR[0] or heart > NORMAL_HR[1]:
            is_critical = True
            alert_msg += f"Heart Rate: {heart}\n"

        # 🩺 BP check
        if bp_sys is not None:
            if (bp_sys < 90 or bp_sys > 140 or
                (bp_dia is not None and (bp_dia < 60 or bp_dia > 90))):

                is_critical = True

                if bp_dia is not None:
                    alert_msg += f"BP: {bp_sys}/{bp_dia}\n"
                else:
                    alert_msg += f"BP: {bp_sys}\n"

        print("FINAL BP USED:", bp_sys, bp_dia)
        print("is_critical:", is_critical)

        # 🟡 FAMILY EMAIL
        cursor.execute("SELECT family_email FROM users WHERE email=%s", (email,))
        family = cursor.fetchone()
        family_email = family[0] if family else None

        # 🔴 ALERT SEND
        if is_critical and family_email:
            send_alert_email(family_email, alert_msg, email)

            cursor.execute("""
                INSERT INTO alert_logs (email, family_email, vitals_info)
                VALUES (%s,%s,%s)
            """, (email, family_email, alert_msg))

        db.commit()
        cursor.close()
        db.close()

        return redirect('/activity')

    return render_template('vitals.html')



#====================================dashboard==============================

@app.route('/dashboard')
def dashboard():

    email = session.get('email')

    if not email:
        return redirect('/login')

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # ✅ FULL USER DATA (IMPORTANT FIX)
    cursor.execute("SELECT * FROM users WHERE LOWER(email)=LOWER(%s)", (email,))
    user = cursor.fetchone()

    if not user:
        return "User not found ❌"

    # reminders
    cursor.execute("""
        SELECT id, title, datetime 
        FROM reminders 
        WHERE LOWER(email)=LOWER(%s)
        ORDER BY datetime ASC
    """, (email,))
    reminders = cursor.fetchall()

    # ===== ALERT LOGS =====
    cursor.execute("""
    SELECT * FROM alert_logs
    WHERE LOWER(email)=LOWER(%s)
    ORDER BY sent_at DESC
""", (email,))

    alert_logs = cursor.fetchall()



    # ===== BASIC USER =====
    name = user.get('name', 'User')
    age = user.get('age', 0)
    weight = user.get('weight', 0)
    height = user.get('height', 0)
    blood = user.get('blood_group', "N/A")

    # ===== GREETING =====
    hour = datetime.now().hour
    greeting = (
        "Good Morning" if hour < 12 else
        "Good Afternoon" if hour < 17 else
        "Good Evening" if hour < 20 else
        "Good Night"
    )
    #=====health Report=====

    cursor.execute("SELECT * FROM health_reports WHERE email = %s ORDER BY date DESC", (email,))
    reports = cursor.fetchall()

    cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
    user = cursor.fetchone()

    
    
    # ===== LATEST DATA =====
    cursor.execute("""
        SELECT steps, calories, date 
        FROM activity_data 
        WHERE LOWER(email)=LOWER(%s)
        ORDER BY STR_TO_DATE(date, '%Y-%m-%d') DESC
        LIMIT 2
    """, (email,))
    activity_latest = cursor.fetchall()

    steps = activity_latest[0]['steps'] if len(activity_latest) > 0 else 0
    calories = activity_latest[0]['calories'] if len(activity_latest) > 0 else 0

    steps_diff = 0
    cal_diff = 0

    if len(activity_latest) > 1:
        steps_diff = steps - activity_latest[1]['steps']
        cal_diff = calories - activity_latest[1]['calories']

    # ===== VITALS (LATEST) =====
    cursor.execute("""
        SELECT water_intake, sleep_hours 
        FROM vitals_data 
        WHERE LOWER(email)=LOWER(%s)
        ORDER BY STR_TO_DATE(date, '%Y-%m-%d') DESC
        LIMIT 1
    """, (email,))
    vitals_latest = cursor.fetchone()

    water = vitals_latest['water_intake'] if vitals_latest else 0
    sleep_hours = vitals_latest['sleep_hours'] if vitals_latest else 0

    # ===== WEEKLY DATA =====
    cursor.execute("""
        SELECT date, steps, calories 
        FROM activity_data 
        WHERE LOWER(email)=LOWER(%s)
        ORDER BY STR_TO_DATE(date, '%Y-%m-%d') DESC
        LIMIT 7
    """, (email,))
    activity_week = cursor.fetchall()[::-1]

    cursor.execute("""
        SELECT date, water_intake, sleep_hours 
        FROM vitals_data 
        WHERE LOWER(email)=LOWER(%s)
        ORDER BY STR_TO_DATE(date, '%Y-%m-%d') DESC
        LIMIT 7
    """, (email,))
    vitals_week = cursor.fetchall()[::-1]

    # ===== GRAPH LISTS =====
    dates = [
        row['date'].strftime("%d %b") if hasattr(row['date'], 'strftime') else row['date']
        for row in activity_week
    ]

    steps_list = [row.get('steps', 0) for row in activity_week]
    calories_list = [row.get('calories', 0) for row in activity_week]
    water_list = [row.get('water_intake', 0) for row in vitals_week]
    sleep_list = [row.get('sleep_hours', 0) for row in vitals_week]

    # ===== GOALS =====
    steps_goal = user.get('steps_goal', 2000)
    cal_goal = user.get('calories_goal', 1000)
    water_goal = user.get('water_goal', 6)
    sleep_goal = user.get('sleep_goal', 6)

    # ===== BMI =====
    bmi = round(weight / (height * height), 2) if height and weight else 0

    # ===== GOAL % =====
    steps_p = min((steps / steps_goal) * 100, 100) if steps_goal else 0
    cal_p = min((calories / cal_goal) * 100, 100) if cal_goal else 0
    water_p = min((water / water_goal) * 100, 100) if water_goal else 0
    sleep_p = min((sleep_hours / sleep_goal) * 100, 100) if sleep_goal else 0

    goal_percent = int((steps_p + cal_p + water_p + sleep_p) / 4)
    

    cursor.close()
    db.close()

    return render_template(
        'dashboard.html',
        name=name,
        greeting=greeting,
        age=age,
        weight=weight,
        height=height,
        bmi=bmi,
        blood_group=blood,
        profile_pic=user.get('profile_pic'),

        steps=steps,
        calories=calories,
        water=water,
        sleep_hours=sleep_hours,

        steps_diff=steps_diff,
        cal_diff=cal_diff,

        dates=dates,
        steps_list=steps_list,
        calories_list=calories_list,
        water_list=water_list,
        sleep_list=sleep_list,

        goal_percent=goal_percent,
        reminders=reminders,
        user=user,
        reports=reports,
        alert_logs=alert_logs
        )
        
      
  #=====================report  ==========================  

@app.route('/get-health-report', methods=['GET','POST'])
def get_health_report():
    email = session.get('email')

    if not email:
        return jsonify({"error": "User not logged in"}), 401

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # 🔹 USER
    cursor.execute("SELECT name, age FROM users WHERE email=%s", (email,))
    user = cursor.fetchone()

    # 🔹 VITALS (latest)
    cursor.execute("""
        SELECT heart_rate, blood_pressure, sleep_hours, water_intake 
        FROM vitals_data 
        WHERE email=%s 
        ORDER BY date DESC LIMIT 1
    """, (email,))
    vitals = cursor.fetchone()

    # 🔹 ACTIVITY (latest)
    cursor.execute("""
        SELECT steps 
        FROM activity_data 
        WHERE email=%s 
        ORDER BY date DESC LIMIT 1
    """, (email,))
    activity = cursor.fetchone()

    cursor.close()
    db.close()

    # 🔥 SAFE DATA (no error)
    data = {

    "name": user['name'] if user else "N/A",
    "age": user['age'] if user else "N/A",

    "blood_pressure": vitals['blood_pressure'] if vitals else None,
    "heart_rate": vitals['heart_rate'] if vitals else 0,

    "steps": activity['steps'] if activity else 0,

    "water_Intake": vitals['water_intake'] if vitals else 0,
    "sleep_hours": vitals['sleep_hours'] if vitals else 0
}

    return jsonify(data)


# =============================--- ADD REMINDER ROUTE FIX ---====================
@app.route('/reminders', methods=['POST'])
def reminders():
    data = request.get_json()
    title = data['title']
    datetime_val = data['datetime']
    # session['email'] use karo kyunki login mein wahi set kiya hai
    email = session.get('email') 

    if not email:
        return {"status": "error", "message": "Not logged in"}, 401

    db = get_db_connection()
    cursor = db.cursor()
    # Table structure ke hisaab se (type agar optional hai toh defaults 'general')
    cursor.execute(
        "INSERT INTO reminders (email, title, datetime, type) VALUES (%s, %s, %s, %s)",
        (email, title, datetime_val, 'general')
    )
    db.commit()
    cursor.close()
    db.close()
    return {"status": "success"}


#=====================================del reminder==================
@app.route('/delete-reminder/<int:id>', methods=['POST'])
def delete_reminder(id):
    email = session.get('email')
    if not email:
        return {"status": "error", "message": "Unauthorized"}, 401

    try:
        db = get_db_connection()
        cursor = db.cursor()
        # Ensure karo ki user sirf apna hi reminder delete kar sake
        cursor.execute("DELETE FROM reminders WHERE id = %s AND email = %s", (id, email))
        db.commit()
        cursor.close()
        db.close()
        return {"status": "success"}
    except Exception as e:
        print(f"Error: {e}")
        return {"status": "error"}, 500



# =================================background run=================================
import threading
def run_scheduler():
    while True:
        schedule.run_pending()
        time.sleep(1)


   
# ================================================LOGOUT===========================

@app.route('/logout')
def logout():
    session.clear()   # 🔥 pura session delete
    return redirect('/login')



#===============================uploads==============================================
@app.route('/upload_pic', methods=['POST'])
def upload_pic():

    if 'email' not in session:
        return redirect('/login')

    if 'file' not in request.files:
        return "No file part"

    file = request.files['file']

    if file.filename == '':
        return "No selected file"

    filename = secure_filename(file.filename)

    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)

    # 🔴 SAVE IN DATABASE
    db = get_db_connection()
    cursor = db.cursor()

    cursor.execute(
        "UPDATE users SET profile_pic=%s WHERE email=%s",
        (filename, session['email'])
    )

    db.commit()
    cursor.close()
    db.close()

    return redirect('/dashboard')
#===============================GOAL=================================

@app.route('/goal', methods=['GET', 'POST'])
def goal():
    email = session.get('user')

    goal = None
    diet = workout = video = quote = None

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # 👉 POST (button click)
    if request.method == 'POST':
        goal = request.form.get('goal_type')

        # save in DB
        cursor.execute(
            "UPDATE users SET goal_type=%s WHERE email=%s",
            (goal, email)
        )
        db.commit()

    # 👉 GET (ya POST ke baad bhi yahi chalega)
    cursor.execute("SELECT goal_type FROM users WHERE email=%s", (email,))
    user = cursor.fetchone()

    if user:
        goal = user.get('goal_type')

    # 👉 LOGIC (IMPORTANT 🔥)
    if goal == "loss":
        diet = "Low calorie diet 🥗 (salad, fruits, protein)"
        workout = "Cardio + HIIT 🏃‍♀️"
        video = "https://www.youtube.com/embed/UBMk30rjy0o"
        quote = "Push yourself 💪"

    elif goal == "gain":
        diet = "High protein + carbs 🍗🍚"
        workout = "Strength training 🏋️"
        video = "https://www.youtube.com/embed/2tM1LFFxeKg"
        quote = "Eat big, lift big 🔥"

    elif goal == "maintain":
        diet = "Balanced diet 🍎"
        workout = "Yoga + light workout 🧘"
        video = "https://www.youtube.com/embed/v7AYKMP6rOE"
        quote = "Stay consistent ✨"

    cursor.close()
    db.close()

    return render_template(
        'goal.html',
        goal=goal,
        diet=diet,
        workout=workout,
        video=video,
        quote=quote
    )
#===========================settings==================================

@app.route('/setting', methods=['GET', 'POST'])
def settings():

    if 'email' not in session:
        return redirect('/login')

    email = session.get('email')

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    if request.method == 'POST':
        name = request.form.get('name')
        age = request.form.get('age')
        height = request.form.get('height')
        weight = request.form.get('weight')
        blood = request.form.get('blood')

        # 🔥 UPDATE QUERY
        cursor.execute("""
        UPDATE users 
        SET name=%s, age=%s, height=%s, weight=%s, blood_group=%s
        WHERE email=%s
        """, (name, age, height, weight, blood, email))

        db.commit()

    # 👉 UPDATED DATA FETCH
    cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
    user = cursor.fetchone()

    cursor.close()
    db.close()

    return render_template("setting.html", user=user)



#=======================================change password===============================
@app.route('/change-password', methods=['POST'])
def change_password():
    if 'email' not in session: return redirect('/login')
    
    old_p = request.form.get('old_password')
    new_p = request.form.get('new_password')
    email = session.get('email')

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT password FROM users WHERE email=%s", (email,))
    user = cursor.fetchone()

    if user and user['password'] == old_p:
        cursor.execute("UPDATE users SET password=%s WHERE email=%s", (new_p, email))
        db.commit()
    
    cursor.close()
    db.close()
    return redirect('/dashboard') # Refresh dashboard






#================================= RUN===========================
if __name__ == "__main__":
    import threading

    thread = threading.Thread(target=run_scheduler)
    thread.daemon = True
    thread.start()

    app.run(debug=True)