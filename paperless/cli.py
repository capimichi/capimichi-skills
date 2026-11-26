#!/usr/bin/env python3
"""
Paperless-ngx CLI Helper.
"""

import argparse
import json
import sys

from client import PaperlessClient


def _get_client() -> PaperlessClient:
    try:
        return PaperlessClient()
    except Exception as e:
        sys.exit(f"❌ {e}")


def cmd_search(args: argparse.Namespace) -> int:
    """Cerca documenti per testo, mittente, tag, tipo o anno."""
    client = _get_client()
    tags_list = list(args.tag) if args.tag else None

    try:
        res = client.search_documents(
            query=args.query,
            correspondent=args.correspondent,
            tag=tags_list,
            document_type=args.doc_type,
            year=args.year,
            page=args.page,
            page_size=args.limit,
            ordering=args.sort,
        )
    except Exception as e:
        print(f"❌ Errore durante la ricerca: {e}", file=sys.stderr)
        return 1

    if args.as_json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    count = res.get("count", 0)
    results = res.get("results", [])

    print(f"\n📄 Totale documenti trovati: {count} (mostrati {len(results)} su pagina {args.page})\n" + "=" * 80)
    if not results:
        print("Nessun documento corrispondente ai filtri specificati.")
        return 0

    corrs = {c["id"]: c["name"] for c in client.list_correspondents()}
    tags_map = {t["id"]: t["name"] for t in client.list_tags()}
    types_map = {dt["id"]: dt["name"] for dt in client.list_document_types()}

    for doc in results:
        doc_id = doc["id"]
        title = doc.get("title", "Senza titolo")
        created = doc.get("created", doc.get("created_date", "Data sconosciuta"))
        c_name = corrs.get(doc.get("correspondent"), "-")
        dt_name = types_map.get(doc.get("document_type"), "-")
        doc_tags = [tags_map.get(tid, str(tid)) for tid in doc.get("tags", [])]
        tags_str = ", ".join(doc_tags) if doc_tags else "-"

        print(f"🔹 [{doc_id}] {title}")
        print(f"   📅 Data: {created} | 🏢 Mittente: {c_name} | 📑 Tipo: {dt_name}")
        print(f"   🏷️  Tag: {tags_str}")
        print(f"   🔗 File originale: {doc.get('original_file_name', '-')}")

        if args.content and doc.get("content"):
            snippet = doc["content"][:300].strip().replace("\n", " ")
            print(f"   📝 OCR Preview: \"{snippet}...\"")
        print("-" * 80)
    return 0


def cmd_get(args: argparse.Namespace) -> int:
    """Mostra i dettagli completi e il testo OCR di un documento per ID."""
    client = _get_client()
    try:
        doc = client.get_document(args.doc_id, include_content=not args.no_content)
    except Exception as e:
        print(f"❌ Errore durante il recupero del documento: {e}", file=sys.stderr)
        return 1

    if args.as_json:
        print(json.dumps(doc, indent=2, ensure_ascii=False))
        return 0

    corrs = {c["id"]: c["name"] for c in client.list_correspondents()}
    tags_map = {t["id"]: t["name"] for t in client.list_tags()}
    types_map = {dt["id"]: dt["name"] for dt in client.list_document_types()}

    title = doc.get("title", "Senza titolo")
    created = doc.get("created", doc.get("created_date", "-"))
    c_name = corrs.get(doc.get("correspondent"), "-")
    dt_name = types_map.get(doc.get("document_type"), "-")
    doc_tags = [tags_map.get(tid, str(tid)) for tid in doc.get("tags", [])]
    tags_str = ", ".join(doc_tags) if doc_tags else "-"

    print("\n" + "=" * 80)
    print(f"📄 Documento #{args.doc_id}: {title}")
    print("=" * 80)
    print(f"📅 Data Creazione:   {created}")
    print(f"🏢 Mittente:         {c_name}")
    print(f"📑 Tipo Documento:   {dt_name}")
    print(f"🏷️  Tag:              {tags_str}")
    print(f"🔗 File Originale:   {doc.get('original_file_name', '-')}")
    print(f"📥 Archiviato:       {doc.get('archive_filename', '-')}")

    if not args.no_content and doc.get("content"):
        print("\n📝 Testo OCR Estratto:")
        print("-" * 80)
        print(doc["content"].strip())
        print("-" * 80)
    return 0


def cmd_download(args: argparse.Namespace) -> int:
    """Scarica il file PDF di un documento."""
    client = _get_client()
    try:
        saved_path = client.download_document(args.doc_id, output_path=args.output, original=args.original)
    except Exception as e:
        print(f"❌ Errore durante il download: {e}", file=sys.stderr)
        return 1
    print(f"✅ Documento #{args.doc_id} scaricato con successo in:\n   {saved_path}")
    return 0


