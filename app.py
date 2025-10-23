# app.py
import streamlit as st
from db_init import init_db, get_conn, hash_password
from utils import load_model, suggest_specialty
import sqlite3, json, os
import pandas as pd
import pyttsx3

init_db()
st.set_page_config(page_title="SmartHealth Avatar App", layout="wide")

# --- session setup
if "user" not in st.session_state:
    st.session_state.user = None

# --- helper login/register functions
def register_user(name,email,password,role,specialty=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO users (name,email,password_hash,role,specialty) VALUES (?,?,?,?,?)",
                    (name,email,hash_password(password),role,specialty))
        conn.commit(); conn.close(); return True, None
    except sqlite3.IntegrityError:
        conn.close(); return False, "Email already registered"

def login_user(email,password):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id,name,email,password_hash,role,specialty FROM users WHERE email=?", (email,))
    row = cur.fetchone(); conn.close()
    if not row:
        return None, "No such user"
    id_, name, email_db, pwd_hash, role, specialty = row
    if hash_password(password) != pwd_hash:
        return None, "Wrong password"
    return {"id":id_, "name":name, "email":email_db, "role":role, "specialty":specialty}, None

# --- top nav
st.title("🩺 SmartHealth — Avatar Assistant")
menu = ["Home","Register","Login"]
if st.session_state.user:
    menu = ["Dashboard","Logout"]
choice = st.sidebar.selectbox("Menu", menu)

# --- load ML model
model, scaler, meta = load_model()
has_model = model is not None

# ---------- HOME
if choice == "Home":
    st.markdown("""
    ### Welcome to SmartHealth with Avatar Assistant
    - Register as patient/doctor
    - Train model with `data/Training.csv` using `python train_model.py`
    - Patient can predict and book appointments; the avatar will speak results.
    """)

# ---------- REGISTER
if choice == "Register":
    st.header("Register")
    with st.form("reg"):
        name = st.text_input("Full name")
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        role = st.selectbox("Role", ["patient","doctor"])
        specialty = st.text_input("Specialty (doctors only)") if role=="doctor" else None
        sub = st.form_submit_button("Register")
        if sub:
            ok, err = register_user(name,email,password,role,specialty)
            if ok: st.success("Registered. Please login.")
            else: st.error(err)

