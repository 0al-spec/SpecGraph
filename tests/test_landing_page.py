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
def test_principles_offer_three_dispatch_cases_and_the_evidence_ladder(directory):
    html = (directory / "index.html").read_text(encoding="utf-8")
    css = (PRINCIPLES / "principles.css").read_text(encoding="utf-8")

    assert html.count('name="call" checked') == 1
    for case in ("correct", "masked", "gap"):
        assert f'type="radio" id="{case}" name="call"' in html
        assert f'<label for="{case}">' in html
        assert f'class="finding when-{case}"' in html
        assert f"#{case}:not(:checked) ~ .run .when-{case}" in css
    assert html.count("<details>") == 9
    for level in range(9):
        assert f">L{level}</span>" in html


def test_principles_illustration_keeps_the_four_layers_separate():
    artwork = ElementTree.parse(PRINCIPLES / "layers.svg")
    groups = artwork.findall("{http://www.w3.org/2000/svg}g")
    for layer in ("intent", "model", "code", "outcome"):
        assert sum(group.get("id") == layer for group in groups) == 1


@pytest.mark.parametrize("directory", [PRINCIPLES, PRINCIPLES / "ru"])
def test_dispatch_distinguishes_a_substitution_from_a_missing_observation(directory):
    html = (directory / "index.html").read_text(encoding="utf-8")
    css = (PRINCIPLES / "principles.css").read_text(encoding="utf-8")
    listing = html.split('<div class="listing">', 1)[1].split("</div>", 1)[0]
    code = listing.replace("<b>", "").replace("</b>", "").replace("<i>", "").replace("</i>", "")

    assert '<li class="use-rate"><code>const tag = label(rate)</code>' in code
    assert '<li class="fault when-masked"><code>const tag = label("standard")</code>' in code
    assert '<li class="override when-masked"><code>  return "EXPRESS"</code>' in code
    assert "#masked:checked ~ .run .use-rate" in css
    assert '<li class="record"><code>  record(input)</code>' in code
    assert '<li class="unknown when-gap"><code>  // record(input)</code>' in code
    assert "#gap:checked ~ .run .record" in css
    assert code.count('assert(tag === "EXPRESS")') == 1


def test_russian_principles_use_release_terminology():
    html = (PRINCIPLES / "ru" / "index.html").read_text(encoding="utf-8")
    assert "выпуск" not in html.casefold()
    assert "<strong>Релиз</strong>" in html
