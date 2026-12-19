# 🎓 FundMyFuture
### Scholarship Eligibility & Recommendation Platform

**Discover Opportunities. Check Eligibility. Build Your Future.**

FundMyFuture is a full-stack web application designed to simplify scholarship discovery and application management by connecting students with scholarship opportunities that match their eligibility.

---

## 🎯 Problem Statement

Students often miss scholarship opportunities due to scattered information and complex eligibility criteria. Develop a platform that evaluates student eligibility based on academic performance, family income and other criteria, recommends suitable scholarships and enables application tracking.

## 📋 Functional Requirements

Student registration and profile management, scholarship listing and administration, eligibility checking based on predefined criteria, scholarship recommendations, document uploads, application submission and status tracking, admin approval and rejection.

## ✨ Key Features

**👨‍🎓 Student Portal**
- Secure student registration and login.
- Profile creation and management.
- Personalized scholarship recommendations.
- Scholarship search, filtering, and bookmarking.
- Eligibility checking and What-If simulator.
- Document upload and verification tracking.
- Application submission and status tracking.
- Notifications and deadline reminders.
- English and Tamil language support.

**🛡️ Admin Portal**
- Centralized admin dashboard.
- Scholarship creation and management.
- Student and admin management.
- Document review and verification.
- Application approval and rejection.
- Student profile edit request management.
- Activity monitoring and report exports.

## 🛠️ Technology Stack

| Layer | Technologies |
|---|---|
| Backend | Python, Flask, REST APIs |
| Frontend | HTML, CSS, JavaScript |
| Database | SQLite |
| Security | OTP Verification, Password Hashing, Rate Limiting |

## ⚙️ Installation & Setup

**1. Install dependencies**
```bash
pip install -r requirements.txt
```

**2. Configure environment**

Copy `.env.example` to `.env` and configure the required environment variables.

**3. Initialize the application**
```bash
python seed.py
```

**4. Start the application**
```bash
python app.py
```

**5. Access the application**

```text
http://127.0.0.1:5000/app
```

## 🧪 Testing

Run the test suite:

```bash
python -m unittest discover -s tests -v
```

## 🚀 Project Vision

To make scholarship opportunities more accessible by simplifying eligibility assessment, scholarship discovery, and application management.

---

<div align="center">

### 🎓 FundMyFuture

**Empowering Students. Connecting Opportunities. Shaping Futures.**

</div>
