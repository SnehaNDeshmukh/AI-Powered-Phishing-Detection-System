import pandas as pd
import numpy as np
import re
import streamlit as st
from urllib.parse import urlparse
import datetime
import time
import joblib
import requests

# ML
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix
)

# NLP
import nltk
from nltk.corpus import stopwords

# =========================
# NLTK SETUP
# =========================
try:
    STOPWORDS = set(stopwords.words("english"))
except:
    nltk.download("stopwords")
    STOPWORDS = set(stopwords.words("english"))

# =========================
# PAGE CONFIG
# =========================
st.set_page_config(
    page_title="ThreatShield AI",
    page_icon="🛡️",
    layout="wide"
)

# =========================
# CUSTOM CSS
# =========================
st.markdown("""
<style>
body {
    background-color: #07111F;
}

.main {
    background-color: #07111F;
    color: white;
}

.stTextArea textarea {
    background-color: #0E1B2A !important;
    color: white !important;
    border: 1px solid #00D4FF !important;
}

.stButton button {
    background-color: #00D4FF !important;
    color: black !important;
    font-weight: bold !important;
    border-radius: 8px !important;
}

.result-safe {
    padding: 20px;
    border-radius: 10px;
    background: rgba(0,255,100,0.1);
    border-left: 5px solid #00FF88;
}

.result-danger {
    padding: 20px;
    border-radius: 10px;
    background: rgba(255,0,0,0.1);
    border-left: 5px solid #FF3B5C;
}
</style>
""", unsafe_allow_html=True)

# =========================
# HELPER FUNCTIONS
# =========================

def clean_text(text):
    text = str(text)

    # Remove URLs
    text = re.sub(r"http\\S+", "", text)

    # Remove symbols
    text = re.sub(r"[^a-zA-Z ]", "", text)

    # Lowercase + remove stopwords
    text = " ".join([
        word.lower()
        for word in text.split()
        if word.lower() not in STOPWORDS
    ])

    return text


def extract_url_features(text):
    urls = re.findall(r'(https?://[^\\s]+)', str(text))

    if not urls:
        return 0

    score = 0

    suspicious_words = [
        "login",
        "verify",
        "secure",
        "update",
        "account",
        "bank",
        "free",
        "win",
        "click"
    ]

    for url in urls:

        parsed = urlparse(url)

        domain = parsed.netloc

        # Long domain
        if len(domain) > 25:
            score += 1

        # Too many dots
        if domain.count(".") >= 3:
            score += 1

        # IP Address in URL
        if re.search(r'\\d+\\.\\d+\\.\\d+\\.\\d+', domain):
            score += 2

        # HTTP instead of HTTPS
        if parsed.scheme == "http":
            score += 2

        # Suspicious keywords
        for word in suspicious_words:
            if word in url.lower():
                score += 1

    return score


def combine_features(text):
    cleaned = clean_text(text)
    url_score = extract_url_features(text)

    # Combine text + URL score
    combined = cleaned + f" urlscore{url_score}"

    return combined


def train_model(data):

    data["combined"] = data["email_body"].apply(combine_features)

    X = data["combined"]
    y = data["label"]

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=42
    )

    model = Pipeline([
        ("tfidf", TfidfVectorizer()),
        ("classifier", MultinomialNB())
    ])

    model.fit(X_train, y_train)

    predictions = model.predict(X_test)

    accuracy = accuracy_score(y_test, predictions)

    # Save model
    joblib.dump(model, "phishing_model.pkl")

    return model, accuracy, classification_report(y_test, predictions)


def predict_email(model, email):

    combined = combine_features(email)

    prediction = model.predict([combined])[0]

    probability = model.predict_proba([combined])[0]

    confidence = max(probability) * 100

    result = "Phishing" if prediction == 1 else "Safe"

    return result, confidence


# =========================
# SESSION STATE
# =========================
if "scan_count" not in st.session_state:
    st.session_state.scan_count = 0

if "threat_count" not in st.session_state:
    st.session_state.threat_count = 0

# =========================
# LOAD MODEL
# =========================
model = None

try:
    model = joblib.load("phishing_model.pkl")
    model_loaded = True
