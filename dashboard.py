import streamlit as st
import pandas as pd
from datetime import datetime
import os
import warnings
warnings.filterwarnings("ignore")

# --- CONFIG ---
st.set_page_config(page_title="Sales Dashboard", page_icon=":bar_chart:", layout="wide")
st.title(":bar_chart: Title Dito wag kalimutan nasa pinakataaas")
st.markdown("<style>div.block-container{padding-top:2rem;}</style>", unsafe_allow_html=True)

# --- History file ---
HISTORY_FILE = "update_history.csv"
CODE_MARKER_FILE = "dashboard.py"  # track this file's last modified time

# Load history if file exists
if os.path.exists(HISTORY_FILE):
    update_history = pd.read_csv(HISTORY_FILE).to_dict("records")
else:
    update_history = []

# Get last modified time of the code (safe check)
if os.path.exists(CODE_MARKER_FILE):
    last_modified = os.path.getmtime(CODE_MARKER_FILE)
    last_modified_dt = datetime.fromtimestamp(last_modified).strftime("%Y-%m-%d %H:%M:%S")

    # If history is empty OR last logged update is older than current file change → log a new update
    if not update_history or update_history[-1]["time"] != last_modified_dt:
        update_type = "🛠️ Code Update"
        update_history.append({"type": update_type, "time": last_modified_dt})
        pd.DataFrame(update_history).to_csv(HISTORY_FILE, index=False)

# --- Show latest code update at the top ---
if update_history:
    latest_update = update_history[-1]["time"]
    st.success(f"🛠️ Last Code Update: **{latest_update}**")

# --- Full history in expander ---
with st.expander("📜 Code Update History"):
    for i, row in enumerate(reversed(update_history), start=1):
        st.write(f"{i}. {row['type']} @ {row['time']}")

    # ✅ Download button
    df_history = pd.DataFrame(update_history)
    st.download_button(
        label="📥 Download Full History as CSV",
        data=df_history.to_csv(index=False).encode("utf-8"),
        file_name="update_history.csv",
        mime="text/csv"
    )


# --- FILE UPLOAD (4 required files) ---
uploaded_files = st.file_uploader(
    "📂 Upload your 4 JSON files (customers, estimates, invoices, jobs)",
    type=["json"],
    accept_multiple_files=True
)

df_customers, df_estimates, df_invoices, df_jobs = None, None, None, None

import pathlib
error_dir = pathlib.Path("ERROR")
def load_json_if_exists(filename):
    file_path = error_dir / filename
    if file_path.exists():
        return pd.read_json(file_path, encoding="ISO-8859-1")
    else:
        st.error(f"{filename} not found in ERROR folder.")
        return None

if uploaded_files:
    for f in uploaded_files:
        fname = f.name.lower()
        if "customers" in fname:
            df_customers = pd.read_json(f, encoding="ISO-8859-1")
        elif "estimates" in fname:
            df_estimates = pd.read_json(f, encoding="ISO-8859-1")
        elif "invoices" in fname:
            df_invoices = pd.read_json(f, encoding="ISO-8859-1")
        elif "jobs" in fname:
            df_jobs = pd.read_json(f, encoding="ISO-8859-1")

    # Live checklist
    st.subheader(":clipboard: Upload Checklist")
    st.write(f"{':white_check_mark:' if df_customers is not None else ':x:'} Customers")
    st.write(f"{':white_check_mark:' if df_estimates is not None else ':x:'} Estimates")
    st.write(f"{':white_check_mark:' if df_invoices is not None else ':x:'} Invoices")
    st.write(f"{':white_check_mark:' if df_jobs is not None else ':x:'} Jobs")

else:
    # No files uploaded, try to load from ERROR folder
    st.warning("No files uploaded. Loading default datasets from ERROR folder.")
    df_customers = load_json_if_exists("customers_data.json")
    df_estimates = load_json_if_exists("estimates_data.json")
    df_invoices = load_json_if_exists("invoices_data.json")
    df_jobs = load_json_if_exists("jobs_data.json")

