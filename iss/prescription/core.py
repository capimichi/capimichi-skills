#!/usr/bin/env python3
"""
ISS San Marino - Prescription Automation: logica di supporto.
Costanti del portale, elenco medici, risoluzione configurazione, validazioni e chiamate HTTP.
"""

import os
import re
from typing import Dict, List, Optional, Tuple

import requests

BASE_URL = "https://servizionline.iss.sm"
FORM_ACTION_URL = f"{BASE_URL}/iss.asp"
SEARCH_ACTION_URL = f"{BASE_URL}/iss.asp?action=search"

REQUEST_TYPES: Dict[str, str] = {
    "ordinary": "23",  # Rinnovo ricetta ordinaria
    "repetitive": "24",  # Rinnovo ricetta ripetitiva
}

REQUEST_TYPE_LABELS: Dict[str, str] = {
    "23": "Rinnovo ricetta ordinaria",
    "24": "Rinnovo ricetta ripetitiva",
}

# Fallback doctors list if portal is temporarily unreachable
FALLBACK_DOCTORS: List[Dict[str, str]] = [
    # CS Borgo Maggiore
    {"id": "97", "name": "Matteo Villa", "label": "Matteo Villa - Borgo 1", "code": "Borgo 1", "center": "CS Borgo Maggiore"},
    {"id": "85", "name": "Giulia Tolomelli", "label": "Giulia Tolomelli - Borgo 2", "code": "Borgo 2", "center": "CS Borgo Maggiore"},
    {"id": "75", "name": "Elizaveta Hadji", "label": "Elizaveta Hadji - Borgo 3", "code": "Borgo 3", "center": "CS Borgo Maggiore"},
    {"id": "92", "name": "Michael Pulazza", "label": "Michael Pulazza - Borgo 4", "code": "Borgo 4", "center": "CS Borgo Maggiore"},
    {"id": "68", "name": "Denise Barretto Mori", "label": "Denise Barretto Mori - Borgo 5", "code": "Borgo 5", "center": "CS Borgo Maggiore"},
    {"id": "9", "name": "Patrizia Tamagnini", "label": "Patrizia Tamagnini - Borgo 6", "code": "Borgo 6", "center": "CS Borgo Maggiore"},
    # CS Murata
    {"id": "94", "name": "Milena Cannuccia", "label": "Milena Cannuccia - Murata 1", "code": "Murata 1", "center": "CS Murata"},
    {"id": "98", "name": "Sandro Stacchini", "label": "Sandro Stacchini - Murata 2", "code": "Murata 2", "center": "CS Murata"},
    {"id": "83", "name": "Maria Vittoria Casali", "label": "Maria Vittoria Casali - Murata 3", "code": "Murata 3", "center": "CS Murata"},
    {"id": "13", "name": "Silvia Genghini", "label": "Silvia Genghini - Murata 4", "code": "Murata 4", "center": "CS Murata"},
    {"id": "65", "name": "Cristina Cristiano", "label": "Cristina Cristiano - Murata 5", "code": "Murata 5", "center": "CS Murata"},
    {"id": "90", "name": "Martina Guerra", "label": "Martina Guerra - Murata 6", "code": "Murata 6", "center": "CS Murata"},
    # CS Serravalle
    {"id": "81", "name": "Emanuele Dominique Cappella", "label": "Emanuele Dominique Cappella - Serravalle 1", "code": "Serravalle 1", "center": "CS Serravalle"},
    {"id": "17", "name": "Alessandra Zannoni", "label": "Alessandra Zannoni - Serravalle 2", "code": "Serravalle 2", "center": "CS Serravalle"},
    {"id": "18", "name": "Maria Anna Aalders", "label": "Maria Anna Aalders - Serravalle 3", "code": "Serravalle 3", "center": "CS Serravalle"},
    {"id": "19", "name": "Deborah Beccari", "label": "Deborah Beccari - Serravalle 4", "code": "Serravalle 4", "center": "CS Serravalle"},
    {"id": "20", "name": "Barbara Cosimetti", "label": "Barbara Cosimetti - Serravalle 5", "code": "Serravalle 5", "center": "CS Serravalle"},
    {"id": "77", "name": "Federico Gorrieri", "label": "Federico Gorrieri - Serravalle 6", "code": "Serravalle 6", "center": "CS Serravalle"},
    {"id": "22", "name": "Massimo Vignali", "label": "Massimo Vignali - Serravalle 7", "code": "Serravalle 7", "center": "CS Serravalle"},
]


