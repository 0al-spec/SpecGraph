import hashlib
from pathlib import Path
from xml.etree import ElementTree

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
PRINCIPLES = REPO_ROOT / "landing" / "principles"


def test_landing_page_links_to_specgraph_space():
    html = (REPO_ROOT / "landing" / "index.html").read_text(encoding="utf-8")

    assert html.count('href="https://specgraph.space"') >= 2
    assert "Open SpecGraph Space" in html


def test_home_links_to_the_principles_page():
    home = (REPO_ROOT / "landing" / "index.html").read_text(encoding="utf-8")

    assert 'href="/principles/"' in home
    assert 'id="contact"' in home


@pytest.mark.parametrize(
    ("directory", "language", "other_language", "switch", "assets"),
    [(PRINCIPLES, "en", "ru", "ru/", "./"), (PRINCIPLES / "ru", "ru", "en", "../", "../")],
)
def test_principles_navigation_and_assets(directory, language, other_language, switch, assets):
    html = (directory / "index.html").read_text(encoding="utf-8")

    assert f'<html lang="{language}">' in html
    assert f'hreflang="{other_language}" href="{switch}"' in html
    assert 'href="/#contact"' in html
    for section in ("principles", "example", "evidence"):
        assert f'href="#{section}"' in html
        assert html.count(f'id="{section}"') == 1
    for resource in ("principles.css", "layers.svg", "marks.svg"):
        assert f'"{assets}{resource}' in html
        assert (directory / assets / resource).is_file()


@pytest.mark.parametrize("directory", [PRINCIPLES, PRINCIPLES / "ru"])
def test_principles_offer_bound_dispatch_cases_and_the_evidence_ladder(directory):
    html = (directory / "index.html").read_text(encoding="utf-8")
    css = (PRINCIPLES / "principles.css").read_text(encoding="utf-8")

    assert html.count('name="call" checked') == 1
    assert 'id="masked" name="call" checked' in html
    for case in ("correct", "choice", "masked", "output", "gap"):
        assert f'type="radio" id="{case}" name="call"' in html
        assert f'<label for="{case}">' in html
        assert f'class="finding when-{case}"' in html
        assert f"#{case}:not(:checked) ~ .run .when-{case}" in css
    assert "client.bind" in html and "DecisionFlow" in html
    assert "/Examples/BoundDispatch" in html
    assert html.split('id="evidence"', 1)[1].count("<details>") == 9
    for level in range(9):
        assert f">L{level}</span>" in html


def test_principles_illustration_keeps_the_four_layers_separate():
    artwork = ElementTree.parse(PRINCIPLES / "layers.svg")
    groups = artwork.findall("{http://www.w3.org/2000/svg}g")
    for layer in ("intent", "model", "code", "outcome"):
        assert sum(group.get("id") == layer for group in groups) == 1


def test_principles_motion_finishes_on_the_static_illustration():
    root = ElementTree.parse(PRINCIPLES / "layers.svg").getroot()
    svg = "{http://www.w3.org/2000/svg}"
    assert root.get("viewBox") == "0 0 704 666"
    css = (PRINCIPLES / "principles.css").read_text()
    motion = css.split("@media (prefers-reduced-motion: no-preference)")[-1]
    assert motion != css and "infinite" not in motion
    assert "#play" not in css
    for layer, part in (
        ("intent", "mesh"),
        ("model", "node"),
        ("code", "line"),
        ("outcome", "ring"),
    ):
        assert f".drawing > svg .{part} " in motion
        group = root.find(f"{svg}g[@id='{layer}']")
        assert group.find(f".//*[@class='{part}']") is not None
    for rail in root.findall(".//*[@class='rail']"):
        assert rail.get("opacity") == "0"