# --- Proceed only if all 4 are loaded ---
if all([df_customers is not None, df_estimates is not None, df_invoices is not None, df_jobs is not None]):
    st.success("✅ All 4 JSON files loaded successfully!")
    if uploaded_files:
        st.write("📂 Uploaded files:", [f.name for f in uploaded_files])
    else:
        st.write("📂 Loaded default files from ERROR folder.")

    # Row counts (dashboard overview)
    st.subheader(":bar_chart: Dataset Overview")
    st.write(f":busts_in_silhouette: **Customers:** {len(df_customers)}")
    st.write(f":page_facing_up: **Estimates:** {len(df_estimates)}")
    st.write(f":receipt: **Invoices:** {len(df_invoices)}")
    st.write(f":clipboard: **Jobs:** {len(df_jobs)}")

    # -----------------------
    # --- INVOICES SECTION ---
    # -----------------------
    if "invoice_date" in df_invoices.columns:
        df_invoices["Invoice Date"] = pd.to_datetime(df_invoices["invoice_date"], errors="coerce", utc=True)
        try:
            df_invoices["Invoice Date"] = df_invoices["Invoice Date"].dt.tz_localize(None)
        except:
            pass

        col1, col2 = st.columns((2))
        startDate_inv = df_invoices["Invoice Date"].min()
        endDate_inv = df_invoices["Invoice Date"].max()

        with col1:
            inv_date1 = st.date_input("📅 Start Date (Invoices)", startDate_inv.date() if pd.notnull(startDate_inv) else None)
        with col2:
            inv_date2 = st.date_input("📅 End Date (Invoices)", endDate_inv.date() if pd.notnull(endDate_inv) else None)

        if inv_date1 is not None and inv_date2 is not None:
            d1_inv = pd.to_datetime(inv_date1)
            d2_inv = pd.to_datetime(inv_date2)

            df_invoices_filtered = df_invoices[(df_invoices["Invoice Date"] >= d1_inv) & (df_invoices["Invoice Date"] <= d2_inv)].copy()

            st.success("✅ Invoices filtered by selected date range.")
            st.subheader("👀 Preview Filtered Invoices")
            st.dataframe(df_invoices_filtered.head(10))

            st.download_button(
                label="📥 Download Filtered Invoices as CSV",
                data=df_invoices_filtered.to_csv(index=False).encode("utf-8"),
                file_name="filtered_invoices.csv",
                mime="text/csv"
            )
    else:
        st.warning("⚠️ 'invoice_date' column not found in invoices.json")

# -----------------------
# --- CUSTOMERS SECTION ---
# -----------------------
def _format_addresses(addrs):
    """
    Returns a list of dicts: [{'type': ..., 'full_address': ...}, ...]
    """
    result = []
    if not isinstance(addrs, list) or len(addrs) == 0:
        return [{"type": "", "full_address": ""}]
    for a in addrs:
        typ = a.get("type","")
        street = a.get("street") or ""
        line2 = a.get("street_line_2") or ""
        city = a.get("city") or ""
        state = a.get("state") or ""
        zipc = a.get("zip") or ""
        country = a.get("country") or ""
        full_addr = ", ".join([p for p in [street, line2, city, state, zipc, country] if p])
        result.append({"type": typ, "full_address": full_addr})
    return result

def _join_tags(tags):
    if isinstance(tags, list):
        return ", ".join([str(t) for t in tags])
    return ""

def _primary_contact(row):
    for col in ["mobile_number", "work_number", "home_number", "email"]:
        val = row.get(col)
        if pd.notnull(val) and str(val).strip() != "":
            return val
    return ""

# Flatten customers
df_customers_flat = df_customers.copy()
for col in ["first_name", "last_name", "email", "mobile_number", "home_number", "work_number",
            "company_name", "company_id", "notes", "lead_source", "created_at", "updated_at", "tags", "addresses", "id"]:
    if col not in df_customers_flat.columns:
        df_customers_flat[col] = pd.NA

df_customers_flat["full_name"] = (df_customers_flat["first_name"].fillna("") + " " + df_customers_flat["last_name"].fillna("")).str.strip()
df_customers_flat["tags_str"] = df_customers_flat["tags"].apply(_join_tags)
df_customers_flat["primary_contact"] = df_customers_flat.apply(_primary_contact, axis=1)

# --- Separate address type and full address ---
def extract_address_type(addrs):
    if isinstance(addrs, list) and len(addrs) > 0:
        return ", ".join([a.get("type","") for a in addrs if a])
    return ""

def extract_address_full(addrs):
    if isinstance(addrs, list) and len(addrs) > 0:
        return ", ".join([", ".join(filter(None,[a.get("street") or "", a.get("street_line_2") or "", a.get("city") or "", a.get("state") or "", a.get("zip") or "", a.get("country") or ""])) for a in addrs if a])
    return ""

df_customers_flat["address_type"] = df_customers_flat["addresses"].apply(extract_address_type)
df_customers_flat["address_full"] = df_customers_flat["addresses"].apply(extract_address_full)