def fetch_live_doctors() -> List[Dict[str, str]]:
    """Dynamically fetches current doctors and IDs from the live ISS portal."""
    try:
        resp = requests.get(f"{BASE_URL}/", timeout=4)
        if resp.status_code == 200:
            text = resp.content.decode("latin-1", errors="ignore")
            m = re.search(r'\"listacondotta\":\{.*?\"1\":\"(<select.*?</select>)\"', text)
            if m:
                clean = m.group(1).encode("utf-8").decode("unicode_escape")
                groups = re.split(r'<optgroup label=\"([^\"]+)\">', clean)
                doctors: List[Dict[str, str]] = []
                for i in range(1, len(groups), 2):
                    center = groups[i]
                    content = groups[i + 1]
                    for opt in re.finditer(r'<option value=\"(\d+)\">([^<]+)</option>', content):
                        doc_id = opt.group(1)
                        label = opt.group(2)
                        name = label.split(" - ")[0].strip() if " - " in label else label.strip()
                        code = label.split(" - ")[1].strip() if " - " in label else ""
                        doctors.append({
                            "id": doc_id,
                            "name": name,
                            "label": label,
                            "code": code,
                            "center": center,
                        })
                if doctors:
                    return doctors
    except Exception:
        pass
    return FALLBACK_DOCTORS


def resolve_doctor(query: str, doctors: List[Dict[str, str]]) -> Tuple[Optional[Dict[str, str]], List[Dict[str, str]]]:
    """
    Resolves doctor by numeric ID or by name (case-insensitive substring match).
    Returns (matched_doctor_dict or None, list_of_ambiguous_candidates).
    """
    q = query.strip()
    if not q:
        return None, []

    # 1. Exact ID match
    if q.isdigit():
        for d in doctors:
            if d["id"] == q:
                return d, []

    q_lower = q.lower()

    # 2. Exact name match
    exact_matches = [d for d in doctors if d["name"].lower() == q_lower or d["label"].lower() == q_lower]
    if len(exact_matches) == 1:
        return exact_matches[0], []

    # 3. Substring match (in name or label)
    matches = [d for d in doctors if q_lower in d["name"].lower() or q_lower in d["label"].lower()]
    if len(matches) == 1:
        return matches[0], []
    if len(matches) > 1:
        return None, matches

    return None, []


def resolve_config(param_val: Optional[str], env_vars: List[str]) -> Optional[str]:
    """Resolves config strictly from CLI parameter or System Environment Variables."""
    if param_val is not None and param_val != "":
        return param_val
    for ev in env_vars:
        val = os.environ.get(ev)
        if val is not None and val.strip() != "":
            return val.strip()
    return None


def format_birth_date(date_str: str) -> str:
    """Normalizes birth date string into D/M/YYYY or DD/MM/YYYY."""
    date_str = date_str.strip()
    if re.match(r"^\d{1,2}[./-]\d{1,2}[./-]\d{4}$", date_str):
        parts = re.split(r"[./-]", date_str)
        return f"{int(parts[0])}/{int(parts[1])}/{parts[2]}"
    if re.match(r"^\d{4}-\d{1,2}-\d{1,2}$", date_str):
        parts = date_str.split("-")
        return f"{int(parts[2])}/{int(parts[1])}/{parts[0]}"
    return date_str


def validate_iss_code(code: str) -> bool:
    return bool(re.match(r"^[1-9][0-9]{0,6}$", code))


def validate_birth_date(date_str: str) -> bool:
    return bool(re.match(r"^\d{1,2}([./-])\d{1,2}\1\d{4}$", date_str))


def validate_email(email_str: str) -> bool:
    return bool(re.match(r"^([a-zA-Z0-9_\-\.]+)@((\[[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.)|(([a-zA-Z0-9\-]+\.)+))([a-zA-Z]{2,}|[0-9]{1,3})(\]?)$", email_str))


def post_status_request(iss_code: str, request_id: str) -> requests.Response:
    """Invia la richiesta di stato al portale ISS e restituisce la risposta HTTP."""
    payload = {
        "set": "1",
        "iss": iss_code,
        "codice": request_id.strip(),
    }
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
        "Referer": f"{BASE_URL}/",
    })
    resp = session.post(SEARCH_ACTION_URL, data=payload, timeout=15)
    resp.raise_for_status()
    return resp


def post_prescription_request(payload: Dict[str, str]) -> requests.Response:
    """Invia la richiesta di rinnovo al portale ISS e restituisce la risposta HTTP."""
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        "Referer": f"{BASE_URL}/",
        "Origin": BASE_URL,
    })
    resp = session.post(FORM_ACTION_URL, data=payload, timeout=20)
    resp.raise_for_status()
    return resp