except:
    model_loaded = False

# =========================
# SIDEBAR
# =========================
with st.sidebar:

    st.title("🛡️ ThreatShield AI")

    st.markdown("---")

    st.subheader("System Status")

    if model_loaded:
        st.success("ML Model Loaded")
    else:
        st.warning("No Trained Model")

    st.info("URL Scanner Active")
    st.info("NLP Engine Active")

    st.markdown("---")

    st.subheader("Session Stats")

    st.metric("Emails Scanned", st.session_state.scan_count)
    st.metric("Threats Detected", st.session_state.threat_count)

# =========================
# MAIN HEADER
# =========================
st.title("🛡️ ThreatShield AI")
st.caption("Advanced Phishing Email Detection System")

tabs = st.tabs([
    "🔍 Threat Detection",
    "⚙️ Train Model"
])

# =====================================================
# TAB 1 - DETECTION
# =====================================================
with tabs[0]:

    st.subheader("Email Threat Scanner")

    email_input = st.text_area(
        "Paste suspicious email content:",
        height=250
    )

    if st.button("Run Scan"):

        if not model_loaded:
            st.error("Please train model first.")
        elif not email_input.strip():
            st.warning("Please enter email content.")
        else:

            with st.spinner("Analyzing email..."):
                time.sleep(1)

                result, confidence = predict_email(
                    model,
                    email_input
                )

            st.session_state.scan_count += 1

            if result == "Phishing":
                st.session_state.threat_count += 1

            # Display Result
            if result == "Phishing":

                st.markdown(f"""
                <div class='result-danger'>
                    <h2>🚨 PHISHING DETECTED</h2>
                    <p>Confidence Score: {confidence:.2f}%</p>
                </div>
                """, unsafe_allow_html=True)

            else:

                st.markdown(f"""
                <div class='result-safe'>
                    <h2>✅ EMAIL IS SAFE</h2>
                    <p>Confidence Score: {confidence:.2f}%</p>
                </div>
                """, unsafe_allow_html=True)

            # URL Indicators
            url_count = len(
                re.findall(r'(https?://[^\\s]+)', email_input)
            )

            st.subheader("Threat Indicators")

            col1, col2 = st.columns(2)

            with col1:
                st.metric("URLs Found", url_count)

            with col2:
                st.metric(
                    "URL Risk Score",
                    extract_url_features(email_input)
                )

# =====================================================
# TAB 2 - TRAINING
# =====================================================
with tabs[1]:

    st.subheader("Train ML Model")

    st.markdown("""
    Upload CSV file with:

    - `email_body`
    - `label`

    Label:
    - `1 = phishing`
    - `0 = safe`
    """)

    uploaded_file = st.file_uploader(
        "Upload CSV",
        type=["csv"]
    )

    if uploaded_file:

        try:

            data = pd.read_csv(uploaded_file)

            if "email_body" not in data.columns \
               or "label" not in data.columns:

                st.error(
                    "CSV must contain email_body and label columns."
                )

            else:

                st.success("Dataset Loaded Successfully")

                st.dataframe(data.head())

                total = len(data)
                phishing = data["label"].sum()
                safe = total - phishing

                c1, c2, c3 = st.columns(3)

                c1.metric("Total Samples", total)
                c2.metric("Phishing", phishing)
                c3.metric("Safe", safe)

                if st.button("Train Model"):

                    with st.spinner("Training model..."):

                        progress = st.progress(0)

                        for i in range(100):
                            time.sleep(0.02)
                            progress.progress(i + 1)

                        model, accuracy, report = train_model(data)

                    progress.empty()

                    st.success("Model Trained Successfully")

                    st.metric(
                        "Model Accuracy",
                        f"{accuracy*100:.2f}%"
                    )

                    st.subheader("Classification Report")

                    st.code(report)

        except Exception as e:
            st.error(f"Error reading CSV: {e}")

# =========================
# FOOTER
# =========================
st.markdown("---")

current_time = datetime.datetime.now().strftime(
    "%Y-%m-%d %H:%M:%S"
)

st.caption(
    f"ThreatShield AI • Session Active • {current_time}"
)