# Dates normalization
if "created_at" in df_customers_flat.columns:
    df_customers_flat["Created Date"] = pd.to_datetime(df_customers_flat["created_at"], errors="coerce", utc=True)
    try:
        df_customers_flat["Created Date"] = df_customers_flat["Created Date"].dt.tz_localize(None)
    except:
        pass
if "updated_at" in df_customers_flat.columns:
    df_customers_flat["Updated Date"] = pd.to_datetime(df_customers_flat["updated_at"], errors="coerce", utc=True)
    try:
        df_customers_flat["Updated Date"] = df_customers_flat["Updated Date"].dt.tz_localize(None)
    except:
        pass

# Columns to display
display_cols = [
    "id", "full_name", "first_name", "last_name", "company_name", "company_id",
    "primary_contact", "email", "mobile_number", "work_number", "home_number",
    "tags_str", "address_type", "address_full", "notes", "lead_source", "Created Date", "Updated Date"
]
display_cols = [c for c in display_cols if c in df_customers_flat.columns]

st.subheader("👥 Customers - Full Info")
st.dataframe(df_customers_flat[display_cols].head(20))

st.download_button(
    label="📥 Download Full Customers (flattened) as CSV",
    data=df_customers_flat[display_cols].to_csv(index=False).encode("utf-8"),
    file_name="customers_full_flattened.csv",
    mime="text/csv"
)

# -----------------------
# --- ESTIMATES SECTION ---
# -----------------------
if df_estimates is not None:
    df_estimates_flat = df_estimates.copy()

    # Customer info safely
    df_estimates_flat["customer_id"] = df_estimates_flat["customer"].apply(lambda x: x.get("id") if isinstance(x, dict) else "")
    df_estimates_flat["customer_name"] = df_estimates_flat["customer"].apply(lambda x: ((x.get("first_name") or "") + " " + (x.get("last_name") or "")).strip() if isinstance(x, dict) else "")
    df_estimates_flat["customer_email"] = df_estimates_flat["customer"].apply(lambda x: x.get("email") if isinstance(x, dict) else "")
    df_estimates_flat["customer_mobile"] = df_estimates_flat["customer"].apply(lambda x: x.get("mobile_number") if isinstance(x, dict) else "")
    df_estimates_flat["customer_notes"] = df_estimates_flat["customer"].apply(lambda x: x.get("notes") if isinstance(x, dict) else "")

    # Address info safely
    df_estimates_flat["address_type"] = df_estimates_flat["address"].apply(lambda x: x.get("type") if isinstance(x, dict) else "")
    df_estimates_flat["address_full"] = df_estimates_flat["address"].apply(
        lambda x: ", ".join(filter(None, [x.get("street") or "", x.get("street_line_2") or "", x.get("city") or "", x.get("state") or "", x.get("zip") or "", x.get("country") or ""])) if isinstance(x, dict) else ""
    )

    # Work timestamps safely
    df_estimates_flat["on_my_way_at"] = df_estimates_flat["work_timestamps"].apply(lambda x: x.get("on_my_way_at") if isinstance(x, dict) else "")
    df_estimates_flat["started_at"] = df_estimates_flat["work_timestamps"].apply(lambda x: x.get("started_at") if isinstance(x, dict) else "")
    df_estimates_flat["completed_at"] = df_estimates_flat["work_timestamps"].apply(lambda x: x.get("completed_at") if isinstance(x, dict) else "")

    # Schedule safely
    df_estimates_flat["scheduled_start"] = df_estimates_flat["schedule"].apply(lambda x: x.get("scheduled_start") if isinstance(x, dict) else "")
    df_estimates_flat["scheduled_end"] = df_estimates_flat["schedule"].apply(lambda x: x.get("scheduled_end") if isinstance(x, dict) else "")

    # Assigned employees
    def extract_employee_names(emp_list):
        if isinstance(emp_list, list) and emp_list:
            return ", ".join([e.get("first_name","") for e in emp_list if e])
        return ""
    df_estimates_flat["assigned_employees_names"] = df_estimates_flat["assigned_employees"].apply(extract_employee_names)

    # Estimate options
    def extract_options(options_list):
        if isinstance(options_list, list) and options_list:
            return ", ".join([o.get("name","") + "($" + str(o.get("total_amount",0)) + ")" for o in options_list if o])
        return ""
    df_estimates_flat["options_summary"] = df_estimates_flat["options"].apply(extract_options)

    # Normalize datetime
    df_estimates_flat["created_at"] = pd.to_datetime(df_estimates_flat["created_at"], errors="coerce", utc=True).dt.tz_localize(None)
    df_estimates_flat["updated_at"] = pd.to_datetime(df_estimates_flat["updated_at"], errors="coerce", utc=True).dt.tz_localize(None)

    display_cols_est = [
        "id", "estimate_number", "work_status", "lead_source",
        "customer_id", "customer_name", "customer_email", "customer_mobile", "customer_notes",
        "address_type", "address_full",
        "created_at", "updated_at",
        "on_my_way_at", "started_at", "completed_at",
        "scheduled_start", "scheduled_end",
        "assigned_employees_names", "options_summary",
        "message_from_pro", "notes"
    ]

    st.subheader("📄 Estimates - Full Info")
    st.dataframe(df_estimates_flat[display_cols_est].head(20))
    st.download_button(
        label="📥 Download Full Estimates CSV",
        data=df_estimates_flat[display_cols_est].to_csv(index=False).encode("utf-8"),
        file_name="estimates_full.csv",
        mime="text/csv"
    )

    # Estimates Date Filter
    show_estimates_filter = st.checkbox("📄 Show Estimates by Date")
    if show_estimates_filter:
        startDate_est = df_estimates_flat["created_at"].min()
        endDate_est = df_estimates_flat["created_at"].max()
        col1, col2 = st.columns(2)
        with col1:
            est_date1 = st.date_input("📅 Start Date (Estimates)", startDate_est.date() if pd.notnull(startDate_est) else None)
        with col2:
            est_date2 = st.date_input("📅 End Date (Estimates)", endDate_est.date() if pd.notnull(endDate_est) else None)
        if est_date1 is not None and est_date2 is not None:
            d1_est = pd.to_datetime(est_date1)
            d2_est = pd.to_datetime(est_date2)
            df_estimates_filtered = df_estimates_flat[(df_estimates_flat["created_at"] >= d1_est) & (df_estimates_flat["created_at"] <= d2_est)].copy()
            st.success("✅ Estimates filtered by selected date range.")
            st.dataframe(df_estimates_filtered[display_cols_est].head(10))
            st.download_button(
                label="📥 Download Filtered Estimates as CSV",
                data=df_estimates_filtered[display_cols_est].to_csv(index=False).encode("utf-8"),
                file_name="filtered_estimates.csv",
                mime="text/csv"
            )
            
