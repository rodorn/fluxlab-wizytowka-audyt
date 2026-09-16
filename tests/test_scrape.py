"""Testy parsowania i wczytywania danych local-packu."""

from __future__ import annotations

from bs4 import BeautifulSoup

from fluxlab_wizytowka.scrape import _parse_local_results, load_from_json
from fluxlab_wizytowka.models import Business


def test_load_example_json():
    from pathlib import Path

    example = (
        Path(__file__).resolve().parent.parent
        / "examples"
        / "PRZYKLAD_mechanik_grodzisk.json"
    )
    ds = load_from_json(example)
    assert ds.source == "PRZYKLAD"
    assert ds.client is not None
    assert ds.client.is_client is True
    assert len(ds.competitors) == 5


def test_business_from_dict_ignores_unknown_keys():
    b = Business.from_dict({"name": "X", "reviews": 10, "_uwaga": "smiec", "junk": 1})
    assert b.name == "X"
    assert b.reviews == 10


def test_parse_local_results_extracts_rating_and_reviews():
    html = """
    <div class="rllt__details">
      <div class="dbg0pd">MotoExpert Grodzisk</div>
      <span>4,8 (214) opinie · Warsztat samochodowy</span>
    </div>
    """
    results = _parse_local_results(html, BeautifulSoup)
    assert len(results) == 1
    assert results[0].name == "MotoExpert Grodzisk"
    assert results[0].rating == 4.8
    assert results[0].reviews == 214


def test_parse_local_results_empty_html():
    assert _parse_local_results("<html><body>nic</body></html>", BeautifulSoup) == []
