#!/usr/bin/env python3
"""Gestione delle attività TickTick: elenco, creazione, completamento, eliminazione."""

import argparse
import json
import sys

from client import find_project, get_projects, parse_date, request


def cmd_tasks(args: argparse.Namespace) -> int:
    """Elenca le attività con filtri per lista e stato."""
    projects = get_projects()
    if args.list_name:
        selected_project = find_project(args.list_name, projects)
        if not selected_project:
            print(f"[ERRORE] Lista/progetto '{args.list_name}' non trovato.", file=sys.stderr)
            return 1
        target_projects = [selected_project]
    else:
        target_projects = projects

    all_tasks = []
    for p in target_projects:
        try:
            p_data = request("GET", f"/project/{p['id']}/data")
            tasks = p_data.get("tasks", [])
            for t in tasks:
                t["_projectName"] = p["name"]
                all_tasks.append(t)
        except Exception as e:
            if args.list_name:
                print(f"[Warning] Impossibile recuperare task da {p['name']}: {e}", file=sys.stderr)

    if not args.show_all:
        if args.completed:
            all_tasks = [t for t in all_tasks if t.get("status", 0) != 0]
        else:
            all_tasks = [t for t in all_tasks if t.get("status", 0) == 0]

    if args.as_json:
        print(json.dumps(all_tasks, indent=2, ensure_ascii=False))
        return 0

    if not all_tasks:
        filter_desc = "completate" if args.completed else "attive"
        print(f"Nessuna attività ({filter_desc}) trovata.")
        return 0

    print(f"\nAttività trovate ({len(all_tasks)}):")
    for t in all_tasks:
        status_icon = "✓" if t.get("status", 0) != 0 else "○"
        due = f" [Scadenza: {t['dueDate']}]" if t.get("dueDate") else ""
        priority = f" [Prio: {t['priority']}]" if t.get("priority", 0) > 0 else ""
        proj = f" ({t.get('_projectName')})" if not args.list_name else ""
        print(f"  {status_icon} {t['title']}{proj}{due}{priority} (ID: {t['id']})")
        if t.get("content"):
            for line in t["content"].strip().split("\n"):
                print(f"      {line}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    """Crea una nuova attività."""
    projects = get_projects()
    if args.list_name:
        p = find_project(args.list_name, projects)
        if not p:
            print(f"[ERRORE] Lista '{args.list_name}' non trovata.", file=sys.stderr)
            return 1
        target_project_id = p["id"]
    else:
        target_project_id = "inbox"

    due_formatted, is_all_day = parse_date(args.due) if args.due else (None, False)

    payload = {
        "title": args.title,
        "content": args.notes or "",
        "priority": int(args.priority),
    }
    if target_project_id:
        payload["projectId"] = target_project_id
    if due_formatted:
        payload["dueDate"] = due_formatted
        payload["isAllDay"] = is_all_day or args.all_day

    if args.remind:
        reminders = []
        for r in args.remind.split(","):
            r = r.strip()
            if r.startswith("TRIGGER:"):
                reminders.append(r)
            elif r in ("0", "on_time"):
                reminders.append("TRIGGER:PT0S")
            else:
                reminders.append(f"TRIGGER:-PT{r}M")
        payload["reminders"] = reminders

    res = request("POST", "/task", json_data=payload)
    if args.as_json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"✓ Attività creata con successo! (ID: {res.get('id')})")
        print(f"  Titolo: {res.get('title')}")
        if res.get("dueDate"):
            print(f"  Scadenza: {res.get('dueDate')}")
    return 0


def _resolve_project_id(task_id: str, project_id: str | None) -> str | None:
    """Rileva il progetto di un task scandendo tutte le liste, se non specificato."""
    if project_id:
        return project_id

    projects = get_projects()
    for p in projects:
        p_data = request("GET", f"/project/{p['id']}/data")
        for t in p_data.get("tasks", []):
            if t["id"] == task_id:
                return p["id"]
    return None


def cmd_done(args: argparse.Namespace) -> int:
    """Contrassegna un'attività come completata."""
    project_id = _resolve_project_id(args.task_id, args.project_id)
    if not project_id:
        print(
            f"[ERRORE] Impossibile individuare il progetto per il task {args.task_id}. "
            "Specificalo con --project.",
            file=sys.stderr,
        )
        return 1

    request("POST", f"/project/{project_id}/task/{args.task_id}/complete")
    print(f"✓ Attività {args.task_id} contrassegnata come completata!")
    return 0


def cmd_delete(args: argparse.Namespace) -> int:
    """Elimina un'attività."""
    project_id = _resolve_project_id(args.task_id, args.project_id)
    if not project_id:
        print(
            f"[ERRORE] Impossibile individuare il progetto per il task {args.task_id}. "
            "Specificalo con --project.",
            file=sys.stderr,
        )
        return 1

    request("DELETE", f"/project/{project_id}/task/{args.task_id}")
    print(f"✓ Attività {args.task_id} eliminata con successo!")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "tasks",
        help="Elenca le attività (con filtri per lista e stato).",
        description="Elenca le attività (con filtri per lista e stato).",
    )
    parser.add_argument("--list", "-l", dest="list_name", help="Nome o ID della lista (default: tutte).")
    parser.add_argument("--all", "-a", dest="show_all", action="store_true", help="Includi sia completate che attive.")
    parser.add_argument("--completed", "-c", action="store_true", help="Mostra solo le completate.")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    parser.set_defaults(func=cmd_tasks)

    add = subparsers.add_parser(
        "add",
        help="Crea una nuova attività.",
        description="Crea una nuova attività.",
    )
    add.add_argument("title", help="Titolo dell'attività.")
    add.add_argument("--list", "-l", dest="list_name", help="Nome o ID della lista (default: Inbox).")
    add.add_argument(
        "--due",
        "-d",
        help="Scadenza (es. 'today', 'tomorrow 15:30', 'domani 09:00', '2026-11-20 18:00').",
    )
    add.add_argument("--all-day", action="store_true", help="Imposta l'attività per l'intera giornata.")
    add.add_argument("--notes", "-n", help="Note o descrizione dettagliata.")
    add.add_argument(
        "--priority",
        "-p",
        choices=["0", "1", "3", "5"],
        default="0",
        help="Priorità: 0 (Nessuna), 1 (Bassa), 3 (Media), 5 (Alta).",
    )
    add.add_argument(
        "--remind",
        "-r",
        help="Promemoria (es. '0' all'orario, '15' per 15 min prima, o '0,15').",
    )
    add.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    add.set_defaults(func=cmd_add)

    done = subparsers.add_parser(
        "done",
        help="Contrassegna un'attività come completata.",
        description="Contrassegna un'attività come completata.",
    )
    done.add_argument("task_id", help="ID dell'attività da completare.")
    done.add_argument("--project", "-p", dest="project_id", help="ID del progetto (opzionale, rilevato automaticamente).")
    done.set_defaults(func=cmd_done)

    delete = subparsers.add_parser(
        "delete",
        help="Elimina un'attività.",
        description="Elimina un'attività.",
    )
    delete.add_argument("task_id", help="ID dell'attività da eliminare.")
    delete.add_argument("--project", "-p", dest="project_id", help="ID del progetto (opzionale, rilevato automaticamente).")
    delete.set_defaults(func=cmd_delete)
