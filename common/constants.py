"""Values shared by several modules (single source of truth)."""

CATEGORIES = ("General", "OBC", "SC", "ST", "EWS", "Minority")
GENDERS = ("Male", "Female", "Other")
EDUCATION_LEVELS = ("School", "Undergraduate", "Postgraduate", "Diploma", "PhD")

# All 28 Indian states and 8 union territories
INDIAN_STATES = (
    "Andhra Pradesh",
    "Arunachal Pradesh",
    "Assam",
    "Bihar",
    "Chhattisgarh",
    "Goa",
    "Gujarat",
    "Haryana",
    "Himachal Pradesh",
    "Jharkhand",
    "Karnataka",
    "Kerala",
    "Madhya Pradesh",
    "Maharashtra",
    "Manipur",
    "Meghalaya",
    "Mizoram",
    "Nagaland",
    "Odisha",
    "Punjab",
    "Rajasthan",
    "Sikkim",
    "Tamil Nadu",
    "Telangana",
    "Tripura",
    "Uttar Pradesh",
    "Uttarakhand",
    "West Bengal",
    "Andaman and Nicobar Islands",
    "Chandigarh",
    "Dadra and Nagar Haveli and Daman and Diu",
    "Delhi",
    "Jammu and Kashmir",
    "Ladakh",
    "Lakshadweep",
    "Puducherry",
)

# Document types a student can upload / a scholarship can require
DOC_TYPES = (
    "marksheet", "income_certificate", "caste_certificate", "id_proof",
    "bonafide_certificate", "disability_certificate", "photo", "other",
)

DOC_LABELS = {
    "marksheet": "Academic Marksheet",
    "income_certificate": "Family Income Certificate",
    "caste_certificate": "Community / Caste Certificate",
    "id_proof": "Government ID Proof",
    "bonafide_certificate": "Bonafide Student Certificate",
    "disability_certificate": "Disability Certificate",
    "photo": "Passport-size Photograph",
    "other": "Other Supporting Document",
}

# Rejection reason presets offered to admins
REJECT_REASON_PRESETS = (
    "Blurry or unreadable scan",
    "Name mismatch with profile",
    "Document expired",
    "Wrong document type uploaded",
    "Missing official seal or signature",
    "Incomplete or cropped page",
)

# Application life-cycle
APPLICATION_STATUSES = ("Submitted", "Under Review", "Approved", "Rejected", "Withdrawn")
DOCUMENT_STATUSES = ("Pending", "Verified", "Rejected")

# Password policy special characters (single source of truth)
PASSWORD_SPECIALS = "@#$%^&*!?_-"
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128

