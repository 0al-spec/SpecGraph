from pathlib import Path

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