# ---------- LOGIN
if choice == "Login":
    st.header("Login")
    with st.form("login"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        sub = st.form_submit_button("Login")
        if sub:
            user, err = login_user(email,password)
            if user:
                st.session_state.user = user
                st.success(f"Welcome, {user['name']} ({user['role']})")
                st.rerun()
            else:
                st.error(err)

# ---------- LOGOUT
if choice == "Logout":
    st.session_state.user = None
    st.success("Logged out")
    st.rerun()

# ---------- DASHBOARD (role-based)
if choice == "Dashboard" and st.session_state.user:
    user = st.session_state.user
    st.header(f"Dashboard — {user['role'].title()} — {user['name']}")
    # PATIENT
    if user['role'] == "patient":
        st.subheader("Disease prediction and avatar assistant")
        if not has_model:
            st.warning("Model not found. Place Training.csv in data/ and run: python train_model.py")
        else:
            st.info(f"Model score: {meta.get ('score')}")
            features = meta.get("features", [])
            # dynamic inputs (0/1 sliders for symptoms) — adjust for numeric features
            st.markdown("#### Enter symptom values (True/False):")
            cols = st.columns(2)
            user_vals = {}
            for i, f in enumerate(features):
                with cols[i % 2]:
                    val = st.selectbox(f"{f}", [False, True], index=0)
                    user_vals[f] = 1 if val else 0

            if st.button("Predict & Ask Avatar"):
                # predict
                import numpy as np
                arr = [[float(user_vals[f]) for f in features]]
                Xs = scaler.transform(arr)
                pred = model.predict(Xs)[0]
                probs = None
                if hasattr(model, "predict_proba"):
                    probs = model.predict_proba(Xs)[0].tolist()
                # speak server-side (pyttsx3)
                try:
                    engine = pyttsx3.init()
                    engine.say(f"Prediction result: {pred}")
                    engine.runAndWait()
                except Exception as e:
                    # not fatal; we'll do browser TTS below too
                    print("pyttsx3 speak failed:", e)
                # show results
                st.success(f"Predicted disease: {pred}")
                if probs:
                    st.write("Probabilities:", probs)
                specialty = suggest_specialty(pred)
                st.info(f"Suggested specialty: {specialty}")
                # create appointment suggestion list
                conn = get_conn(); cur = conn.cursor()
                cur.execute("SELECT id,name,specialty,location,phone FROM doctors WHERE specialty LIKE ? OR specialty LIKE ?",
                            (f"%{specialty}%", f"%{specialty.split()[0]}%"))
                docs = cur.fetchall()
                if not docs:
                    cur.execute("SELECT id,name,specialty,location,phone FROM doctors")
                    docs = cur.fetchall()
                # booking UI
                st.markdown("#### Suggested doctors")
                for d in docs:
                    st.write(f"Dr. **{d[1]}** — {d[2]} — {d[3]} — {d[4]}")
                    if st.button(f"Book appointment with {d[1]}", key=f"book_{d[0]}"):
                        cur2 = conn.cursor()
                        cur2.execute("INSERT INTO appointments (patient_id, doctor_id, datetime, symptoms, predicted_disease, status) VALUES (?,?,?,?,?,?)",
                                     (user["id"], d[0], "", json.dumps(user_vals), pred, "requested"))
                        conn.commit()
                        st.success("Appointment requested.")
                conn.close()
                # Avatar: render HTML component with message to speak/animate
                avatar_message = f"The predicted disease is {pred}. Suggested doctor: {specialty}."
                # we embed a small three.js-like animated avatar using HTML+JS that uses browser speechSynthesis
                avatar_html = f"""
                <!doctype html>
                <html>
                <head>
                <meta charset="utf-8">
                <style>
                body {{ margin:0; }}
                #stage {{ width:100%; height:320px; display:flex; justify-content:center; align-items:center; background: linear-gradient(180deg,#eef2ff,#ffffff); }}
                .avatar {{ width:220px; height:300px; display:flex; flex-direction:column; align-items:center; justify-content:flex-start; }}
                .head {{ width:140px; height:140px; border-radius:50%; background:#f3d9d9; display:flex; align-items:center; justify-content:center; position:relative; box-shadow:0 8px 20px rgba(0,0,0,0.12); }}
                .eye {{ width:18px; height:18px; background:#111; border-radius:50%; position:absolute; top:50px; }}
                .eye.left {{ left:38px; }} .eye.right {{ right:38px; }}
                .mouth {{ width:70px; height:16px; border-radius:30px; background:#330000; position:absolute; bottom:30px; transition: all 0.08s ease; }}
                .body {{ width:160px; height:120px; background:linear-gradient(180deg,#9ad1ff,#6aa6ff); border-radius:14px; margin-top:16px; display:flex;align-items:center;justify-content:center; color:white; font-weight:600 }}
                .bubble {{ margin-top:12px; width:90%; background:#fff; border-radius:12px; padding:10px; box-shadow:0 6px 20px rgba(0,0,0,0.08); font-family:Arial }}
                </style>
                </head>
                <body>
                <div id="stage">
                  <div class="avatar">
                    <div class="head">
                      <div class="eye left"></div>
                      <div class="eye right"></div>
                      <div class="mouth" id="mouth"></div>
                    </div>
                    <div class="body">SmartHealth Assistant</div>
                    <div class="bubble" id="bubble">{avatar_message}</div>
                  </div>
                </div>
                <script>
                const msg = {json.dumps(avatar_message)};
                // simple mouth animation while speaking
                function speakAndAnimate(text) {{
                    const utter = new SpeechSynthesisUtterance(text);
                    utter.rate = 1.0; utter.pitch = 1.0;
                    const mouth = document.getElementById('mouth');
                    utter.onstart = () => {{
                        mouth.style.height='40px';
                        mouth.style.borderRadius='12px';
                        mouth.style.background='#660000';
                    }};
                    utter.onend = () => {{
                        mouth.style.height='16px';
                        mouth.style.borderRadius='30px';
                        mouth.style.background='#330000';
                    }};
                    // continuous mouth pulsing while speaking
                    let anim;
                    utter.onstart = () => {{
                        anim = setInterval(()=> {{
                            mouth.style.height = (16 + Math.random()*30) + 'px';
                        }}, 120);
                    }};
                    utter.onend = () => {{
                        clearInterval(anim);
                        mouth.style.height='16px';
                    }};
                    speechSynthesis.speak(utter);
                }}
                // speak on load
                window.onload = function() {{
                    // small delay so Streamlit finishes embedding
                    setTimeout(()=> speakAndAnimate(msg), 300);
                }};
                </script>
                </body>
                </html>
                """
                st.components.v1.html(avatar_html, height=420, scrolling=False)

    # DOCTOR view
    elif user['role'] == "doctor":
        st.subheader("Doctor panel — appointment requests")
        conn = get_conn(); cur = conn.cursor()
        # find doctor row by name (simple matching)
        cur.execute("SELECT id FROM doctors WHERE name LIKE ?", (f"%{user['name']}%",))
        doc_row = cur.fetchone()
        if doc_row:
            doc_id = doc_row[0]
            cur.execute("SELECT a.id, u.name, a.predicted_disease, a.symptoms, a.status FROM appointments a JOIN users u ON a.patient_id=u.id WHERE a.doctor_id=? ORDER BY a.id DESC", (doc_id,))
            rows = cur.fetchall()
            if not rows:
                st.write("No appointment requests.")
            else:
                for r in rows:
                    st.write(f"Request #{r[0]} — Patient: {r[1]} — Predicted: {r[2]} — Status: {r[4]}")
                    st.text_area("Symptoms JSON", r[3], key=f"sym_{r[0]}", height=80)
                    k1,k2,k3 = st.columns(3)
                    if k1.button("Accept", key=f"acc_{r[0]}"):
                        cur.execute("UPDATE appointments SET status='accepted' WHERE id=?", (r[0],))
                        conn.commit(); st.success("Accepted")
                    if k2.button("Reject", key=f"rej_{r[0]}"):
                        cur.execute("UPDATE appointments SET status='rejected' WHERE id=?", (r[0],))
                        conn.commit(); st.error("Rejected")
                    if k3.button("Complete", key=f"comp_{r[0]}"):
                        cur.execute("UPDATE appointments SET status='completed' WHERE id=?", (r[0],))
                        conn.commit(); st.info("Completed")
        else:
            st.info("Doctor profile not found for this user. Admin can add a doctor entry.")
        conn.close()

    # ADMIN view
    elif user['role'] == "admin":
        st.subheader("Admin panel")
        conn = get_conn(); cur = conn.cursor()
        st.markdown("### Doctors")
        df = pd.read_sql_query("SELECT * FROM doctors", conn)
        st.dataframe(df)
        with st.form("add_doc"):
            n = st.text_input("Doctor name")
            spec = st.text_input("Specialty")
            loc = st.text_input("Location")
            phone = st.text_input("Phone")
            s = st.form_submit_button("Add doctor")
            if s:
                cur.execute("INSERT INTO doctors (name,specialty,location,phone) VALUES (?,?,?,?)", (n,spec,loc,phone))
                conn.commit(); st.success("Added")
        st.markdown("### Appointments")
        df2 = pd.read_sql_query("SELECT a.id, u.name as patient, d.name as doctor, a.predicted_disease, a.status FROM appointments a LEFT JOIN users u ON a.patient_id=u.id LEFT JOIN doctors d ON a.doctor_id=d.id ORDER BY a.id DESC", conn)
        st.dataframe(df2)
        conn.close()
