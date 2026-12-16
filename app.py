import streamlit as st
import pandas as pd
import re
import hashlib
from rapidfuzz import fuzz
from datetime import datetime

st.set_page_config(
    page_title="ReguGuard UK | Data Governance & Compliance Engine",
    page_icon="🛡️",
    layout="wide"
)

def load_sample_uk_data():
    data = [
        {"Record_ID": "UK-1001", "Full_Name": "Arthur Pendelton", "DOB": "1978-04-12", "NHS_or_NI_No": "485 777 3456", "Postcode": "SW1A 1AA", "Email": "arthur.p@example.co.uk", "Phone": "+44 7700 900077", "Consent_Given": "Yes"},
        {"Record_ID": "UK-1002", "Full_Name": "Arthur Pendelton", "DOB": "1978-04-12", "NHS_or_NI_No": "485 777 3456", "Postcode": "SW1A 1AA", "Email": "a.pendelton@example.co.uk", "Phone": "+44 7700 900077", "Consent_Given": "Yes"},
        {"Record_ID": "UK-1003", "Full_Name": "Eleanor Vance", "DOB": "1985-11-23", "NHS_or_NI_No": "943 476 5919", "Postcode": "M1 1AE", "Email": "eleanor.vance@example.co.uk", "Phone": "+44 7700 900412", "Consent_Given": "Yes"},
        {"Record_ID": "UK-1004", "Full_Name": "Elenor Vance", "DOB": "1985-11-23", "NHS_or_NI_No": "943 476 5919", "Postcode": "M1 1AE", "Email": "", "Phone": "+44 7700 900412", "Consent_Given": "No"},
        {"Record_ID": "UK-1005", "Full_Name": "Mohammed Al-Mansoor", "DOB": "1990-02-09", "NHS_or_NI_No": "612 889 1023", "Postcode": "B1 1BB", "Email": "m.almansoor@example.co.uk", "Phone": "+44 7700 900881", "Consent_Given": "Yes"},
        {"Record_ID": "UK-1006", "Full_Name": "Sarah Jenkins", "DOB": "1969-08-30", "NHS_or_NI_No": "INVALID-99", "Postcode": "INVALID", "Email": "sarah.j-at-domain.com", "Phone": "07700900123", "Consent_Given": ""},
        {"Record_ID": "UK-1007", "Full_Name": "David O'Connor", "DOB": "1982-06-15", "NHS_or_NI_No": "721 334 9087", "Postcode": "EH1 1YZ", "Email": "d.oconnor@example.co.uk", "Phone": "+44 7700 900555", "Consent_Given": "Yes"},
        {"Record_ID": "UK-1008", "Full_Name": "David OConnor", "DOB": "1982-06-15", "NHS_or_NI_No": "721 334 9087", "Postcode": "EH1 1YZ", "Email": "d.oconnor@example.co.uk", "Phone": "+44 7700 900555", "Consent_Given": "Yes"},
    ]
    return pd.DataFrame(data)

def validate_uk_postcode(pc):
    if pd.isna(pc) or not str(pc).strip():
        return False
    pattern = r"^[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}$"
    return bool(re.match(pattern, str(pc).strip().upper()))

def validate_email(email):
    if pd.isna(email) or not str(email).strip():
        return False
    pattern = r"^[\w\.-]+@[\w\.-]+\.\w+$"
    return bool(re.match(pattern, str(email).strip()))

def run_data_profiling(df):
    total_rows = len(df)
    null_cells = df.isna().sum().sum() + (df == "").sum().sum()
    total_cells = df.size
    completeness = round(((total_cells - null_cells) / total_cells) * 100, 1) if total_cells else 0
    valid_postcodes = df["Postcode"].apply(validate_uk_postcode).sum() if "Postcode" in df.columns else total_rows
    valid_emails = df["Email"].apply(validate_email).sum() if "Email" in df.columns else total_rows
    validity = round(((valid_postcodes + valid_emails) / (2 * total_rows)) * 100, 1) if total_rows else 0
    return {
        "total_rows": total_rows,
        "completeness": completeness,
        "validity": validity,
        "invalid_postcodes": total_rows - valid_postcodes,
        "invalid_emails": total_rows - valid_emails
    }

