import streamlit as st
import sqlite3
from datetime import date, time
import random
from sklearn.linear_model import LogisticRegression

# Page Configuration
st.set_page_config(
    page_title="Healthcare Management System",
    page_icon="🏥",
    layout="wide"
)

# Database Connection
conn = sqlite3.connect(
    "healthcare.db",
    check_same_thread=False
)
cursor = conn.cursor()

# Create Database Tables
cursor.executescript("""
CREATE TABLE IF NOT EXISTS patients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    age INTEGER,
    gender TEXT,
    phone TEXT,
    allergy TEXT
);

CREATE TABLE IF NOT EXISTS doctors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    specialization TEXT,
    fee REAL
);

CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER,
    doctor_id INTEGER,
    appt_date TEXT,
    appt_time TEXT,
    status TEXT
);

CREATE TABLE IF NOT EXISTS prescriptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER,
    medicine TEXT,
    dosage TEXT,
    instructions TEXT
);

CREATE TABLE IF NOT EXISTS bills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER,
    amount REAL,
    status TEXT
);
""")

# Add Sample Doctors
if cursor.execute(
    "SELECT COUNT(*) FROM doctors"
).fetchone()[0] == 0:
    cursor.executemany(
        """INSERT INTO doctors
        (name, specialization, fee)
        VALUES (?, ?, ?)""",
        [
            ("Dr. Arun", "General Medicine", 500),
            ("Dr. Priya", "Cardiology", 800),
            ("Dr. Kavin", "Dermatology", 600)
        ]
    )
    conn.commit()

# Database Functions
def save(sql, values):
    cursor.execute(sql, values)
    conn.commit()

def count(table):
    return cursor.execute(
        f"SELECT COUNT(*) FROM {table}"
    ).fetchone()[0]

def show(sql):
    result = cursor.execute(sql)
    columns = [col[0] for col in result.description]
    rows = result.fetchall()

    if rows:
        st.dataframe(
            [dict(zip(columns, row)) for row in rows],
            use_container_width=True
        )
    else:
        st.info("No records available yet.")

def select_patient(key):
    patients = cursor.execute(
        "SELECT id, name FROM patients ORDER BY id"
    ).fetchall()

    if not patients:
        st.info("Register a patient first.")
        return None

    names = {p[0]: p[1] for p in patients}

    return st.selectbox(
        "Select patient",
        list(names),
        format_func=lambda x: f"{x} - {names[x]}",
        key=key
    )

# Machine Learning Model
@st.cache_resource
def train_demo_model():
    rng = random.Random(42)
    features, labels = [], []

    for _ in range(500):
        days = rng.randint(0, 30)
        previous = rng.randint(0, 5)

        probability = min(
            0.95,
            0.05 + days * 0.015 + previous * 0.10
        )

        features.append([days, previous])
        labels.append(int(rng.random() < probability))

    model = LogisticRegression()
    model.fit(features, labels)
    return model

# Application Title
st.title("🏥 Healthcare Management System")
st.caption("Healthcare Management Prototype | Synthetic Data Only")

# Sidebar Navigation
menu = st.sidebar.radio(
    "Navigation",
    [
        "Dashboard",
        "Patients",
        "Doctors",
        "Appointments",
        "Prescriptions",
        "Billing",
        "No-Show Prediction"
    ]
)

# 1. DASHBOARD
if menu == "Dashboard":
    st.header("Dashboard")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Total Patients", count("patients"))
    c2.metric("Total Doctors", count("doctors"))
    c3.metric("Appointments", count("appointments"))
    c4.metric("Bills", count("bills"))

    st.subheader("Recent Appointments")

    show("""
        SELECT a.id, p.name AS patient,
        d.name AS doctor, a.appt_date,
        a.appt_time, a.status
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        JOIN doctors d ON a.doctor_id = d.id
        ORDER BY a.id DESC
    """)

# 2. PATIENT MANAGEMENT
elif menu == "Patients":
    st.header("Patient Management")

    with st.form("patient_form"):
        name = st.text_input("Patient name")
        age = st.number_input("Age", 0, 120, 20)
        gender = st.selectbox(
            "Gender", ["Male", "Female", "Other"]
        )
        phone = st.text_input("Phone number")
        allergy = st.text_input("Known allergies", "None")

        submit = st.form_submit_button("Register Patient")

    if submit:
        if name.strip():
            save(
                """INSERT INTO patients
                (name, age, gender, phone, allergy)
                VALUES (?, ?, ?, ?, ?)""",
                (name, age, gender, phone, allergy)
            )
            st.success("Patient registered successfully!")
        else:
            st.error("Enter the patient name.")

    st.subheader("Patient Records")
    show("SELECT * FROM patients")

# 3. DOCTOR MANAGEMENT
elif menu == "Doctors":
    st.header("Doctor Management")

    with st.form("doctor_form"):
        name = st.text_input("Doctor name")
        spec = st.text_input("Specialization")
        fee = st.number_input(
            "Consultation fee", min_value=0.0
        )

        submit = st.form_submit_button("Add Doctor")

    if submit:
        if name.strip() and spec.strip():
            save(
                """INSERT INTO doctors
                (name, specialization, fee)
                VALUES (?, ?, ?)""",
                (name, spec, fee)
            )
            st.success("Doctor added successfully!")
        else:
            st.error("Enter doctor name and specialization.")

    st.subheader("Doctor List")
    show("SELECT * FROM doctors")