# --- JOBS SECTION ---
if df_jobs is not None:
    # Flatten jobs
    df_jobs_flat = df_jobs.copy()

    # --- Customer info ---
    df_jobs_flat["customer_id"] = df_jobs_flat["customer"].apply(lambda x: x.get("id") if isinstance(x, dict) else None)
    df_jobs_flat["customer_name"] = df_jobs_flat["customer"].apply(
    lambda x: (str(x.get("first_name") or "") + " " + str(x.get("last_name") or "")).strip() if isinstance(x, dict) else ""
    )
    df_jobs_flat["customer_email"] = df_jobs_flat["customer"].apply(lambda x: x.get("email") if isinstance(x, dict) else None)
    df_jobs_flat["customer_mobile"] = df_jobs_flat["customer"].apply(lambda x: x.get("mobile_number") if isinstance(x, dict) else None)
    df_jobs_flat["customer_notes"] = df_jobs_flat["customer"].apply(lambda x: x.get("notes") if isinstance(x, dict) else None)
    df_jobs_flat["customer_tags"] = df_jobs_flat["customer"].apply(lambda x: ", ".join(x.get("tags",[])) if isinstance(x, dict) else "")

    # --- Address info ---
    df_jobs_flat["address_type"] = df_jobs_flat["address"].apply(lambda x: x.get("type") if isinstance(x, dict) else None)
    df_jobs_flat["address_full"] = df_jobs_flat["address"].apply(
        lambda x: ", ".join(filter(None, [x.get("street"), x.get("street_line_2"), x.get("city"), x.get("state"), x.get("zip"), x.get("country")])) 
        if isinstance(x, dict) else None
    )

    # --- Work timestamps ---
    df_jobs_flat["on_my_way_at"] = df_jobs_flat["work_timestamps"].apply(lambda x: x.get("on_my_way_at") if isinstance(x, dict) else None)
    df_jobs_flat["started_at"] = df_jobs_flat["work_timestamps"].apply(lambda x: x.get("started_at") if isinstance(x, dict) else None)
    df_jobs_flat["completed_at"] = df_jobs_flat["work_timestamps"].apply(lambda x: x.get("completed_at") if isinstance(x, dict) else None)

    # --- Schedule ---
    df_jobs_flat["scheduled_start"] = df_jobs_flat["schedule"].apply(lambda x: x.get("scheduled_start") if isinstance(x, dict) else None)
    df_jobs_flat["scheduled_end"] = df_jobs_flat["schedule"].apply(lambda x: x.get("scheduled_end") if isinstance(x, dict) else None)
    df_jobs_flat["arrival_window"] = df_jobs_flat["schedule"].apply(lambda x: x.get("arrival_window") if isinstance(x, dict) else None)

    # --- Assigned employees: explode into separate rows ---
    df_jobs_flat["assigned_employees"] = df_jobs_flat["assigned_employees"].apply(
        lambda emps: emps if isinstance(emps, list) and emps else [{"first_name":"", "last_name":"", "role":""}]
    )
    df_jobs_flat = df_jobs_flat.explode("assigned_employees").reset_index(drop=True)
    df_jobs_flat["employee_name"] = df_jobs_flat["assigned_employees"].apply(
        lambda x: x.get("first_name","") + " " + (x.get("last_name","") or "") if isinstance(x, dict) else ""
    )
    df_jobs_flat["employee_role"] = df_jobs_flat["assigned_employees"].apply(lambda x: x.get("role","") if isinstance(x, dict) else "")

    # --- Normalize datetime ---
    df_jobs_flat["Created Date"] = pd.to_datetime(df_jobs_flat["created_at"], errors="coerce", utc=True).dt.tz_localize(None)
    df_jobs_flat["Updated Date"] = pd.to_datetime(df_jobs_flat["updated_at"], errors="coerce", utc=True).dt.tz_localize(None)
    df_jobs_flat["Scheduled Start"] = pd.to_datetime(df_jobs_flat["scheduled_start"], errors="coerce", utc=True).dt.tz_localize(None)
    df_jobs_flat["Scheduled End"] = pd.to_datetime(df_jobs_flat["scheduled_end"], errors="coerce", utc=True).dt.tz_localize(None)

    # --- Select display columns ---
    display_cols_jobs = [
        "id", "invoice_number", "description",
        "customer_id", "customer_name", "customer_email", "customer_mobile", "customer_notes", "customer_tags",
        "address_type", "address_full",
        "work_status",
        "on_my_way_at", "started_at", "completed_at",
        "Scheduled Start", "Scheduled End", "arrival_window",
        "employee_name", "employee_role",
        "total_amount", "outstanding_balance",
        "Created Date", "Updated Date"
    ]
    display_cols_jobs = [c for c in display_cols_jobs if c in df_jobs_flat.columns]

    st.subheader("🛠️ Jobs - Full Info (One Row per Employee)")
    st.dataframe(df_jobs_flat[display_cols_jobs].head(20))

    st.download_button(
        label="📥 Download Full Jobs CSV",
        data=df_jobs_flat[display_cols_jobs].to_csv(index=False).encode("utf-8"),
        file_name="jobs_full_flattened.csv",
        mime="text/csv"
    )

    # --- JOBS DATE FILTER ---
    show_jobs_filter = st.checkbox("🛠️ Show Jobs by Date")
    if show_jobs_filter:
        startDate_job = df_jobs_flat["Created Date"].min()
        endDate_job = df_jobs_flat["Created Date"].max()

        col1, col2 = st.columns(2)
        with col1:
            job_date1 = st.date_input("📅 Start Date (Jobs)", startDate_job.date() if pd.notnull(startDate_job) else None)
        with col2:
            job_date2 = st.date_input("📅 End Date (Jobs)", endDate_job.date() if pd.notnull(endDate_job) else None)

        if job_date1 is not None and job_date2 is not None:
            d1_job = pd.to_datetime(job_date1)
            d2_job = pd.to_datetime(job_date2)

            df_jobs_filtered = df_jobs_flat[(df_jobs_flat["Created Date"] >= d1_job) & (df_jobs_flat["Created Date"] <= d2_job)].copy()

            st.success("✅ Jobs filtered by selected date range.")
            st.subheader("👀 Preview Filtered Jobs")
            st.dataframe(df_jobs_filtered[display_cols_jobs].head(10))

            st.download_button(
                label="📥 Download Filtered Jobs as CSV",
                data=df_jobs_filtered[display_cols_jobs].to_csv(index=False).encode("utf-8"),
                file_name="filtered_jobs.csv",
                mime="text/csv"
            )

            
else:
    st.warning("⚠️ Please upload all 4 required JSON files: customers, estimates, invoices, jobs.")
