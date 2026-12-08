import streamlit as st
import pandas as pd
import numpy as np
import re
import json
import heapq
import requests
from bs4 import BeautifulSoup
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse

# ---------------- CONFIGURATION ----------------

st.set_page_config(
    page_title="Government Scheme & Grievance Portal",
    page_icon="🏛️",
    layout="wide"
)

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

CITIZENS_FILE = DATA_DIR / "citizens.csv"
SCHEMES_FILE = DATA_DIR / "schemes.csv"
APPLICATIONS_FILE = DATA_DIR / "applications.csv"
GRIEVANCES_FILE = DATA_DIR / "grievances.csv"
LOG_FILE = DATA_DIR / "activity_log.txt"

# ---------------- REGULAR EXPRESSIONS ----------------

# Demo citizen ID: 6-12 alphanumeric characters
ID_PATTERN = r"^[A-Za-z0-9]{6,12}$"

EMAIL_PATTERN = (
    r"^[A-Za-z0-9._%+-]+@"
    r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
)

PHONE_PATTERN = r"^[6-9]\d{9}$"

# Example reference: APP-20261208-123456
REFERENCE_PATTERN = r"^APP-\d{8}-\d{6}$"


# ---------------- FILE STORAGE ----------------

def save_data(df, filename):
    """Save a DataFrame in CSV and JSON formats."""
    df.to_csv(filename, index=False)

    json_file = filename.with_suffix(".json")

    df.to_json(
        json_file,
        orient="records",
        indent=4
    )


def log_activity(message):
    """Append an activity to the text log."""
    with open(LOG_FILE, "a", encoding="utf-8") as file:
        file.write(
            f"{datetime.now():%Y-%m-%d %H:%M:%S} | {message}\n"
        )


def load_data(filename, columns):
    """Load existing records or create an empty DataFrame."""
    if filename.exists():
        return pd.read_csv(filename, dtype=str).fillna("")

    return pd.DataFrame(columns=columns)


# ---------------- SAMPLE DATA ----------------

def initialize_data():
    if not CITIZENS_FILE.exists():
        citizens = pd.DataFrame([
            {
                "citizen_id": "CIT1001",
                "name": "Rahul Sharma",
                "age": 25,
                "income": 150000,
                "state": "Odisha",
                "email": "rahul@example.com",
                "phone": "9876543210"
            },
            {
                "citizen_id": "CIT1002",
                "name": "Priya Das",
                "age": 35,
                "income": 250000,
                "state": "Odisha",
                "email": "priya@example.com",
                "phone": "9876543211"
            }
        ])

        save_data(citizens, CITIZENS_FILE)

    if not SCHEMES_FILE.exists():
        schemes = pd.DataFrame([
            {
                "scheme_id": "SCH001",
                "name": "Student Scholarship",
                "description": "Financial support for eligible students.",
                "min_age": 18,
                "max_age": 30,
                "max_income": 300000,
                "state": "Odisha",
                "department": "Education",
                "website": "https://scholarship.odisha.gov.in"
            },
            {
                "scheme_id": "SCH002",
                "name": "Senior Citizen Assistance",
                "description": "Financial assistance for senior citizens.",
                "min_age": 60,
                "max_age": 100,
                "max_income": 200000,
                "state": "All",
                "department": "Social Welfare",
                "website": "https://www.india.gov.in"
            },
            {
                "scheme_id": "SCH003",
                "name": "Rural Housing Support",
                "description": "Housing assistance for eligible rural families.",
                "min_age": 18,
                "max_age": 100,
                "max_income": 250000,
                "state": "Odisha",
                "department": "Rural Development",
                "website": "https://rural.gov.in"
            }
        ])

        save_data(schemes, SCHEMES_FILE)

    if not APPLICATIONS_FILE.exists():
        save_data(
            pd.DataFrame(columns=[
                "reference", "citizen_id", "scheme_id",
                "date", "status"
            ]),
            APPLICATIONS_FILE
        )

    if not GRIEVANCES_FILE.exists():
        save_data(
            pd.DataFrame(columns=[
                "grievance_id", "citizen_id", "department",
                "category", "description", "priority",
                "date", "status"
            ]),
            GRIEVANCES_FILE
        )


initialize_data()

# ---------------- LOAD RECORDS ----------------

