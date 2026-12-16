import streamlit as st
import pandas as pd
import re
import hashlib
from rapidfuzz import fuzz
from datetime import datetime, timezone
import plotly.graph_objects as go
from fpdf import FPDF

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

def validate_nhs_or_ni(val):
    if pd.isna(val) or not str(val).strip():
        return False
    cleaned = re.sub(r"\s+", "", str(val).strip().upper())
    # Check UK National Insurance Number format
    if re.match(r"^[A-CEGHJ-PR-TW-Z]{2}\d{6}[A-D]$", cleaned):
        return True
    # Check 10-digit NHS Number with official Modulus 11 checksum
    if re.match(r"^\d{10}$", cleaned):
        weights = [10, 9, 8, 7, 6, 5, 4, 3, 2]
        total = sum(int(cleaned[i]) * weights[i] for i in range(9))
        remainder = total % 11
        check_digit = 11 - remainder
        if check_digit == 11:
            check_digit = 0
        if check_digit == 10:
            return False
        return check_digit == int(cleaned[9])
    return False

def run_data_profiling(df):
    total_rows = len(df)
    null_cells = df.isna().sum().sum() + (df == "").sum().sum()
    total_cells = df.size
    completeness = round(((total_cells - null_cells) / total_cells) * 100, 1) if total_cells else 0
    valid_postcodes = df["Postcode"].apply(validate_uk_postcode).sum() if "Postcode" in df.columns else total_rows
    valid_emails = df["Email"].apply(validate_email).sum() if "Email" in df.columns else total_rows
    valid_ids = df["NHS_or_NI_No"].apply(validate_nhs_or_ni).sum() if "NHS_or_NI_No" in df.columns else total_rows
    validity = round(((valid_postcodes + valid_emails) / (2 * total_rows)) * 100, 1) if total_rows else 0
    return {
        "total_rows": total_rows,
        "completeness": completeness,
        "validity": validity,
        "invalid_postcodes": int(total_rows - valid_postcodes),
        "invalid_emails": int(total_rows - valid_emails),
        "invalid_ids": int(total_rows - valid_ids)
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

def build_readiness_gauge(score):
    bar_color = "#10b981" if score >= 85 else ("#f59e0b" if score >= 70 else "#ef4444")
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        number={"suffix": "%", "font": {"size": 46, "color": "#0f172a", "family": "Arial, sans-serif"}},
        gauge={
            "axis": {"range": [0, 100], "tickwidth": 0, "tickcolor": "rgba(0,0,0,0)", "showticklabels": False},
            "bar": {"color": bar_color, "thickness": 0.28},
            "bgcolor": "#e2e8f0",
            "borderwidth": 0,
            "threshold": {
                "line": {"color": "#0f172a", "width": 3},
                "thickness": 0.8,
                "value": 85
            }
        }
    ))
    fig.update_layout(
        height=230,
        margin=dict(l=20, r=20, t=20, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)"
    )
    return fig

def generate_pdf_certificate(audit_id, timestamp_str, source_type, profile, overall_score, dedup_score, dup_count, consent_rate, opted_in_count, mask_mode):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    # Top Navy Banner
    pdf.set_fill_color(15, 39, 71)
    pdf.rect(0, 0, 210, 38, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_xy(14, 10)
    pdf.cell(0, 8, "REGUGUARD UK - AUTOMATED COMPLIANCE AUDIT REPORT", ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(125, 211, 252)
    pdf.set_x(14)
    pdf.cell(0, 6, "UK GDPR (Art. 5 & 30) & NHS Data Security and Protection Toolkit (DSPT) Assessment", ln=True)

    # Metadata Strip
    pdf.set_fill_color(30, 58, 95)
    pdf.rect(0, 38, 210, 10, "F")
    pdf.set_text_color(241, 245, 249)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.set_xy(14, 40.5)
    pdf.cell(0, 5, f"Generated: {timestamp_str}  |  Source: {source_type}  |  Records: {profile['total_rows']}  |  Audit ID: {audit_id}")

    # Overall Score Hero Box
    pdf.set_xy(14, 55)
    pdf.set_fill_color(248, 250, 252)
    pdf.set_draw_color(203, 213, 225)
    pdf.rect(14, 55, 182, 34, "FD")
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 24)
    pdf.set_xy(14, 60)
    pdf.cell(182, 11, f"{overall_score}%", align="C", ln=True)
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_x(14)
    pdf.cell(182, 6, "OVERALL UK GDPR / DSPT READINESS SCORE", align="C", ln=True)
    status_label = "AUDIT READY (Meets >= 85.0% Target)" if overall_score >= 85 else "REMEDIATION NEEDED (Target >= 85.0%)"
    pdf.set_font("Helvetica", "B", 9)
    if overall_score >= 85:
        pdf.set_text_color(22, 101, 52)
    else:
        pdf.set_text_color(180, 83, 9)
    pdf.set_x(14)
    pdf.cell(182, 6, status_label, align="C", ln=True)

    # 2x2 KPI Cards
    cards = [
        ("DATA COMPLETENESS", f"{profile['completeness']}%", f"{profile['completeness']}% completeness rate across {profile['total_rows']} records", profile['completeness']),
        ("UK FORMAT VALIDITY", f"{profile['validity']}%", f"{profile['invalid_postcodes']} invalid postcode(s), {profile['invalid_emails']} invalid email(s)", profile['validity']),
        ("ENTITY UNIQUENESS", f"{dedup_score}%", f"{dup_count} duplicate pair(s) flagged in MDM engine", dedup_score),
        ("EXPLICIT CONSENT COVERAGE", f"{consent_rate}%", f"{opted_in_count} of {profile['total_rows']} records opted-in (UK GDPR Art. 7)", consent_rate),
    ]
    start_y = 96
    for idx, (title, val, sub, pct) in enumerate(cards):
        col = idx % 2
        row = idx // 2
        x = 14 + col * 93
        y = start_y + row * 34
        pdf.set_fill_color(255, 255, 255)
        pdf.set_draw_color(203, 213, 225)
        pdf.rect(x, y, 89, 30, "FD")
        pdf.set_text_color(71, 85, 105)
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_xy(x + 4, y + 3)
        pdf.cell(81, 4, title)
        pdf.set_text_color(15, 23, 42)
        pdf.set_font("Helvetica", "B", 15)
        pdf.set_xy(x + 4, y + 8)
        pdf.cell(81, 7, val)
        # Progress Bar
        pdf.set_fill_color(226, 232, 240)
        pdf.rect(x + 4, y + 17, 81, 3, "F")
        pdf.set_fill_color(13, 148, 136)
        bar_w = max(2, min(81, (pct / 100.0) * 81))
        pdf.rect(x + 4, y + 17, bar_w, 3, "F")
        pdf.set_text_color(100, 116, 139)
        pdf.set_font("Helvetica", "", 7.5)
        pdf.set_xy(x + 4, y + 22)
        pdf.cell(81, 4, sub)

    # PII Protection Banner
    pii_y = 169
    pdf.set_fill_color(240, 253, 250)
    pdf.set_draw_color(13, 148, 136)
    pdf.rect(14, pii_y, 182, 18, "FD")
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_xy(18, pii_y + 3)
    pdf.cell(174