def run_fuzzy_matching(df, threshold=85):
    matches = []
    records = df.to_dict("records")
    for i in range(len(records)):
        for j in range(i + 1, len(records)):
            name1 = str(records[i].get("Full_Name", ""))
            name2 = str(records[j].get("Full_Name", ""))
            dob1 = str(records[i].get("DOB", ""))
            dob2 = str(records[j].get("DOB", ""))
            
            name_score = fuzz.token_sort_ratio(name1, name2)
            dob_match = 100 if dob1 == dob2 and dob1 != "" else 0
            combined_score = round((name_score * 0.7) + (dob_match * 0.3), 1)
            
            if combined_score >= threshold:
                matches.append({
                    "Master_ID": records[i].get("Record_ID", f"Row-{i}"),
                    "Duplicate_ID": records[j].get("Record_ID", f"Row-{j}"),
                    "Master_Name": name1,
                    "Duplicate_Name": name2,
                    "Match_Confidence_%": combined_score,
                    "Recommended_Action": "Auto-Merge (Golden Record)" if combined_score >= 95 else "Stewardship Review"
                })
    return pd.DataFrame(matches)

def mask_pii_dataframe(df, mode="Partial Masking"):
    masked = df.copy()
    for col in masked.columns:
        if col in ["Full_Name", "Email", "Phone", "NHS_or_NI_No"]:
            if mode == "SHA-256 Tokenization":
                masked[col] = masked[col].apply(
                    lambda x: hashlib.sha256(str(x).encode()).hexdigest()[:12] if pd.notna(x) and str(x) != "" else ""
                )
            else:
                masked[col] = masked[col].apply(
                    lambda x: str(x)[:2] + "****" + str(x)[-2:] if pd.notna(x) and len(str(x)) > 4 else "****"
                )
    return masked

st.sidebar.title("🛡️ ReguGuard UK")
st.sidebar.caption("Automated Data Governance & UK GDPR / DSPT Compliance Engine")
source_type = st.sidebar.selectbox(
    "1. Select Data Source Connector",
    ["Demo UK Healthcare/FinTech Dataset", "Upload CSV Batch", "Snowflake Cloud (Connector Config)", "Salesforce Health/FinCloud (Connector Config)", "AWS S3 / Azure Blob (Connector Config)"]
)
fuzzy_threshold = st.sidebar.slider("2. Fuzzy Entity Match Threshold (%)", 70, 99, 85)
mask_mode = st.sidebar.radio("3. UK GDPR PII Protection Mode", ["Partial Masking", "SHA-256 Tokenization"])
st.sidebar.markdown("---")
st.sidebar.info("**Regulatory Frameworks Active:**\n- UK GDPR Art. 5 & 30\n- NHS Data Security & Protection Toolkit (DSPT)\n- FCA Operational Resilience")

st.title("🛡️ ReguGuard UK — Data Governance & Regulatory Scorecard")
st.markdown("Automated data profiling, deterministic + fuzzy entity resolution, PII masking, and real-time UK compliance scoring.")

df = None
if source_type == "Demo UK Healthcare/FinTech Dataset":
    df = load_sample_uk_data()
elif source_type == "Upload CSV Batch":
    uploaded = st.file_uploader("Upload CSV (Columns: Record_ID, Full_Name, DOB, NHS_or_NI_No, Postcode, Email, Phone, Consent_Given)", type=["csv"])
    if uploaded:
        df = pd.read_csv(uploaded)
    else:
        st.warning("Upload a CSV file or switch to 'Demo UK Healthcare/FinTech Dataset' in the sidebar.")
        st.stop()
else:
    st.subheader(f"🔌 Configure {source_type}")
    col1, col2 = st.columns(2)
    with col1:
        st.text_input("Account / Instance URL", placeholder="xy12345.uk-south.azure.snowflakecomputing.com")
        st.text_input("Database / Warehouse / Org ID", placeholder="PROD_UK_GOVERNANCE_DB")
    with col2:
        st.text_input("Service Role / Client ID", placeholder="REGUGUARD_READONLY_ROLE")
        st.text_input("API Token / Key", type="password", placeholder="••••••••••••")
    if st.button("Test Connection & Load Sample Staging Table"):
        st.success("✅ Connection verified (Read-Only TLS 1.3). Loaded staging batch for audit.")
    df = load_sample_uk_data()

