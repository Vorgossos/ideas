"""Capture one reviewed static page with an installed Chromium browser."""
import argparse
from contextlib import contextmanager
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import unquote, urlsplit

from artefact import ROOT, valid_slug


@contextmanager
def serve(folder):
    """Only serve this artefact, on loopback, at the same depth as on Pages."""
    folder = folder.resolve()
    prefix = "/ideas/" if folder == ROOT else f"/ideas/{folder.name}/"

    class Handler(SimpleHTTPRequestHandler):
        def translate_path(self, path):
            route = unquote(urlsplit(path).path)
            if route.startswith(prefix):
                relative = route[len(prefix):]
                if not any(p.startswith(".") for p in relative.split("/")) and not {":", "\\"}.intersection(relative):
                    file = (folder / relative).resolve()
                    if file.is_relative_to(folder):
                        return str(file)
            return str(folder / ".not-served")

        def list_directory(self, path):
            self.send_error(404)

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{server.server_port}{prefix}"
        finally:
            server.shutdown()


def browser():
    paths = [os.getenv("IDEAS_BROWSER"), "google-chrome", "chromium", "chromium-browser",
             "chrome", "msedge", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
             "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    for env in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        for suffix in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
            if os.getenv(env):
                paths.append(str(Path(os.environ[env]) / suffix))
    for path in paths:
        if path and (binary := shutil.which(path)):
            return binary
    raise ValueError("Set IDEAS_BROWSER to Chrome, Chromium or Edge, or supply --preview cover.png.")


def check_png(data):
    if (not data.startswith(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR\0\0\x04\xb0\0\0\x02\x76")
            or not data.endswith(b"IEND\xaeB\x60\x82") or b"IDAT" not in data):
        raise ValueError("Expected a 1200 x 630 PNG preview.")


def capture(folder, custom=None):
    if custom:
        data = custom.read_bytes()
    else:
        with TemporaryDirectory(ignore_cleanup_errors=True) as tmp, serve(folder) as url:
            output = Path(tmp) / "preview.png"
            subprocess.run([
                browser(), "--headless", "--no-first-run", "--no-default-browser-check",
                "--disable-extensions", "--disable-background-networking", "--hide-scrollbars",
                "--window-size=1200,630", "--force-device-scale-factor=1",
                "--virtual-time-budget=2000", f"--user-data-dir={tmp}/profile",
                f"--screenshot={output}", url,
            ], check=True, timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            data = output.read_bytes()
    check_png(data)
    (folder / "preview.png").write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slug", type=valid_slug)
    parser.add_argument("--preview", type=Path, help="use a bespoke PNG instead")
    args = parser.parse_args()
    directory = ROOT / args.slug
    try:
        if (directory.resolve() != directory or not (directory / "index.html").is_file()
                or (directory / "preview.png").is_symlink()):
            raise ValueError("Expected a local artefact directory containing index.html.")
        capture(directory, args.preview)
        print(f"Review {args.slug}/preview.png")
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
