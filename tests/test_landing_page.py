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
