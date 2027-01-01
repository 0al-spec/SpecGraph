"""Build a fresh static landing tree with content-versioned local asset URLs."""

import argparse
import hashlib
import re
import shutil
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

# Restrict substitutions to the landing's quoted attributes and CSS url() values.
HTML_URL = re.compile(r"""(?<![\w:-])(?:src|href|poster)\s*=\s*(['"])(?P<url>[^'"]+)\1""", re.I)
CSS_URL = re.compile(r"""url\(\s*(['"]?)(?P<url>[^'"()]+?)\1\s*\)""", re.I)
ASSETS = {
    ".css",
    ".js",
    ".svg",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".avif",
    ".ico",
    ".woff",
    ".woff2",
    ".otf",
    ".ttf",
    ".gif",
}


def version_url(root: Path, page: Path, url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme or parts.netloc or Path(parts.path).suffix.lower() not in ASSETS:
        return url
    base = "/" + page.relative_to(root).as_posix()
    # Resolve like the browser, including ../ at the site root.
    asset = root / urljoin(base, unquote(parts.path)).lstrip("/")
    if not asset.resolve().is_relative_to(root.resolve()) or not asset.is_file():
        raise ValueError(f"Missing or unsafe asset in {base}: {url}")
    digest = hashlib.sha256(asset.read_bytes()).hexdigest()[:20]
    query = [item for item in parts.query.split("&") if item and not item.startswith("v=")]
    query.append("v=" + digest)
    return parts._replace(query="&".join(query)).geturl()


def rewrite(root: Path, page: Path, pattern: re.Pattern) -> None:
    def replace(match: re.Match) -> str:
        start, end = match.span("url")
        return (
            match[0][: start - match.start()]
            + version_url(root, page, match["url"])
            + match[0][end - match.start() :]
        )

    page.write_text(pattern.sub(replace, page.read_text(encoding="utf-8")), encoding="utf-8")


def inline_layers(root: Path, page: Path) -> None:
    # WebKit can render a fragment-selected SVG image as a still. Keep the
    # original img for source previews and animate in the page when built.
    html = page.read_text(encoding="utf-8")
    if "data-inline-layers" not in html:
        return
    image = re.search(r'<img data-inline-layers [^>]*alt="([^"]+)"[^>]*>', html)
    if not image or html.count("data-inline-layers") != 1:
        raise ValueError(f"Expected a single labelled layers image in {page}")
    svg = (root / "principles/layers.svg").read_text(encoding="utf-8")
    labelled = svg.replace("<svg ", f'<svg role="img" aria-label="{image[1]}" ', 1)
    page.write_text(html.replace(image[0], labelled), encoding="utf-8")


def build(repo: Path, output: Path) -> None:
    source = repo / "landing"
    if output.resolve().is_relative_to(source.resolve()):
        raise ValueError("Build outside the landing source tree")
    reminder = repo / "tools/landing/class-reminder.js"
    # Never copy a linked file from outside the checkout into a public artifact.
    if (
        reminder.is_symlink()
        or source.is_symlink()
        or any(p.is_symlink() for p in source.rglob("*"))
    ):
        raise ValueError("Landing inputs must not contain symbolic links")
    shutil.copytree(source, output, ignore=shutil.ignore_patterns("check", ".DS_Store"))
    scripts = output / "tools" / "landing"
    scripts.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(reminder, scripts / "class-reminder.js")
    # Font and image changes must invalidate the referencing stylesheet too.
    for sheet in output.rglob("*.css"):
        rewrite(output, sheet, CSS_URL)
    for page in output.rglob("*.html"):
        rewrite(output, page, HTML_URL)
        inline_layers(output, page)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(Path(__file__).resolve().parents[1], parser.parse_args().output)