citizens = load_data(
    CITIZENS_FILE,
    ["citizen_id", "name", "age", "income",
     "state", "email", "phone"]
)

schemes = load_data(
    SCHEMES_FILE,
    ["scheme_id", "name", "description",
     "min_age", "max_age", "max_income",
     "state", "department", "website"]
)

applications = load_data(
    APPLICATIONS_FILE,
    ["reference", "citizen_id", "scheme_id",
     "date", "status"]
)

grievances = load_data(
    GRIEVANCES_FILE,
    ["grievance_id", "citizen_id", "department",
     "category", "description", "priority",
     "date", "status"]
)


# ---------------- HELPER FUNCTIONS ----------------

def citizen_exists(citizen_id):
    return citizen_id in citizens["citizen_id"].values


def get_citizen(citizen_id):
    result = citizens[
        citizens["citizen_id"] == citizen_id
    ]

    if result.empty:
        return None

    return result.iloc[0]


def check_eligibility(citizen, scheme):
    """Check predefined scheme eligibility conditions."""
    reasons = []

    age = int(citizen["age"])
    income = float(citizen["income"])

    if age < int(scheme["min_age"]):
        reasons.append("Age is below the minimum requirement.")

    if age > int(scheme["max_age"]):
        reasons.append("Age exceeds the maximum requirement.")

    if income > float(scheme["max_income"]):
        reasons.append("Income exceeds the scheme limit.")

    if (
        scheme["state"] != "All"
        and citizen["state"].lower() != scheme["state"].lower()
    ):
        reasons.append("Citizen's state does not match.")

    return len(reasons) == 0, reasons


def generate_reference():
    """Generate a unique application reference."""
    while True:
        number = np.random.randint(100000, 999999)

        reference = (
            f"APP-{datetime.now():%Y%m%d}-{number}"
        )

        if reference not in applications["reference"].values:
            return reference


def add_application(citizen_id, scheme_id):
    global applications

    reference = generate_reference()

    new_application = pd.DataFrame([{
        "reference": reference,
        "citizen_id": citizen_id,
        "scheme_id": scheme_id,
        "date": datetime.now().strftime("%Y-%m-%d"),
        "status": "Submitted"
    }])

    applications = pd.concat(
        [applications, new_application],
        ignore_index=True
    )

    save_data(applications, APPLICATIONS_FILE)
    log_activity(f"Application submitted: {reference}")

    return reference


def add_grievance(
    citizen_id, department, category,
    description, priority
):
    global grievances

    grievance_id = (
        f"GRV-{datetime.now():%Y%m%d%H%M%S}"
        f"-{np.random.randint(100, 999)}"
    )

    new_grievance = pd.DataFrame([{
        "grievance_id": grievance_id,
        "citizen_id": citizen_id,
        "department": department,
        "category": category,
        "description": description,
        "priority": priority,
        "date": datetime.now().strftime("%Y-%m-%d"),
        "status": "Pending"
    }])

    grievances = pd.concat(
        [grievances, new_grievance],
        ignore_index=True
    )

    save_data(grievances, GRIEVANCES_FILE)
    log_activity(f"Grievance registered: {grievance_id}")

    return grievance_id


def build_grievance_queue():
    """Return pending grievances ordered by priority."""
    queue = []

    priority_order = {
        "High": 1,
        "Medium": 2,
        "Low": 3
    }

    for index, grievance in grievances.iterrows():
        if grievance["status"] == "Pending":
            heapq.heappush(
                queue,
                (
                    priority_order.get(
                        grievance["priority"], 4
                    ),
                    index,
                    grievance["grievance_id"]
                )
            )

    return queue


# ---------------- SIDEBAR ----------------

st.sidebar.title("🏛️ Government Portal")

page = st.sidebar.radio(
    "Navigation",
    [
        "Dashboard",
        "Citizen Registration",
        "Government Schemes",
        "Apply for Scheme",
        "Application Tracking",
        "Public Grievances",
        "Department Processing",
        "Analytics & Reports",
        "Government Website Extractor",
        "Review Sentiment Miner"
    ]
)

st.sidebar.divider()

st.sidebar.caption(
    "Group 14 | Government Scheme and "
    "Public Grievance Management System"
)


# ---------------- DASHBOARD ----------------

