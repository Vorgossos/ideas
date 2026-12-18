"""Keep an artefact's markup intact and find the files it actually references."""
from html import escape, unescape
from html.parser import HTMLParser
import os
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit
import posixpath
import re

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://vorgossos.github.io/ideas/"
RESERVED = {"assets", "scripts", "templates", "output"}
EXTENSIONS = set("""
html htm css js mjs json webmanifest wasm xml svg png webp avif jpg jpeg gif ico
bmp woff woff2 otf ttf eot mp4 mov m4v webm ogg ogv mp3 wav aac m4a flac opus vtt
txt csv tsv pdf geojson topojson glb gltf bin obj mtl hdr ktx2 glsl frag vert
""".split())
SECRET = re.compile(
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|github_pat_\w{25,}|gh[pousr]_\w{26,}"
    rb"|AKIA[A-Z0-9]{16}|sk-(?:proj-)?[A-Za-z0-9_-]{30,}|AIza[\w-]{35}"
    rb"""|(?i:\b(?:api[_-]?key|access[_-]?token|password|client[_-]?secret)["']?\s*[:=]\s*["'][^"'\n]{8,}["'])"""
)
SENSITIVE = re.compile(r"(^|[._-])(secrets?|credentials?|passwords?|tokens?|private|id_rsa|env)([._-]|$)", re.I)
CSS_URL = re.compile(r"""(?:url\(\s*|@import\s+)["']?([^"')]+?)(?:["']|[ \t]*\))""", re.I)
DOCUMENT_URL = re.compile(r"""\b(?:fetch|new\s+(?:Worker|Audio))\s*\(\s*["']([^"'\r\n]+)["'](?!\s*\+)""")
MODULE_URL = re.compile(
    r"""(?:\b(?:import|new\s+URL)\s*\(\s*"""
    r"""|\b(?:import|export)\s+(?:[^;'"]*?\s+from\s*)?(?=["']\.{0,2}/))"""
    r"""["']([^"'\r\n]+)["'](?!\s*\+)"""
)


def reserved(name):
    if hasattr(os.path, "isreserved"):
        return os.path.isreserved(name)
    return Path(name).is_reserved() if os.name == "nt" else False


def valid_slug(slug):
    if (not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug)
            or slug in RESERVED or re.fullmatch(r"con|prn|aux|nul|(?:com|lpt)[1-9]", slug)):
        raise ValueError("Use a non-reserved lowercase kebab-case slug.")
    return slug


def css_urls(code):
    return CSS_URL.findall(re.sub(r"/\*.*?\*/", "", code, flags=re.S))


class Document(HTMLParser):
    """Use source offsets so inline scripts, SVG, whitespace and attributes survive."""
    def __init__(self, text):
        super().__init__(convert_charrefs=False)
        self.text = text
        self.lines = [0] + [m.end() for m in re.finditer("\n", text)]
        self.head = None
        self.start = 0
        self.old = []
        self.refs = []
        self.icon = False
        self.title = None
        self.metadata = {}
        self.in_body = False
        self.feed(text)
        self.close()

    def position(self):
        line, col = self.getpos()
        return self.lines[line - 1] + col

    def handle_decl(self, decl):
        if decl.lower().startswith("doctype"):
            self.start = self.position() + len(decl) + 3

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        pos = self.position()
        end = pos + len(self.get_starttag_text())
        rel = a.get("rel", "").lower().split()
        if tag == "html":
            self.start = end
        elif tag == "head":
            self.head = end
        elif tag in ("body", "svg", "main"):
            self.in_body = True
        elif tag == "base" and a.get("href", "./") != "./":
            raise ValueError("Replace <base href> with artefact-relative paths.")
        elif tag == "title" and not self.in_body:
            self.title = (pos, end)
        elif tag == "meta":
            key = (a.get("property") or a.get("name", "")).lower()
            if "charset" in a or a.get("http-equiv", "").lower() == "content-type":
                self.old.append((pos, end))
            if key:
                self.metadata.setdefault(key, []).append(a.get("content", ""))
            if key == "description" or key.startswith(("og:", "twitter:")):
                self.old.append((pos, end))
        elif tag == "link":
            if "canonical" in rel or "image_src" in rel:
                self.old.append((pos, end))
                if "canonical" in rel:
                    self.metadata.setdefault("canonical", []).append(a.get("href", ""))
                return
            if "icon" in rel:
                self.icon = True
        for key in ("src", "poster", "href", "xlink:href", "data-src", "data-poster"):
            if a.get(key):
                self.refs.append(a[key])
        if tag == "object" and a.get("data"):
            self.refs.append(a["data"])
        for key in ("srcset", "imagesrcset", "data-srcset"):
            # A data URL can itself contain commas.
            for m in re.finditer(r"(?:^|,\s*)((?:data:[^\s]+|[^,\s]+))(?:\s+[^,]*)?", a.get(key, "").strip()):
                self.refs.append(m.group(1).rstrip(","))
        self.refs.extend(css_urls(a.get("style", "")))

    def handle_data(self, data):
        if self.lasttag == "style":
            self.refs.extend(css_urls(data))
        elif self.lasttag == "script":
            self.refs.extend(DOCUMENT_URL.findall(data))
            self.refs.extend(MODULE_URL.findall(data))

    def handle_endtag(self, tag):
        if tag == "title" and self.title:
            pos, end = self.title
            self.metadata.setdefault("title", []).append(unescape(self.text[end:self.position()]))
            self.old.append((pos, self.text.index(">", self.position()) + 1))
            self.title = None
        elif tag == "head":
            self.in_body = True
        self.lasttag = ""

    def publish(self, slug, title, description):
        url = BASE + slug + "/"
        image = url + "preview.png"
        title, description = escape(title), escape(description)
        tags = ['<meta charset="utf-8">']
        if "viewport" not in self.metadata:
            tags.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
        tags.extend([
            f"<title>{title}</title>",
            f'<meta name="description" content="{description}">',
            f'<link rel="canonical" href="{url}">',
            '<meta property="og:type" content="website">',
            f'<meta property="og:title" content="{title}">',
            f'<meta property="og:description" content="{description}">',
            f'<meta property="og:url" content="{url}">',
            f'<meta property="og:image" content="{image}">',
            '<meta property="og:image:width" content="1200">',
            '<meta property="og:image:height" content="630">',
            f'<meta property="og:image:alt" content="{title}">',
            '<meta name="twitter:card" content="summary_large_image">',
            f'<meta name="twitter:title" content="{title}">',
            f'<meta name="twitter:description" content="{description}">',
            f'<meta name="twitter:image" content="{image}">',
            f'<meta name="twitter:image:alt" content="{title}">',
        ])
        if not self.icon:
            tags.append(f'<link rel="icon" href="{BASE}assets/mark.svg?v=bulb">')
        metadata = "\n  " + "\n  ".join(tags)
        at = self.head if self.head is not None else self.start
        if self.head is None:
            metadata = "\n<head>" + metadata + "\n</head>\n"
        text = self.text
        for start, end in reversed(self.old):
            if start < at:
                raise ValueError("Metadata outside the document head. Repair the source HTML first.")
            line = text.rfind("\n", at, start)
            if line >= at and not text[line:start].strip():
                start = line
            text = text[:start] + text[end:]
        return text[:at] + metadata + text[at:]


