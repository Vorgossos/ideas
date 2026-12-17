"""Prepare a local publication for review. Only a push to main makes it public."""
import argparse
from datetime import date
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
from tempfile import TemporaryDirectory

from artefact import BASE, ROOT, SECRET, Document, collect, valid_slug
from preview import capture


def catalogue(args):
    path = ROOT / "catalogue.json"
    items = json.loads(path.read_text(encoding="utf-8"))
    old = next((item for item in items if item["slug"] == args.slug), None)
    if old and not args.update:
        raise ValueError("A listing already exists for that slug.")
    if args.unlist:
        items = [item for item in items if item["slug"] != args.slug]
    elif args.feature or old:
        item = old if old else {}
        item.update(slug=args.slug, title=args.title, description=args.description,
                    date=str(args.date or item.get("date") or date.today()))
        if args.category:
            item["category"] = args.category
        if args.thumbnail:
            item["thumbnail"] = "preview.png"
        if not old:
            items.insert(0, item)
    elif args.thumbnail or args.category or args.date:
        raise ValueError("Use --feature to include catalogue fields.")
    if old or args.feature:
        content = json.dumps(items, ensure_ascii=False, indent=2) + "\n"
        if SECRET.search(content.encode()):
            raise ValueError("Possible credential in catalogue.")
        return content
    return None


def check_target(folder, update):
    if folder.is_symlink() or folder.resolve() != folder:
        raise ValueError("Refusing to replace a linked path.")
    if not update:
        if any(p.name.lower() == folder.name for p in ROOT.iterdir()):
            raise ValueError("Slug exists. Use --update for an intentional replacement.")
        return
    entry = folder / "index.html"
    if not entry.is_file() or entry.is_symlink():
        raise ValueError("No existing artefact with this slug.")
    current = Document(entry.read_text(encoding="utf-8")).metadata
    if current.get("canonical") != [BASE + folder.name + "/"]:
        raise ValueError("Expected a published artefact with its own canonical URL.")
    status = subprocess.check_output(
        ["git", "status", "--porcelain", "--ignored", "--", folder.name], cwd=ROOT)
    if status:
        raise ValueError("The target has local changes. Review and save them before replacing it.")


def publish(args):
    slug = args.slug
    target = ROOT / slug
    check_target(target, args.update)
    source = args.source
    if source.is_dir():
        source /= "index.html"
    if source.suffix.lower() not in (".html", ".htm") or not source.is_file():
        raise ValueError("Supply an HTML file or a static folder containing index.html.")
    files = collect(source, args.include, (slug, args.title, args.description))
    if any(str(p).lower() == "preview.png" for p in files):
        raise ValueError("Reserve preview.png for the share image. Rename the source asset.")
    doc = Document(files[PurePosixPath("index.html")].decode())
    viewport = doc.metadata.get("viewport", [])
    if len(viewport) != 1 or not re.search(r"width\s*=\s*device-width", viewport[0], re.I):
        raise ValueError("Use one responsive viewport with width=device-width.")
    listing = catalogue(args)
    for name in sorted(files):
        print(f"  {slug}/{name} ({len(files[name]):,} bytes)")
    print(f"  {slug}/preview.png ({'custom' if args.preview else 'browser screenshot'})")
    if listing is not None:
        print("  catalogue.json")
    if args.dry_run:
        print("Dry run. No browser launched or public files written.")
        return

    # Prepare everything before touching the destination. Keep the old copy for rollback.
    with TemporaryDirectory(dir=ROOT) as tmp:
        staged = Path(tmp) / slug
        for name, data in files.items():
            file = staged / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
        capture(staged, args.preview)
        if listing is not None:
            saved = Path(tmp) / "catalogue.json"
            saved.write_text(listing, encoding="utf-8", newline="\n")
        previous = Path(tmp) / ".previous"
        if listing != catalogue(args):
            raise ValueError("Catalogue changed while preparing this page. Check it and retry.")
        check_target(target, args.update)
        if args.update:
            target.rename(previous)
        try:
            staged.rename(target)
            if listing is not None:
                saved.replace(ROOT / "catalogue.json")
        except OSError:
            if not staged.exists():
                target.rename(staged)
            if previous.exists():
                previous.rename(target)
            raise
    print(f"Review locally, then commit and push. Expected URL: {BASE}{slug}/")


def required_text(value):
    if not value.strip():
        raise argparse.ArgumentTypeError("Provide non-empty metadata.")
    return value.strip()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--slug", required=True, type=valid_slug)
    parser.add_argument("--title", required=True, type=required_text)
    parser.add_argument("--description", required=True, type=required_text)
    parser.add_argument("--update", action="store_true", help="replace a clean, published slug")
    listing = parser.add_mutually_exclusive_group()
    listing.add_argument("--feature", action="store_true", help="list on the homepage")
    listing.add_argument("--unlist", action="store_true", help="remove the listing on update")
    parser.add_argument("--date", type=date.fromisoformat, help="publication date YYYY-MM-DD")
    parser.add_argument("--category")
    parser.add_argument("--thumbnail", action="store_true", help="show preview on homepage")
    parser.add_argument("--preview", type=Path, help="bespoke 1200 x 630 PNG")
    parser.add_argument("--include", action="append", default=[], metavar="FILE",
                        help="extra file relative to the entry point, repeat as needed")
    parser.add_argument("--dry-run", action="store_true", help="only inspect source and list files")
    try:
        publish(parser.parse_args())
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
