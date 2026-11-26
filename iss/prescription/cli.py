#!/usr/bin/env python3
"""
ISS San Marino - Prescription Automation CLI
Allows automated filling and submission of prescription renewal requests to the ISS online portal:
https://servizionline.iss.sm/#new-1

Safe by default: requests will run in dry-run mode unless --submit is explicitly provided.
Follows ADD_SKILL_RULES.md: strictly consumes system environment variables only.
"""

import argparse
import json
import sys
from typing import List, Optional

try:
    import requests
except ImportError:
    sys.exit(
        "Errore: modulo 'requests' non trovato. Installa le dipendenze: "
        "pip install -r $USER_SKILLS_DIR/iss/prescription/requirements.txt"
    )

from core import (
    REQUEST_TYPES,
    REQUEST_TYPE_LABELS,
    fetch_live_doctors,
    format_birth_date,
    post_prescription_request,
    post_status_request,
    resolve_config,
    resolve_doctor,
    validate_birth_date,
    validate_email,
    validate_iss_code,
)

STATUS_LABELS = {
    "25": "IN PROGRESS / NON ELABORATA (In lavorazione)",
    "26": "COMPLETED / ELABORATA (Pronta)",
    "27": "CANCELLED / ANNULLATA",
    "28": "CANCELLED BY USER / ANNULLATA DA TE",
}


def cmd_doctors(args: argparse.Namespace) -> int:
    """List all available primary care doctors and their IDs from the ISS portal."""
    doctors = fetch_live_doctors()
    filtered = doctors
    if args.search:
        s = args.search.lower()
        filtered = [d for d in doctors if s in d["name"].lower() or s in d["center"].lower() or s in d["code"].lower()]

    if args.json_output:
        print(json.dumps(filtered, indent=2, ensure_ascii=False))
        return 0

    print("\nAvailable Primary Care Doctors (Cure Primarie - Live):")
    print("=" * 65)
    current_center = ""
    for d in filtered:
        if d["center"] != current_center:
            current_center = d["center"]
            print(f"\n[{current_center}]")
        print(f"  ID: {d['id']:>2} | {d['name']:<28} ({d['code']})")
    print("=" * 65 + "\n")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    """Check the status of a previously submitted prescription request."""
    iss_code = resolve_config(args.code, ["ISS_CODE"])

    if not iss_code:
        print("Error: Missing ISS Code. Set ISS_CODE environment variable or pass --code.", file=sys.stderr)
        return 1

    try:
        resp = post_status_request(iss_code, args.request_id)

        try:
            data = resp.json()
        except ValueError:
            print(f"Error parsing response: {resp.text}", file=sys.stderr)
            return 1

        if args.json_output:
            print(json.dumps(data, indent=2, ensure_ascii=False))
            return 0

        print("\n--- ISS Request Status ---")
        if data.get("id"):
            status_code = data.get("status")
            status_desc = STATUS_LABELS.get(status_code, f"Status code: {status_code}")
            print(f"Request ID:   {data.get('id')}")
            print(f"Request Type: {data.get('typedesc', 'N/A')}")
            print(f"Status:       {status_desc}")
            if data.get("statusdesc"):
                print(f"Portal State: {data.get('statusdesc')}")
            if data.get("message"):
                print(f"Message:      {data.get('message')}")
        else:
            print("No matching request found or invalid ISS Code / Request ID.")
        print("--------------------------\n")
        return 0

    except requests.RequestException as e:
        print(f"Network error communicating with ISS portal: {e}", file=sys.stderr)
        return 1