def local_path(parent, ref):
    """Return a POSIX path within the artefact, or None for remote/inline links."""
    ref = ref.strip()
    if ref.startswith(("#", "//", "data:", "blob:")):
        return None
    url = urlsplit(ref)
    if url.scheme.lower() in {"http", "https", "mailto", "tel", "javascript", "sms"}:
        return None
    path = unquote(url.path)
    if not path and not url.scheme:
        return None
    if url.scheme or path.startswith("/") or "\\" in path or ":" in path:
        raise ValueError(f"Use relative asset paths instead of {path[:100]!r}")
    if path.endswith("/") or path in {".", ".."}:
        path += "/index.html"
    return PurePosixPath(posixpath.normpath(str(parent / path)))


def safe_file(root, path):
    if path.is_absolute() or path.suffix.lower().lstrip(".") not in EXTENSIONS:
        raise ValueError(f"Unsupported public file type: {path}")
    file = root
    for name in path.parts:
        if (name.startswith(".") or name.rstrip(". ") != name or SENSITIVE.search(name)
                or name.lower() in {"node_modules", "package.json", "package-lock.json"}
                or ":" in name or "\\" in name or reserved(name)):
            raise ValueError(f"Unsafe public path: {path}")
        file /= name
        if file.is_symlink() or getattr(file, "is_junction", lambda: False)():
            raise ValueError(f"Linked files/directories are not allowed: {path}")
        if name not in {p.name for p in file.parent.iterdir()}:
            raise ValueError(f"Missing asset or incorrect case: {path}")
    if not file.is_file() or not file.resolve().is_relative_to(root):
        raise ValueError(f"Expected a regular file in the source directory: {path}")
    return file


def collect(entry, extra=(), metadata=None):
    """Walk local dependencies only. Explicitly include dynamically selected files."""
    root = entry.parent.resolve()
    start = PurePosixPath(entry.name)
    pending = [PurePosixPath(p) for p in extra] + [start]
    result = {}
    while pending:
        path = pending.pop()
        dest = PurePosixPath("index.html") if path == start else path
        if dest in result:
            if path == PurePosixPath("index.html") and path != start:
                raise ValueError("A second index.html conflicts with the imported entry point.")
            continue
        raw = safe_file(root, path).read_bytes()
        ext = path.suffix.lower()
        refs = []
        if ext in {".htm", ".html", ".svg"}:
            doc = Document(raw.decode("utf-8-sig"))
            if path == start and metadata:
                raw = doc.publish(*metadata).encode()
            refs = doc.refs
        elif ext == ".css":
            refs = css_urls(raw.decode("utf-8-sig"))
        elif ext in {".js", ".mjs"}:
            code = raw.decode("utf-8-sig")
            refs = MODULE_URL.findall(code)
            # fetch() in an external script resolves relative to the document.
            for ref in DOCUMENT_URL.findall(code):
                if dep := local_path(PurePosixPath("."), ref):
                    pending.append(dep)
        if SECRET.search(raw):
            raise ValueError(f"Possible credential in {path}. Inspect and remove it before publishing.")
        result[dest] = raw
        for ref in refs:
            if dep := local_path(path.parent, ref):
                if dep == PurePosixPath("index.html") and start.name != "index.html":
                    continue
                if dep == start and start.name != "index.html":
                    raise ValueError(f"Use a fragment or ./ for a link back to {start}.")
                pending.append(dep)
    return result