@pytest.mark.parametrize("directory", [PRINCIPLES, PRINCIPLES / "ru"])
def test_bound_dispatch_keeps_the_label_test_independent_of_the_fault(directory):
    html = (directory / "index.html").read_text(encoding="utf-8")
    css = (PRINCIPLES / "principles.css").read_text(encoding="utf-8")
    markup = html.split('<div class="listing">', 1)[1].split("</div>", 1)[0]
    listing = ElementTree.fromstring(markup)
    snippets = {
        (state, "".join(row.find("code").itertext()).strip())
        for row in listing.findall("li")
        for state in row.get("class", "").split()
    }

    assert ("use-rate", "const tag = label(rate)") in snippets
    assert ("when-masked", 'const tag = label("standard")') in snippets
    assert ("when-masked", 'return "EXPRESS"') in snippets
    assert ("record", "record(input)") in snippets
    assert ("when-gap", "// record(input)") in snippets
    assert ("when-output", 'return "STANDARD"') in snippets
    assert ("assertion", 'assert(tag === "EXPRESS")') in snippets
    assert any(
        "when-choice" in badge.get("class", "").split() and "standard" in "".join(badge.itertext())
        for badge in listing.findall("./li/span")
    )
    assert "#masked:checked ~ .run .use-rate" in css
    assert "#gap:checked ~ .run :is(.record, .confirmed)" in css
    assert ":is(#choice, #output):checked ~ .run .express-mark" in css
    assert ":is(#correct, #masked, #gap):checked ~ .run .standard-mark" in css


def test_russian_principles_use_release_terminology():
    html = (PRINCIPLES / "ru" / "index.html").read_text(encoding="utf-8")
    assert "выпуск" not in html.casefold()
    assert "<strong>Релиз</strong>" in html


@pytest.fixture
def build(monkeypatch):
    monkeypatch.syspath_prepend(str(REPO_ROOT))
    from tools.build_landing import build

    return build


def _digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()[:20]


def test_landing_build_versions_the_deployed_bytes(tmp_path, build):
    site = tmp_path / "site"
    build(REPO_ROOT, site)
    script = "tools/landing/class-reminder.js"
    assert f"{script}?v={_digest(site / script)}" in (site / "index.html").read_text()
    base = site / "principles"
    for lang, prefix in (("", "./"), ("ru", "../")):
        html = (base / lang / "index.html").read_text()
        source = (PRINCIPLES / lang / "index.html").read_text()
        label = source.split("data-inline-layers")[1].split('alt="')[1].split('"')[0]
        assert html.count(f'<svg role="img" aria-label="{label}"') == 1
        assert "layers.svg" not in html and "data-inline-layers" not in html
        assert (base / "layers.svg").read_text().split(">", 1)[1] in html
        for asset in ("principles.css", "marks.svg"):
            url = f"{prefix}{asset}?v={_digest(base / asset)}"
            assert url + ("#brand" if asset == "marks.svg" else "") in html
        assert 'href="/#contact"' in html
        assert "https://fonts.googleapis.com/css2?family=Fira+Code&amp;display=swap" in html
    assert not (site / "check").exists()


def test_landing_versions_only_changed_resources_and_their_dependents(tmp_path, build):
    source = tmp_path / "landing"
    source.mkdir()
    script = tmp_path / "tools/landing/class-reminder.js"
    script.parent.mkdir(parents=True)
    script.write_text("ready()")
    page = source / "index.html"
    markup = '<link href="site.css"><img src="/mark.svg?mode=1&v=old#id">'
    page.write_text(markup)
    (source / "site.css").write_text('a {src: url("a.woff2")}')
    (source / "mark.svg").write_text("mark")
    font = source / "a.woff2"
    for name, content in (("first", "a"), ("repeat", "a"), ("changed", "b")):
        font.write_text(content)
        site = tmp_path / name
        build(tmp_path, site)
        assert f"a.woff2?v={_digest(font)}" in (site / "site.css").read_text()
        assert (site / "index.html").read_text() == (
            f'<link href="site.css?v={_digest(site / "site.css")}">'
            f'<img src="/mark.svg?mode=1&v={_digest(source / "mark.svg")}#id">'
        )
    original = (tmp_path / "first/index.html").read_bytes()
    assert original == (tmp_path / "repeat/index.html").read_bytes()
    assert original != (tmp_path / "changed/index.html").read_bytes()
    assert page.read_text() == markup
    font.unlink()
    with pytest.raises(ValueError, match="a.woff2"):
        build(tmp_path, tmp_path / "missing")


def test_landing_rejects_linked_files_before_packaging(tmp_path, build):
    source = tmp_path / "landing"
    source.mkdir()
    (source / "file.css").symlink_to(tmp_path / "outside.css")
    with pytest.raises(ValueError, match="symbolic links"):
        build(tmp_path, tmp_path / "site")
    assert not (tmp_path / "site").exists()