def cmd_upload(args: argparse.Namespace) -> int:
    """Carica un nuovo documento su Paperless."""
    from pathlib import Path

    if not Path(args.file_path).exists():
        print(f"❌ Errore: il file '{args.file_path}' non esiste.", file=sys.stderr)
        return 1

    client = _get_client()
    tags_list = list(args.tag) if args.tag else None
    print(f"📤 Caricamento in corso: {args.file_path}...")
    try:
        task_id = client.upload_document(
            file_path=args.file_path,
            title=args.title,
            correspondent=args.correspondent,
            document_type=args.doc_type,
            tags=tags_list,
            created=args.created,
        )
    except Exception as e:
        print(f"❌ Errore durante il caricamento: {e}", file=sys.stderr)
        return 1
    print(f"✅ Documento inviato a Paperless con successo! (Task ID: {task_id})")
    return 0


def cmd_metadata(args: argparse.Namespace) -> int:
    """Elenca metadati (corrispondenti, tag, tipi documento)."""
    client = _get_client()
    data = {}
    if args.meta_type in ("all", "correspondents"):
        data["correspondents"] = client.list_correspondents()
    if args.meta_type in ("all", "tags"):
        data["tags"] = client.list_tags()
    if args.meta_type in ("all", "types"):
        data["document_types"] = client.list_document_types()

    if args.as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    if "correspondents" in data:
        print(f"\n🏢 Mittenti / Corrispondenti ({len(data['correspondents'])}):")
        for c in data["correspondents"]:
            print(f"  • [{c['id']}] {c['name']}")

    if "tags" in data:
        print(f"\n🏷️  Tag ({len(data['tags'])}):")
        for t in data["tags"]:
            print(f"  • [{t['id']}] {t['name']}")

    if "document_types" in data:
        print(f"\n📑 Tipi Documento ({len(data['document_types'])}):")
        for dt in data["document_types"]:
            print(f"  • [{dt['id']}] {dt['name']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI per la gestione e ricerca documenti su Paperless-ngx.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<comando>")

    search = sub.add_parser("search", help="Cerca documenti per testo, mittente, tag, tipo o anno.")
    search.add_argument("query", nargs="?", default=None, help="Testo libero da cercare.")
    search.add_argument("-c", "--correspondent", help="Nome o ID del mittente/corrispondente (es. AASS).")
    search.add_argument(
        "-t",
        "--tag",
        action="append",
        default=[],
        help="Nome o ID del tag (ripetibile: -t bolletta -t luce).",
    )
    search.add_argument("--type", dest="doc_type", help="Tipo di documento (es. Fattura, Ricevuta, Avviso).")
    search.add_argument("-y", "--year", help="Anno di creazione (es. 2026).")
    search.add_argument("-n", "--limit", type=int, default=15, metavar="N", help="Numero massimo di risultati (default: 15).")
    search.add_argument("--page", type=int, default=1, metavar="N", help="Numero pagina (default: 1).")
    search.add_argument("--sort", default="-created", help="Ordinamento (default: -created).")
    search.add_argument("--content", action="store_true", help="Mostra uno snippet del contenuto OCR estratto.")
    search.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    search.set_defaults(func=cmd_search)

    get = sub.add_parser("get", help="Mostra i dettagli completi e il testo OCR di un documento per ID.")
    get.add_argument("doc_id", type=int, help="ID del documento.")
    get.add_argument("--no-content", action="store_true", help="Non mostrare il testo completo OCR.")
    get.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    get.set_defaults(func=cmd_get)

    download = sub.add_parser("download", help="Scarica il file PDF di un documento.")
    download.add_argument("doc_id", type=int, help="ID del documento.")
    download.add_argument("-o", "--output", help="Percorso o nome file locale di destinazione.")
    download.add_argument(
        "--original",
        action="store_true",
        help="Scarica il file grezzo originale anziché la versione PDF archiviata.",
    )
    download.set_defaults(func=cmd_download)

    upload = sub.add_parser("upload", help="Carica un nuovo documento su Paperless.")
    upload.add_argument("file_path", help="Percorso del file locale da caricare.")
    upload.add_argument("-t", "--title", help="Titolo personalizzato (default: nome del file).")
    upload.add_argument("-c", "--correspondent", help="Nome o ID del mittente/corrispondente.")
    upload.add_argument("--type", dest="doc_type", help="Tipo di documento (es. Fattura, Ricevuta).")
    upload.add_argument(
        "--tag",
        action="append",
        default=[],
        help="Tag da assegnare (ripetibile: --tag bolletta --tag casa).",
    )
    upload.add_argument("--created", help="Data di creazione nel formato YYYY-MM-DD.")
    upload.set_defaults(func=cmd_upload)

    metadata = sub.add_parser("metadata", help="Elenca metadati (corrispondenti, tag, tipi documento).")
    metadata.add_argument(
        "--type",
        dest="meta_type",
        choices=["all", "correspondents", "tags", "types"],
        default="all",
        help="Tipo di metadati da visualizzare (default: all).",
    )
    metadata.add_argument("--json", dest="as_json", action="store_true", help="Output in formato JSON.")
    metadata.set_defaults(func=cmd_metadata)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