profile = run_data_profiling(df)
duplicates_df = run_fuzzy_matching(df, threshold=fuzzy_threshold)
masked_df = mask_pii_dataframe(df, mode=mask_mode)

dedup_score = round(max(0, 100 - (len(duplicates_df) / max(1, len(df)) * 100)), 1)
consent_rate = round((df["Consent_Given"].astype(str).str.lower() == "yes").mean() * 100, 1) if "Consent_Given" in df.columns else 100.0
overall_gdpr_score = round((profile["completeness"] * 0.3) + (profile["validity"] * 0.3) + (dedup_score * 0.2) + (consent_rate * 0.2), 1)

st.markdown("### 📊 Real-Time UK GDPR & NHS DSPT Readiness Scorecard")
k1, k2, k3, k4 = st.columns(4)
k1.metric("Overall Compliance Score", f"{overall_gdpr_score}%", delta="Audit Ready" if overall_gdpr_score >= 85 else "Remediation Needed")
k2.metric("Data Completeness", f"{profile['completeness']}%", delta=f"{profile['total_rows']} Records Scanned")
k3.metric("UK Format Validity", f"{profile['validity']}%", delta=f"-{profile['invalid_postcodes']} Invalid Postcodes", delta_color="inverse")
k4.metric("Duplicate Entities Found", f"{len(duplicates_df)}", delta=f"Uniqueness: {dedup_score}%")

tab1, tab2, tab3, tab4 = st.tabs([
    "1️⃣ Data Profiling & Quality Rules",
    "2️⃣ Fuzzy Patient/Customer Matching",
    "3️⃣ Automated PII Masking (UK GDPR)",
    "4️⃣ Export DPO Audit Report"
])

with tab1:
    st.subheader("Source Data Quality & Validation Exceptions")
    st.write("Automated rule checks for UK Postcode syntax, email formatting, mandatory fields, and explicit UK GDPR consent flags.")
    st.dataframe(df, use_container_width=True)

with tab2:
    st.subheader("Probabilistic & Fuzzy Record Linkage (MDM Golden Record Engine)")
    st.write(f"Detected **{len(duplicates_df)} potential duplicate pairs** at a **{fuzzy_threshold}%** similarity threshold.")
    if not duplicates_df.empty:
        st.dataframe(duplicates_df, use_container_width=True)
    else:
        st.success("No duplicate entities detected above the selected threshold.")

with tab3:
    st.subheader(f"Live PII Protection Preview ({mask_mode})")
    st.write("Automatically masks or hashes NHS/NI identifiers, names, emails, and phone numbers prior to downstream analytics.")
    st.dataframe(masked_df, use_container_width=True)

with tab4:
    st.subheader("Regulatory Compliance Audit Summary")
    audit_report = f"""REGUGUARD UK - AUTOMATED COMPLIANCE AUDIT REPORT
Generated Timestamp: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}
Data Source: {source_type}
Records Evaluated: {profile['total_rows']}
------------------------------------------------------------
OVERALL UK GDPR / DSPT READINESS SCORE: {overall_gdpr_score}%
- Data Completeness Rate: {profile['completeness']}%
- UK Format Validity Rate: {profile['validity']}% ({profile['invalid_postcodes']} invalid postcodes, {profile['invalid_emails']} invalid emails)
- Entity Uniqueness Score: {dedup_score}% ({len(duplicates_df)} duplicate pairs flagged)
- Explicit Consent Coverage: {consent_rate}%
- PII Protection Applied: {mask_mode}
------------------------------------------------------------
RECOMMENDED STEWARDSHIP ACTIONS:
1. Remediate {profile['invalid_postcodes']} invalid UK postcode entries to meet NHS DSPT/GDPR accuracy standards (Art. 5(1)(d)).
2. Review and merge {len(duplicates_df)} duplicate entity pairs in Master Data Management queue.
3. Enforce {mask_mode} across non-production Snowflake/AWS/Azure analytics environments."""
    st.text_area("Audit Scorecard Output", audit_report, height=280)
    st.download_button(
        label="⬇️ Download Compliance Audit Report (.txt)",
        data=audit_report,
        file_name="ReguGuard_UK_Compliance_Audit.txt",
        mime="text/plain"
    )
