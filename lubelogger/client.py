#!/usr/bin/env python3
"""
LubeLogger API Client
Fornisce l'interfaccia client per interagire con l'API REST di LubeLogger.
Legge le credenziali dalle variabili d'ambiente di sistema conformemente a ADD_SKILL_RULES.md:
- LUBELOGGER_URL o LUBELOGGER_BASE_URL (obbligatoria)
- LUBELOGGER_API_KEY o LUBELOGGER_APIKEY
"""

import os
import sys
import json
import time
from pathlib import Path
from typing import Optional, Dict, Any, List, Union
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode


class LubeLoggerClient:
    def __init__(self, base_url: Optional[str] = None, api_key: Optional[str] = None):
        self.base_url = (
            base_url
            or os.environ.get("LUBELOGGER_URL")
            or os.environ.get("LUBELOGGER_BASE_URL")
            or ""
        ).rstrip("/")

        if not self.base_url:
            raise ValueError(
                "Variabile LUBELOGGER_URL (o LUBELOGGER_BASE_URL) non impostata nell'ambiente."
            )

        self.api_key = (
            api_key
            or os.environ.get("LUBELOGGER_API_KEY")
            or os.environ.get("LUBELOGGER_APIKEY")
        )

        if not self.api_key:
            raise ValueError(
                "Credenziali LubeLogger non trovate nelle variabili d'ambiente!\n"
                "Assicurati che LUBELOGGER_API_KEY (o LUBELOGGER_APIKEY) sia esportata."
            )

    def _request(
        self,
        endpoint: str,
        method: str = "GET",
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Union[Dict[str, Any], List[Any]]] = None,
    ) -> Any:
        """
        Esegue una chiamata HTTP REST all'API di LubeLogger.

        Ritenta automaticamente le chiamate fallite per errori transitori
        (5xx, 429, timeout/errori di rete) con backoff esponenziale.
        """
        url = f"{self.base_url}{endpoint}"
        if params:
            clean_params = {k: v for k, v in params.items() if v is not None}
            if clean_params:
                url = f"{url}?{urlencode(clean_params)}"

        headers = {
            "x-api-key": self.api_key,
            "Accept": "application/json",
            "User-Agent": "LubeLogger-Client/1.0",
        }

        body = None
        if data is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(data).encode("utf-8")

        max_attempts = 3
        for attempt in range(1, max_attempts + 1):
            req = Request(url, data=body, headers=headers, method=method)
            try:
                with urlopen(req, timeout=30) as resp:
                    status = resp.status
                    content = resp.read().decode("utf-8", errors="replace")
                    content_type = resp.headers.get("Content-Type", "")
                    if not content:
                        return {"success": True, "status": status}
                    if "text/html" in content_type.lower():
                        raise RuntimeError(
                            f"Risposta HTML inattesa da {method} {url} "
                            f"(possibile pagina di errore/autenticazione): {content[:200]}"
                        )
                    try:
                        return json.loads(content)
                    except json.JSONDecodeError:
                        raise RuntimeError(
                            f"Risposta non JSON da {method} {url}: {content[:300]}"
                        )
            except HTTPError as e:
                err_body = e.read().decode("utf-8", errors="replace") if e.fp else ""
                retryable = e.code in (429, 500, 502, 503, 504)
                if retryable and attempt < max_attempts:
                    retry_after = e.headers.get("Retry-After") if e.headers else None
                    try:
                        delay = max(1, int(retry_after))
                    except (TypeError, ValueError):
                        delay = 2 ** attempt
                    time.sleep(delay)
                    continue
                raise RuntimeError(f"HTTP {e.code} su {method} {url}: {err_body[:300]}") from e
            except URLError as e:
                if attempt < max_attempts:
                    time.sleep(2 ** attempt)
                    continue
                raise RuntimeError(f"Errore connessione verso {url}: {e.reason}") from e

    @staticmethod
    def _format_int(value: Any) -> str:
        """Normalizza un valore numerico in stringa intera (l'API rifiuta '91350.0')."""
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        if isinstance(value, str):
            try:
                as_float = float(value)
                if as_float.is_integer():
                    return str(int(as_float))
            except ValueError:
                pass
        return str(value)

    @staticmethod
    def _as_list(res: Any, endpoint: str = "") -> List[Dict[str, Any]]:
        """Convalida una risposta che dovrebbe essere una lista, senza mascherare gli errori."""
        if isinstance(res, list):
            return res
        preview = res if isinstance(res, str) else json.dumps(res, ensure_ascii=False)
        raise RuntimeError(
            f"Risposta inattesa dall'API LubeLogger"
            f"{f' ({endpoint})' if endpoint else ''}: {str(preview)[:300]}"
        )

    # ==========================================
    # VEICOLI (Vehicles)
    # ==========================================

    def get_vehicles(self) -> List[Dict[str, Any]]:
        """Recupera l'elenco di tutti i veicoli registrati."""
        res = self._request("/api/vehicles", method="GET")
        return self._as_list(res)

    def get_vehicle_info(self, vehicle_id: int) -> Dict[str, Any]:
        """Recupera le informazioni dettagliate di un veicolo specifico."""
        return self._request("/api/vehicle/info", method="GET", params={"vehicleId": vehicle_id})

    def add_vehicle(
        self,
        year: Union[int, str],
        make: str,
        model: str,
        license_plate: str,
        fuel_type: str = "Gasoline",
        extra_fields: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Aggiunge un nuovo veicolo nel garage."""
        payload = {
            "Year": str(year),
            "Make": make,
            "Model": model,
            "LicensePlate": license_plate,
            "Identifier": "LicensePlate",
            "FuelType": fuel_type,
            "ExtraFields": extra_fields or [],
        }
        return self._request("/api/vehicles/add", method="POST", data=payload)

    def delete_vehicle(self, vehicle_id: int) -> Dict[str, Any]:
        """Elimina un veicolo tramite ID."""
        return self._request("/api/vehicles/delete", method="DELETE", params={"vehicleId": vehicle_id})

    def update_vehicle(
        self,
        vehicle_id: int,
        year: Union[int, str],
        make: str,
        model: str,
        license_plate: str,
        fuel_type: str = "Gasoline",
        image_location: Optional[str] = None,
        extra_fields: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Aggiorna le informazioni, immagine e gli ExtraFields di un veicolo."""
        payload = {
            "Id": str(vehicle_id),
            "Year": str(year),
            "Make": make,
            "Model": model,
            "LicensePlate": license_plate,
            "Identifier": "LicensePlate",
            "FuelType": fuel_type,
            "ExtraFields": extra_fields or [],
        }
        if image_location:
            payload["ImageLocation"] = image_location
        return self._request("/api/vehicles/update", method="PUT", data=payload)

    # ==========================================
    # CHILOMETRAGGIO / ODOMETRO (Odometer)
    # ==========================================

    def get_odometer_records(self, vehicle_id: int) -> List[Dict[str, Any]]:
        """Recupera lo storico delle letture contachilometri."""
        res = self._request("/api/vehicle/odometerrecords", method="GET", params={"vehicleId": vehicle_id})
        return self._as_list(res)

    def get_latest_odometer(self, vehicle_id: int) -> Dict[str, Any]:
        """Recupera l'ultima lettura del contachilometri registrata."""
        return self._request("/api/vehicle/odometerrecords/latest", method="GET", params={"vehicleId": vehicle_id})

    def add_odometer_record(
        self,
        vehicle_id: int,
        date: str,
        odometer: Union[int, float, str],
        notes: str = "",
        extra_fields: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        Aggiunge una nuova lettura contachilometri.
        Data in formato ISO YYYY-MM-DD o YYYY/MM/DD.
        """
        payload = {
            "Date": date,
            "Odometer": self._format_int(odometer),
            "Notes": notes,
            "ExtraFields": extra_fields or [],
        }
        return self._request(
            "/api/vehicle/odometerrecords/add",
            method="POST",
            params={"vehicleId": vehicle_id},
            data=payload,
        )

    # ==========================================
    # TAGLIANDI E MANUTENZIONE (Service Records)
    # ==========================================

    def get_service_records(self, vehicle_id: int) -> List[Dict[str, Any]]:
        """Recupera lo storico di tutti i tagliandi e manutenzioni."""
        res = self._request("/api/vehicle/servicerecords", method="GET", params={"vehicleId": vehicle_id})
        return self._as_list(res)

    def add_service_record(
        self,
        vehicle_id: int,
        date: str,
        mileage: Union[int, float, str],
        description: str,
        cost: Union[int, float, str],
        notes: str = "",
        tags: Optional[List[str]] = None,
        extra_fields: Optional[List[Dict[str, Any]]] = None,
        files: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Aggiunge una registrazione di tagliando o intervento di manutenzione."""
        payload = {
            "Date": date,
            "Odometer": self._format_int(mileage),
            "Description": description,
            "Cost": str(cost),
            "Notes": notes,
            "Tags": " ".join(tags) if tags else "",
            "ExtraFields": extra_fields or [],
        }
        if files:
            payload["Files"] = files
        return self._request(
            "/api/vehicle/servicerecords/add",
            method="POST",
            params={"vehicleId": vehicle_id},
            data=payload,
        )

    def update_service_record(
        self,
        record_id: int,
        date: str,
        mileage: Union[int, float, str],
        description: str,
        cost: Union[int, float, str],
        notes: str = "",
        tags: Optional[List[str]] = None,
        extra_fields: Optional[List[Dict[str, Any]]] = None,
        files: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Aggiorna una registrazione di tagliando o intervento di manutenzione esistente."""
        payload = {
            "Id": str(record_id),
            "Date": date,
            "Odometer": self._format_int(mileage),
            "Description": description,
            "Cost": str(cost),
            "Notes": notes,
            "Tags": " ".join(tags) if tags else "",
            "ExtraFields": extra_fields or [],
        }
        if files:
            payload["Files"] = files
        return self._request("/api/vehicle/servicerecords/update", method="PUT", data=payload)

    # ==========================================
    # RIFORNIMENTI (Gas Records)
    # ==========================================

    def get_gas_records(self, vehicle_id: int) -> List[Dict[str, Any]]:
        """Recupera lo storico dei rifornimenti carburante."""
        res = self._request("/api/vehicle/gasrecords", method="GET", params={"vehicleId": vehicle_id})
        return self._as_list(res)

    def add_gas_record(
        self,
        vehicle_id: int,
        date: str,
        mileage: Union[int, float, str] = "0",
        gallons_or_liters: Union[int, float, str] = "0",
        cost: Union[int, float, str] = "0",
        is_filled: bool = True,
        missed_fuel_up: bool = False,
        notes: str = "",
    ) -> Dict[str, Any]:
        """Registra un nuovo rifornimento di carburante."""
        payload = {
            "Date": date,
            "Odometer": self._format_int(mileage),
            "FuelConsumed": str(gallons_or_liters),
            "Cost": str(cost),
            "IsFillToFull": is_filled,
            "MissedFuelUp": missed_fuel_up,
            "Notes": notes,
        }
        return self._request(
            "/api/vehicle/gasrecords/add",
            method="POST",
            params={"vehicleId": vehicle_id},
            data=payload,
        )

    # ==========================================
    # RIPARAZIONI (Repair Records)
    # ==========================================

    def get_repair_records(self, vehicle_id: int) -> List[Dict[str, Any]]:
        """Recupera lo storico delle riparazioni straordinarie."""
        res = self._request("/api/vehicle/repairrecords", method="GET", params={"vehicleId": vehicle_id})
        return self._as_list(res)

    def add_repair_record(
        self,
        vehicle_id: int,
        date: str,
        mileage: Union[int, float, str],
        description: str,
        cost: Union[int, float, str],
        notes: str = "",
    ) -> Dict[str, Any]:
        """Aggiunge una riparazione straordinaria."""
        payload = {
            "Date": date,
            "Odometer": self._format_int(mileage),
            "Description": description,
            "Cost": str(cost),
            "Notes": notes,
        }
        return self._request(
            "/api/vehicle/repairrecords/add",
            method="POST",
            params={"vehicleId": vehicle_id},
            data=payload,
        )

    # ==========================================
    # PROMEMORIA E SCADENZE (Reminders)
    # ==========================================

    def get_reminders(self, vehicle_id: int) -> List[Dict[str, Any]]:
        """Recupera l'elenco dei promemoria e scadenze (es. tagliando, revisione, bollo)."""
        res = self._request("/api/vehicle/reminders", method="GET", params={"vehicleId": vehicle_id})
        return self._as_list(res)

    def add_reminder(
        self,
        vehicle_id: int,
        description: str,
        metric: str = "Date",
        due_date: Optional[str] = None,
        due_odometer: Optional[Union[int, str]] = None,
        urgency: str = "NotUrgent",
        notes: str = "",
        tags: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Aggiunge un promemoria/scadenza (Metric: Date, Odometer, Both)."""
        payload = {
            "Description": description,
            "Metric": metric,
            "DueDate": due_date or "",
            "DueOdometer": self._format_int(due_odometer) if due_odometer is not None else "",
            "Urgency": urgency,
            "Notes": notes,
            "Tags": " ".join(tags) if tags else "",
        }
        return self._request(
            "/api/vehicle/reminders/add",
            method="POST",
            params={"vehicleId": vehicle_id},
            data=payload,
        )

    def delete_reminder(self, reminder_id: int) -> Dict[str, Any]:
        """Elimina un promemoria tramite ID."""
        return self._request(
            "/api/vehicle/reminders/delete",
            method="DELETE",
            params={"id": reminder_id},
        )

    # ==========================================
    # NOTE E DIARIO DI BORDO (Notes)
    # ==========================================

    def get_notes(self, vehicle_id: int) -> List[Dict[str, Any]]:
        """Recupera le note libere del veicolo."""
        res = self._request("/api/vehicle/notes", method="GET", params={"vehicleId": vehicle_id})
        return self._as_list(res)

    def add_note(
        self,
        vehicle_id: int,
        description: str,
        note_text: str,
        is_pinned: bool = False,
        files: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Aggiunge una nota in formato Markdown al veicolo."""
        payload = {
            "Description": description,
            "NoteText": note_text,
            "Pinned": str(is_pinned).lower(),
            "Files": files or [],
        }
        return self._request(
            "/api/vehicle/notes/add",
            method="POST",
            params={"vehicleId": vehicle_id},
            data=payload,
        )

    def update_note(
        self,
        record_id: int,
        description: str,
        note_text: str,
        is_pinned: bool = False,
        files: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Aggiorna una nota in formato Markdown esistente."""
        payload = {
            "Id": str(record_id),
            "Description": description,
            "NoteText": note_text,
            "Pinned": str(is_pinned).lower(),
            "Files": files or [],
        }
        return self._request("/api/vehicle/notes/update", method="PUT", data=payload)

    def upload_document(self, file_path: Union[str, Path]) -> Dict[str, Any]:
        """Carica un documento o immagine tramite l'endpoint /api/documents/upload."""
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"File non trovato: {file_path}")

        import subprocess
        cmd = [
            "curl", "-s", "-X", "POST",
            f"{self.base_url}/api/documents/upload",
            "-H", f"x-api-key: {self.api_key}",
            "-F", f"documents=@{file_path}"
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(res.stdout)
        if isinstance(data, list) and len(data) > 0:
            return data[0]
        return data

    # ==========================================
    # TASSE / BOLLO / ASSICURAZIONE (Tax Records)
    # ==========================================

    def get_tax_records(self, vehicle_id: int) -> List[Dict[str, Any]]:
        """Recupera lo storico di bollo, assicurazione e tasse veicolo."""
        res = self._request("/api/vehicle/taxrecords", method="GET", params={"vehicleId": vehicle_id})
        return self._as_list(res)

    def add_tax_record(
        self,
        vehicle_id: int,
        date: str,
        description: str,
        cost: Union[int, float, str],
        notes: str = "",
        tags: Optional[List[str]] = None,
        extra_fields: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Aggiunge una registrazione di tassa o assicurazione."""
        payload = {
            "Date": date,
            "Description": description,
            "Cost": str(cost),
            "Notes": notes,
            "Tags": " ".join(tags) if tags else "",
            "ExtraFields": extra_fields or [],
        }
        return self._request(
            "/api/vehicle/taxrecords/add",
            method="POST",
            params={"vehicleId": vehicle_id},
            data=payload,
        )

    def update_tax_record(
        self,
        record_id: int,
        date: str,
        description: str,
        cost: Union[int, float, str],
        notes: str = "",
        tags: Optional[List[str]] = None,
        extra_fields: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Aggiorna una registrazione di tassa o assicurazione esistente."""
        payload = {
            "Id": str(record_id),
            "Date": date,
            "Description": description,
            "Cost": str(cost),
            "Notes": notes,
            "Tags": " ".join(tags) if tags else "",
            "ExtraFields": extra_fields or [],
        }
        return self._request("/api/vehicle/taxrecords/update", method="PUT", data=payload)

    # ==========================================
    # RICAMBI E MAGAZZINO (Supply Records)
    # ==========================================

    def get_supply_records(self, vehicle_id: int) -> List[Dict[str, Any]]:
        """Recupera i ricambi e materiali di consumo a magazzino."""
        res = self._request("/api/vehicle/supplyrecords", method="GET", params={"vehicleId": vehicle_id})
        return self._as_list(res)

    # ==========================================
    # PIANI E INTERVENTI FUTURI (Plan Records)
    # ==========================================

    def get_plan_records(self, vehicle_id: int) -> List[Dict[str, Any]]:
        """Recupera la lista degli interventi pianificati."""
        res = self._request("/api/vehicle/planrecords", method="GET", params={"vehicleId": vehicle_id})
        return self._as_list(res)

    # ==========================================
    # CAMPI PERSONALIZZATI (Extra Fields)
    # ==========================================

    def get_extra_fields(self) -> List[Dict[str, Any]]:
        """Recupera la configurazione dei campi personalizzati (es. VIN)."""
        res = self._request("/api/extrafields", method="GET")
        return self._as_list(res)