# 4. APPOINTMENT MANAGEMENT
elif menu == "Appointments":
    st.header("Appointment Booking")

    patient_id = select_patient("appt_patient")

    doctors = cursor.execute(
        "SELECT id, name FROM doctors"
    ).fetchall()

    names = {d[0]: d[1] for d in doctors}

    if patient_id is not None:
        with st.form("appointment_form"):
            doctor_id = st.selectbox(
                "Select doctor",
                list(names),
                format_func=lambda x: names[x]
            )

            appt_date = st.date_input(
                "Appointment date",
                min_value=date.today()
            )

            appt_time = st.time_input(
                "Appointment time", time(10, 0)
            )

            submit = st.form_submit_button(
                "Book Appointment"
            )

        if submit:
            overlap = cursor.execute("""
                SELECT id FROM appointments
                WHERE appt_date = ? AND appt_time = ?
                AND status = 'Booked'
                AND (doctor_id = ? OR patient_id = ?)
            """, (
                str(appt_date),
                str(appt_time),
                doctor_id,
                patient_id
            )).fetchone()

            if overlap:
                st.error("This time slot is already booked.")
            else:
                save("""
                    INSERT INTO appointments
                    (patient_id, doctor_id, appt_date,
                    appt_time, status)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    patient_id,
                    doctor_id,
                    str(appt_date),
                    str(appt_time),
                    "Booked"
                ))
                st.success("Appointment booked!")

    st.subheader("Appointment Records")

    show("""
        SELECT a.id, p.name AS patient,
        d.name AS doctor, a.appt_date,
        a.appt_time, a.status
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        JOIN doctors d ON a.doctor_id = d.id
    """)

    booked = cursor.execute("""
        SELECT id FROM appointments
        WHERE status = 'Booked'
    """).fetchall()

    if booked:
        appt_id = st.selectbox(
            "Appointment ID to cancel",
            [r[0] for r in booked]
        )

        if st.button("Cancel Appointment"):
            save(
                """UPDATE appointments
                SET status = ? WHERE id = ?""",
                ("Cancelled", appt_id)
            )
            st.rerun()

# 5. PRESCRIPTION MANAGEMENT
elif menu == "Prescriptions":
    st.header("Prescription Records")

    st.caption("Record keeping only. Not a medication safety checker.")

    patient_id = select_patient("rx_patient")

    if patient_id is not None:
        allergy = cursor.execute(
            "SELECT allergy FROM patients WHERE id = ?",
            (patient_id,)
        ).fetchone()[0]

        st.info(f"Recorded allergies: {allergy or 'Not recorded'}")

        with st.form("rx_form"):
            medicine = st.text_input("Medicine name")
            dosage = st.text_input("Dosage as prescribed")
            instructions = st.text_area("Instructions")

            submit = st.form_submit_button("Save Record")

        if submit:
            if medicine.strip() and dosage.strip():
                save("""
                    INSERT INTO prescriptions
                    (patient_id, medicine, dosage, instructions)
                    VALUES (?, ?, ?, ?)
                """, (
                    patient_id, medicine, dosage, instructions
                ))
                st.success("Prescription record saved.")
            else:
                st.error("Enter medicine and dosage.")

    st.subheader("Prescription Records")

    show("""
        SELECT r.id, p.name AS patient,
        r.medicine, r.dosage, r.instructions
        FROM prescriptions r
        JOIN patients p ON r.patient_id = p.id
    """)

# 6. BILLING MANAGEMENT
elif menu == "Billing":
    st.header("Billing Management")

    patient_id = select_patient("bill_patient")

    if patient_id is not None:
        with st.form("bill_form"):
            amount = st.number_input(
                "Bill amount (INR)", min_value=0.0
            )

            status = st.selectbox(
                "Payment status", ["Pending", "Paid"]
            )

            submit = st.form_submit_button("Generate Bill")

        if submit:
            save("""
                INSERT INTO bills
                (patient_id, amount, status)
                VALUES (?, ?, ?)
            """, (patient_id, amount, status))

            st.success("Bill generated successfully!")

    st.subheader("Billing Records")

    show("""
        SELECT b.id, p.name AS patient,
        b.amount, b.status
        FROM bills b
        JOIN patients p ON b.patient_id = p.id
    """)

    pending = cursor.execute("""
        SELECT id FROM bills WHERE status = 'Pending'
    """).fetchall()

    if pending:
        bill_id = st.selectbox(
            "Select pending bill",
            [r[0] for r in pending]
        )

        if st.button("Mark as Paid"):
            save(
                "UPDATE bills SET status = ? WHERE id = ?",
                ("Paid", bill_id)
            )
            st.rerun()

# 7. AI / ML NO-SHOW PREDICTION
elif menu == "No-Show Prediction":
    st.header("Appointment No-Show Prediction")

    st.caption(
        "Demo model trained on synthetic data only. "
        "Not validated for real healthcare decisions."
    )

    st.write(
        "Predict the probability of a missed appointment "
        "using appointment lead time and previous missed visits."
    )

    days = st.number_input(
        "Days until appointment",
        min_value=0,
        max_value=30
    )

    previous = st.number_input(
        "Previous missed appointments",
        min_value=0,
        max_value=5
    )

    if st.button("Predict No-Show Risk"):
        model = train_demo_model()

        risk = model.predict_proba(
            [[days, previous]]
        )[0, 1]

        st.metric(
            "Estimated No-Show Risk",
            f"{risk:.0%}"
        )

        st.progress(float(risk))

        if risk >= 0.7:
            st.warning("High demo no-show risk")
        elif risk >= 0.4:
            st.info("Moderate demo no-show risk")
        else:
            st.success("Low demo no-show risk")

        st.write(
            "This estimate is generated using a "
            "Logistic Regression model trained on "
            "500 synthetic appointment records."
        )