def cmd_request(args: argparse.Namespace) -> int:
    """
    Submit a prescription renewal request to the ISS portal.
    By default runs in DRY-RUN mode to prevent accidental submissions.
    """
    iss_code = resolve_config(args.code, ["ISS_CODE"])
    fname = resolve_config(args.first_name, ["ISS_FIRST_NAME"])
    lname = resolve_config(args.last_name, ["ISS_LAST_NAME"])
    bdate_raw = resolve_config(args.birth_date, ["ISS_BIRTH_DATE"])
    tel = resolve_config(args.phone, ["ISS_PHONE"])
    mail = resolve_config(args.email, ["ISS_EMAIL"]) or ""
    doc_query = resolve_config(args.doctor, ["ISS_DOCTOR", "ISS_DOCTOR_ID"])

    # Validate missing fields
    missing: List[str] = []
    if not iss_code:
        missing.append("ISS Code (--code or env ISS_CODE)")
    if not fname:
        missing.append("First Name (--first-name or env ISS_FIRST_NAME)")
    if not lname:
        missing.append("Last Name (--last-name or env ISS_LAST_NAME)")
    if not bdate_raw:
        missing.append("Birth Date (--birth-date or env ISS_BIRTH_DATE)")
    if not tel:
        missing.append("Phone (--phone or env ISS_PHONE)")
    if not doc_query:
        missing.append("Doctor Name/ID (--doctor or env ISS_DOCTOR)")

    if missing:
        print("Error: Missing required configuration. Please set the following environment variables or CLI options:", file=sys.stderr)
        for m in missing:
            print(f"  - {m}", file=sys.stderr)
        return 1

    # Resolve doctor dynamically from live portal
    live_doctors = fetch_live_doctors()
    matched_doc, ambig = resolve_doctor(doc_query, live_doctors)

    if ambig:
        print(f"Error: Doctor query '{doc_query}' is ambiguous. Matching doctors:", file=sys.stderr)
        for a in ambig:
            print(f"  - ID {a['id']}: {a['label']} ({a['center']})", file=sys.stderr)
        print("Please provide a more specific doctor name or ID.", file=sys.stderr)
        return 1

    if not matched_doc:
        print(f"Error: Doctor '{doc_query}' not found in ISS system.", file=sys.stderr)
        print("Run 'cli.py doctors' to view available doctors.", file=sys.stderr)
        return 1

    doc_id = matched_doc["id"]
    doctor_info = f"{matched_doc['name']} ({matched_doc['code']} - {matched_doc['center']})"

    # Format and validate birth date
    bdate = format_birth_date(bdate_raw)
    if not validate_birth_date(bdate):
        print(f"Error: Invalid birth date format '{bdate_raw}'. Expected D/M/YYYY or DD/MM/YYYY.", file=sys.stderr)
        return 1

    if not validate_iss_code(iss_code):
        print(f"Error: Invalid ISS code '{iss_code}'. Must be numeric, 1-7 digits.", file=sys.stderr)
        return 1

    if mail and not validate_email(mail):
        print(f"Error: Invalid email format '{mail}'.", file=sys.stderr)
        return 1

    type_code = REQUEST_TYPES.get(args.req_type.lower(), "23")
    type_label = REQUEST_TYPE_LABELS.get(type_code, "Rinnovo ricetta")

    # Prepare exact form payload
    payload = {
        "set": "1",
        "gruppo": "1",
        "iss": iss_code,
        "nome": fname,
        "cognome": lname,
        "datanascita": bdate,
        "telefono": tel,
        "email": mail,
        "richiesta": type_code,
        "condotta": doc_id,
        "domanda": args.medications.strip(),
    }

    # Summary table
    print("\n=======================================================")
    print("        ISS SAN MARINO - PRESCRIPTION REQUEST          ")
    print("=======================================================")
    print(f" Patient:      {fname} {lname}")
    print(f" ISS Code:     {iss_code}")
    print(f" Birth Date:   {bdate}")
    print(f" Phone:        {tel}")
    print(f" Email:        {mail if mail else '(None)'}")
    print(f" Doctor:       {doctor_info} [Portal ID: {doc_id}]")
    print(f" Type:         {type_label} (code: {type_code})")
    print(f" Medications:  {args.medications.strip()}")
    print("=======================================================")

    if not args.submit:
        print("\n[DRY RUN MODE] - No request was sent to the ISS server.")
        print("To perform the actual live submission, re-run with --submit.\n")
        print("Payload preview:")
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    # Real submission
    print("\nSubmitting prescription request to ISS portal...")
    try:
        resp = post_prescription_request(payload)

        try:
            data = resp.json()
        except ValueError:
            print(f"Unexpected non-JSON response from server: {resp.text}", file=sys.stderr)
            return 1

        if data.get("id"):
            req_id = data.get("id")
            warning = data.get("warning", "")
            print("\n SUCCESS! Prescription request registered successfully.")
            print(f" Request Tracking Code (ID): {req_id}")
            if warning:
                print(f" Notice: {warning}")
            print(f"\nYou can track status anytime with:")
            print(f"  cli.py status --request-id {req_id}\n")
            return 0
        elif data.get("error"):
            print(f"\n Submission rejected by server: {data.get('error')}", file=sys.stderr)
            return 1
        else:
            print(f"\n Unknown server response: {data}", file=sys.stderr)
            return 1

    except requests.RequestException as e:
        print(f"\n Network error communicating with ISS portal: {e}", file=sys.stderr)
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="ISS San Marino - Prescription Renewal Assistant.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    doctors = sub.add_parser("doctors", help="List all available primary care doctors and their IDs from the ISS portal.")
    doctors.add_argument("--search", "-s", default="", help="Filter by doctor name or health center.")
    doctors.add_argument("--json-output", action="store_true", help="Print output in JSON format.")
    doctors.set_defaults(func=cmd_doctors)

    status = sub.add_parser("status", help="Check the status of a previously submitted prescription request.")
    status.add_argument("--code", "-c", help="Patient ISS code (env: ISS_CODE).")
    status.add_argument("--request-id", "-r", required=True, help="Request ID returned during prescription submission.")
    status.add_argument("--json-output", action="store_true", help="Print raw JSON response from server.")
    status.set_defaults(func=cmd_status)

    request = sub.add_parser("request", help="Submit a prescription renewal request to the ISS portal.")
    request.add_argument("--medications", "-m", required=True, help="Medication names and daily dosages (required).")
    request.add_argument(
        "--type",
        "-t",
        dest="req_type",
        type=str.lower,
        choices=["ordinary", "repetitive"],
        default="ordinary",
        help="Prescription type (default: ordinary).",
    )
    request.add_argument("--code", "-c", help="Patient ISS code (env: ISS_CODE).")
    request.add_argument("--first-name", "-f", help="Patient first name (env: ISS_FIRST_NAME).")
    request.add_argument("--last-name", "-l", help="Patient last name (env: ISS_LAST_NAME).")
    request.add_argument("--birth-date", "-b", help="Patient birth date in D/M/YYYY or YYYY-MM-DD (env: ISS_BIRTH_DATE).")
    request.add_argument("--phone", "-p", help="Patient phone number (env: ISS_PHONE).")
    request.add_argument("--email", "-e", help="Patient email address for notifications (env: ISS_EMAIL).")
    request.add_argument("--doctor", "-d", help="Assigned doctor name (e.g. 'Milena Cannuccia') or numeric ID (env: ISS_DOCTOR).")
    request.add_argument("--submit", action="store_true", help="Perform actual live submission. Defaults to dry-run mode.")
    request.set_defaults(func=cmd_request)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