if page == "Dashboard":
    st.title("Government Scheme & Grievance Portal")

    st.write(
        "A prototype for managing citizen services, "
        "government schemes, and public complaints."
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Citizens", len(citizens))
    col2.metric("Schemes", len(schemes))
    col3.metric("Applications", len(applications))
    col4.metric(
        "Pending Grievances",
        int((grievances["status"] == "Pending").sum())
    )

    st.subheader("Recent Applications")

    st.dataframe(
        applications.tail(5),
        use_container_width=True
    )

    st.subheader("Grievance Status")

    if not grievances.empty:
        counts = grievances["status"].value_counts()
        st.bar_chart(counts)
    else:
        st.info("No grievances have been registered.")

    st.info(
        "This prototype uses sample data and local files. "
        "Do not enter real Aadhaar numbers or sensitive "
        "citizen information."
    )


# ---------------- CITIZEN REGISTRATION ----------------

elif page == "Citizen Registration":
    st.title("Citizen Registration")

    with st.form("citizen_form"):
        citizen_id = st.text_input(
            "Citizen ID",
            placeholder="Example: CIT1003"
        )

        name = st.text_input("Full Name")

        age = st.number_input(
            "Age", min_value=1, max_value=120, value=25
        )

        income = st.number_input(
            "Annual Family Income (₹)",
            min_value=0,
            value=150000
        )

        state = st.text_input("State", value="Odisha")

        email = st.text_input("Email Address")
        phone = st.text_input("Mobile Number")

        submitted = st.form_submit_button(
            "Register Citizen"
        )

    if submitted:
        if not re.fullmatch(ID_PATTERN, citizen_id):
            st.error("Citizen ID must contain 6-12 letters or digits.")

        elif not re.fullmatch(EMAIL_PATTERN, email):
            st.error("Please enter a valid email address.")

        elif not re.fullmatch(PHONE_PATTERN, phone):
            st.error("Enter a valid 10-digit Indian mobile number.")

        elif citizen_exists(citizen_id):
            st.error("This Citizen ID is already registered.")

        elif phone in citizens["phone"].values:
            st.error("This mobile number is already registered.")

        else:
            new_citizen = pd.DataFrame([{
                "citizen_id": citizen_id,
                "name": name,
                "age": age,
                "income": income,
                "state": state,
                "email": email,
                "phone": phone
            }])

            citizens = pd.concat(
                [citizens, new_citizen],
                ignore_index=True
            )

            save_data(citizens, CITIZENS_FILE)
            log_activity(f"Citizen registered: {citizen_id}")

            st.success("Citizen registered successfully!")

    st.subheader("Registered Citizens")

    st.dataframe(citizens, use_container_width=True)


# ---------------- GOVERNMENT SCHEMES ----------------

elif page == "Government Schemes":
    st.title("Government Scheme Information")

    st.dataframe(schemes, use_container_width=True)

    st.subheader("Add a New Scheme")

    with st.form("scheme_form"):
        scheme_id = st.text_input("Scheme ID")
        scheme_name = st.text_input("Scheme Name")
        description = st.text_area("Description")

        min_age = st.number_input(
            "Minimum Age", min_value=0, value=18
        )

        max_age = st.number_input(
            "Maximum Age", min_value=0, value=100
        )

        max_income = st.number_input(
            "Maximum Annual Income (₹)",
            min_value=0,
            value=300000
        )

        scheme_state = st.text_input(
            "Eligible State",
            value="Odisha"
        )

        department = st.selectbox(
            "Department",
            [
                "Education",
                "Social Welfare",
                "Rural Development",
                "Agriculture",
                "Health",
                "Other"
            ]
        )

        website = st.text_input("Official Website URL")

        add_scheme = st.form_submit_button("Add Scheme")

    if add_scheme:
        if not scheme_id or not scheme_name:
            st.error("Scheme ID and name are required.")

        elif scheme_id in schemes["scheme_id"].values:
            st.error("Scheme ID already exists.")

        elif min_age > max_age:
            st.error("Minimum age cannot exceed maximum age.")

        else:
            new_scheme = pd.DataFrame([{
                "scheme_id": scheme_id,
                "name": scheme_name,
                "description": description,
                "min_age": min_age,
                "max_age": max_age,
                "max_income": max_income,
                "state": scheme_state,
                "department": department,
                "website": website
            }])

            schemes = pd.concat(
                [schemes, new_scheme],
                ignore_index=True
            )

            save_data(schemes, SCHEMES_FILE)
            log_activity(f"Scheme added: {scheme_id}")

            st.success("Scheme added successfully!")


# ---------------- APPLY FOR SCHEME ----------------

elif page == "Apply for Scheme":
    st.title("Scheme Eligibility & Application")

    if citizens.empty or schemes.empty:
        st.warning("Register a citizen and add a scheme first.")

    else:
        citizen_id = st.selectbox(
            "Select Citizen",
            citizens["citizen_id"].tolist()
        )

        scheme_id = st.selectbox(
            "Select Scheme",
            schemes["scheme_id"].tolist(),
            format_func=lambda x: (
                schemes.loc[
                    schemes["scheme_id"] == x, "name"
                ].iloc[0]
            )
        )

        if st.button("Check Eligibility"):
            citizen = get_citizen(citizen_id)

            scheme = schemes[
                schemes["scheme_id"] == scheme_id
            ].iloc[0]

            eligible, reasons = check_eligibility(
                citizen, scheme
            )

            if eligible:
                st.success("Citizen is eligible for this scheme.")
            else:
                st.error("Citizen is not eligible.")
                for reason in reasons:
                    st.write(f"- {reason}")

        if st.button("Submit Application"):
            citizen = get_citizen(citizen_id)

            scheme = schemes[
                schemes["scheme_id"] == scheme_id
            ].iloc[0]

            eligible, reasons = check_eligibility(
                citizen, scheme
            )

            if not eligible:
                st.error(
                    "Application cannot be submitted. "
                    "Eligibility conditions are not satisfied."
                )

            elif (
                (applications["citizen_id"] == citizen_id)
                & (applications["scheme_id"] == scheme_id)
                & (applications["status"] != "Rejected")
            ).any():
                st.warning(
                    "An active application already exists."
                )

            else:
                reference = add_application(
                    citizen_id, scheme_id
                )

                st.success(
                    f"Application submitted! Reference: {reference}"
                )


# ---------------- APPLICATION TRACKING ----------------

elif page == "Application Tracking":
    st.title("Application Status Tracking")

    reference = st.text_input(
        "Enter Application Reference",
        placeholder="APP-20261208-123456"
    )

    if st.button("Track Application"):
        if not re.fullmatch(REFERENCE_PATTERN, reference):
            st.error("Invalid application reference format.")

        else:
            result = applications[
                applications["reference"] == reference
            ]

            if result.empty:
                st.error("Application reference not found.")
            else:
                st.dataframe(result, use_container_width=True)

    st.subheader("All Applications")
    st.dataframe(applications, use_container_width=True)


# ---------------- PUBLIC GRIEVANCES ----------------

elif page == "Public Grievances":
    st.title("Public Grievance Registration")

    with st.form("grievance_form"):
        citizen_id = st.selectbox(
            "Citizen ID",
            citizens["citizen_id"].tolist()
        )

        department = st.selectbox(
            "Department",
            [
                "Education",
                "Social Welfare",
                "Rural Development",
                "Agriculture",
                "Health",
                "Other"
            ]
        )

        category = st.selectbox(
            "Grievance Category",
            [
                "Application Delay",
                "Payment Issue",
                "Eligibility Issue",
                "Staff Behaviour",
                "Technical Problem",
                "Other"
            ]
        )

        description = st.text_area(
            "Describe Your Grievance"
        )

        priority = st.selectbox(
            "Priority",
            ["Low", "Medium", "High"]
        )

        submit_grievance = st.form_submit_button(
            "Submit Grievance"
        )

    if submit_grievance:
        if not description.strip():
            st.error("Please enter a grievance description.")

        else:
            grievance_id = add_grievance(
                citizen_id,
                department,
                category,
                description,
                priority
            )

            st.success(
                f"Grievance registered: {grievance_id}"
            )

    st.subheader("Grievance Records")

    st.dataframe(grievances, use_container_width=True)


# ---------------- DEPARTMENT PROCESSING ----------------

elif page == "Department Processing":
    st.title("Department Grievance Processing")

    queue = build_grievance_queue()

    st.write(f"Pending grievances in queue: {len(queue)}")

    if queue:
        st.subheader("Priority Queue")

        queue_data = []

        for priority, index, grievance_id in sorted(queue):
            grievance = grievances.loc[index]

            queue_data.append({
                "Grievance ID": grievance_id,
                "Priority": grievance["priority"],
                "Department": grievance["department"],
                "Category": grievance["category"],
                "Date": grievance["date"]
            })

        st.dataframe(
            pd.DataFrame(queue_data),
            use_container_width=True
        )

        selected_id = st.selectbox(
            "Select Grievance to Process",
            [item[2] for item in sorted(queue)]
        )

        new_status = st.selectbox(
            "Update Status",
            ["In Progress", "Resolved", "Rejected"]
        )

        if st.button("Update Grievance"):
            grievances.loc[
                grievances["grievance_id"] == selected_id,
                "status"
            ] = new_status

            save_data(grievances, GRIEVANCES_FILE)

            log_activity(
                f"Grievance {selected_id} updated to {new_status}"
            )

            st.success("Grievance status updated!")
            st.rerun()

    else:
        st.success("No pending grievances.")

    st.subheader("All Grievances")
    st.dataframe(grievances, use_container_width=True)


# ---------------- ANALYTICS & REPORTS ----------------

elif page == "Analytics & Reports":
    st.title("Analytics & Reports")

    st.subheader("Application Statistics")

    if not applications.empty:
        application_counts = (
            applications["status"].value_counts()
        )

        st.bar_chart(application_counts)

        st.write(
            "Total applications:",
            len(applications)
        )

        st.write(
            "Application resolution rate:",
            f"{(applications['status'].eq('Approved').mean() * 100):.2f}%"
        )

    else:
        st.info("No applications available for analysis.")

    st.subheader("Grievance Statistics")

    if not grievances.empty:
        col1, col2 = st.columns(2)

        with col1:
            st.write("Grievances by Category")
            st.bar_chart(
                grievances["category"].value_counts()
            )

        with col2:
            st.write("Grievances by Department")
            st.bar_chart(
                grievances["department"].value_counts()
            )

        st.write("Resolution Statistics")

        total = len(grievances)

        resolved = (
            grievances["status"] == "Resolved"
        ).sum()

        resolution_rate = (
            resolved / total * 100 if total else 0
        )

        st.metric(
            "Grievance Resolution Rate",
            f"{resolution_rate:.2f}%"
        )

        # NumPy analysis
        priorities = grievances["priority"].map({
            "High": 3,
            "Medium": 2,
            "Low": 1
        }).fillna(0).to_numpy()

        st.write(
            "Average Grievance Priority Score:",
            round(float(np.mean(priorities)), 2)
        )

    else:
        st.info("No grievances available for analysis.")

    st.subheader("Generate Citizen Application Report")

    citizen_id = st.selectbox(
        "Select Citizen for Report",
        citizens["citizen_id"].tolist()
    )

    if st.button("Generate Citizen Report"):
        citizen = get_citizen(citizen_id)

        citizen_apps = applications[
            applications["citizen_id"] == citizen_id
        ]

        citizen_grievances = grievances[
            grievances["citizen_id"] == citizen_id
        ]

        report = {
            "citizen": citizen.to_dict(),
            "applications": citizen_apps.to_dict(
                orient="records"
            ),
            "grievances": citizen_grievances.to_dict(
                orient="records"
            )
        }

        report_json = json.dumps(
            report, indent=4, default=str
        )

        st.download_button(
            "Download Citizen Report",
            data=report_json,
            file_name=f"{citizen_id}_report.json",
            mime="application/json"
        )

    st.subheader("Department-wise Grievance Summary")

    if not grievances.empty:
        summary = grievances.groupby(
            ["department", "status"]
        ).size().unstack(fill_value=0)

        st.dataframe(summary, use_container_width=True)

        st.download_button(
            "Download Department Summary CSV",
            data=summary.to_csv().encode("utf-8"),
            file_name="department_summary.csv",
            mime="text/csv"
        )

    st.subheader("Export All Records")

    export_files = {
        "citizens.csv": citizens,
        "schemes.csv": schemes,
        "applications.csv": applications,
        "grievances.csv": grievances
    }

    for filename, df in export_files.items():
        st.download_button(
            f"Download {filename}",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name=filename,
            mime="text/csv",
            key=filename
        )


# ---------------- GOVERNMENT WEBSITE EXTRACTOR ----------------

elif page == "Government Website Extractor":
    st.title("Government Website Information Extractor")

    st.write(
        "Enter a permitted government website URL to "
        "extract visible text from its public page."
    )

    url = st.text_input(
        "Government Website URL",
        placeholder="https://example.gov.in"
    )

    if st.button("Extract Website Information"):
        parsed_url = urlparse(url)

        if parsed_url.scheme != "https":
            st.error("Only HTTPS websites are allowed.")

        elif not (
            parsed_url.hostname
            and (
                parsed_url.hostname.endswith(".gov.in")
                or parsed_url.hostname.endswith(".nic.in")
                or parsed_url.hostname.endswith(".gov")
            )
        ):
            st.error(
                "Please enter a government domain "
                "ending in .gov.in, .nic.in, or .gov."
            )

        else:
            try:
                response = requests.get(
                    url,
                    timeout=10,
                    headers={
                        "User-Agent": "StudentProjectPrototype/1.0"
                    }
                )

                response.raise_for_status()

                soup = BeautifulSoup(
                    response.text,
                    "html.parser"
                )

                # Remove scripts and styling
                for tag in soup([
                    "script", "style", "nav",
                    "footer", "header"
                ]):
                    tag.decompose()

                title = (
                    soup.title.get_text(strip=True)
                    if soup.title else "Government Website"
                )

                text = soup.get_text(
                    separator="\n",
                    strip=True
                )

                st.subheader(title)
                st.text_area(
                    "Extracted Website Content",
                    text[:10000],
                    height=300
                )

                st.download_button(
                    "Download Extracted Text",
                    data=text,
                    file_name="government_website.txt",
                    mime="text/plain"
                )

                log_activity(f"Website extracted: {url}")

            except requests.RequestException as error:
                st.error(f"Website extraction failed: {error}")


# ---------------- REVIEW SENTIMENT MINER ----------------

elif page == "Review Sentiment Miner":
    st.title("Review Sentiment Miner")
    st.write(
        "Analyze customer reviews using sentiment keywords, "
        "negation handling, intensifiers and complaint phrases."
    )

    positive_words = {
        "good", "excellent", "happy", "great", "amazing",
        "best", "wonderful", "fast", "helpful", "satisfied", "love"
    }
    negative_words = {
        "bad", "poor", "worst", "slow", "terrible", "hate",
        "disappointed", "damaged", "awful", "useless", "late"
    }
    intensifiers = {
        "very": 2, "extremely": 3, "really": 2,
        "too": 2, "highly": 2
    }
    negations = {"not", "never", "no", "hardly"}
    negation_window = 3

    stopwords = {
        "the", "is", "a", "an", "and", "or", "was", "were",
        "to", "of", "in", "it", "this", "that", "for", "with",
        "on", "my", "i", "we", "they", "but", "very", "really",
        "extremely", "too", "am", "are", "about"
    }

    # Twenty reviews with hand-labelled expected sentiment.
    labelled_reviews = [
        ("The product is good", "Positive"),
        ("The service is excellent", "Positive"),
        ("Very good product", "Positive"),
        ("Extremely bad quality", "Negative"),
        ("The delivery was slow", "Negative"),
        ("I am happy with the product", "Positive"),
        ("The product is not good", "Negative"),
        ("The service is not very good", "Negative"),
        ("The quality is very poor", "Negative"),
        ("I love this product", "Positive"),
        ("The product is terrible", "Negative"),
        ("The delivery was excellent", "Positive"),
        ("Very disappointed with service", "Negative"),
        ("The product is amazing", "Positive"),
        ("The product is damaged", "Negative"),
        ("The service is not bad", "Positive"),
        ("The product is wonderful", "Positive"),
        ("The delivery is extremely late", "Negative"),
        ("The product is okay", "No Signal"),
        ("Nothing special about this item", "No Signal")
    ]

    def tokenize_review(review):
        return re.findall(r"[a-zA-Z]+", review.lower())

    def analyze_review(review):
        words = tokenize_review(review)
        total_score = 0
        matched_words = []

        for index, word in enumerate(words):
            if word not in positive_words and word not in negative_words:
                continue

            matched_words.append(word)
            word_score = 1 if word in positive_words else -1

            # A negation in the previous N words reverses the sentiment.
            previous_words = words[max(0, index - negation_window):index]
            if any(previous in negations for previous in previous_words):
                word_score *= -1

            # An intensifier immediately before the sentiment word
            # increases the strength of that word's score.
            if index > 0 and words[index - 1] in intensifiers:
                word_score *= intensifiers[words[index - 1]]

            total_score += word_score

        if not matched_words:
            sentiment = "No Signal"
        elif total_score > 0:
            sentiment = "Positive"
        elif total_score < 0:
            sentiment = "Negative"
        else:
            sentiment = "Neutral"

        return sentiment, total_score, matched_words

    st.subheader("1. Analyse the 20 hand-labelled reviews")
    analysis_rows = []
    actual_labels = []
    predicted_labels = []

    for review, expected in labelled_reviews:
        predicted, score, matched = analyze_review(review)
        actual_labels.append(expected)
        predicted_labels.append(predicted)
        analysis_rows.append({
            "Review": review,
            "Expected Sentiment": expected,
            "Predicted Sentiment": predicted,
            "Score": score,
            "Matched Keywords": ", ".join(matched) if matched else "None"
        })

    st.dataframe(pd.DataFrame(analysis_rows), use_container_width=True)

    st.subheader("2. Sentiment summary")
    positive_count = predicted_labels.count("Positive")
    negative_count = predicted_labels.count("Negative")
    neutral_count = predicted_labels.count("Neutral")
    no_signal_count = predicted_labels.count("No Signal")

    metric1, metric2, metric3, metric4 = st.columns(4)
    metric1.metric("Positive", positive_count)
    metric2.metric("Negative", negative_count)
    metric3.metric("Neutral", neutral_count)
    metric4.metric("No Signal", no_signal_count)

    st.subheader("3. Precision check against 20 labelled reviews")
    # Positive-class precision = TP / (TP + FP).
    true_positive = sum(
        actual == "Positive" and predicted == "Positive"
        for actual, predicted in zip(actual_labels, predicted_labels)
    )
    false_positive = sum(
        actual != "Positive" and predicted == "Positive"
        for actual, predicted in zip(actual_labels, predicted_labels)
    )
    positive_precision = (
        true_positive / (true_positive + false_positive) * 100
        if true_positive + false_positive else 0
    )
    correct_predictions = sum(
        actual == predicted
        for actual, predicted in zip(actual_labels, predicted_labels)
    )
    accuracy = correct_predictions / len(labelled_reviews) * 100

    check1, check2, check3 = st.columns(3)
    check1.metric("Positive true positives", true_positive)
    check2.metric("Positive false positives", false_positive)
    check3.metric("Positive precision", f"{positive_precision:.2f}%")
    st.metric("Overall accuracy", f"{accuracy:.2f}%")
    st.caption(
        "Precision is calculated for the Positive class. Accuracy is the "
        "percentage of all 20 predictions matching the hand-labelled results. "
        "This is a small demonstration set, not a measure of real-world performance."
    )

    st.subheader("4. Complaint phrase extraction (bigrams)")
    complaint_bigrams = []
    for review, expected in labelled_reviews:
        words = tokenize_review(review)
        for index in range(len(words) - 1):
            first_word = words[index]
            second_word = words[index + 1]
            if first_word in stopwords or second_word in stopwords:
                continue
            if first_word in negative_words or second_word in negative_words:
                complaint_bigrams.append(first_word + " " + second_word)

    if complaint_bigrams:
        bigram_counts = pd.Series(complaint_bigrams).value_counts()
        bigram_table = pd.DataFrame({
            "Complaint Bigram": bigram_counts.index,
            "Frequency": bigram_counts.values
        })
        st.dataframe(bigram_table, use_container_width=True)
    else:
        st.info("No complaint phrases found.")

    st.subheader("5. Test your own review")
    custom_review = st.text_area(
        "Enter a customer review",
        placeholder="Example: The product is not very good"
    )
    if st.button("Analyse Review", key="analyse_custom_review"):
        if custom_review.strip():
            custom_sentiment, custom_score, custom_matches = analyze_review(custom_review)
            st.write("**Sentiment:**", custom_sentiment)
            st.write("**Score:**", custom_score)
            st.write(
                "**Matched keywords:**",
                ", ".join(custom_matches) if custom_matches else "None"
            )
        else:
            st.warning("Please enter a review before analysing.")


# ---------------- FOOTER ----------------

st.sidebar.divider()

st.sidebar.caption(
    "Academic prototype | Python, Streamlit, "
    "Pandas, NumPy, CSV, JSON"
)