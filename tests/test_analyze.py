"""Testy logiki porownania i wykrywania luk."""

from __future__ import annotations

import pytest

from fluxlab_wizytowka.analyze import (
    analyze,
    build_metrics,
    compute_score,
    detect_gaps,
    recommend_fixes,
)
from fluxlab_wizytowka.models import Business, Dataset


def _client(**kw) -> Business:
    base = dict(
        name="Klient",
        category="Warsztat",
        rating=4.0,
        reviews=20,
        has_photos=False,
        has_posts=False,
        responds_to_reviews=False,
        website=False,
        is_client=True,
    )
    base.update(kw)
    return Business(**base)


def _strong_competitors() -> list[Business]:
    return [
        Business(
            name="A",
            rating=4.8,
            reviews=200,
            has_photos=True,
            has_posts=True,
            responds_to_reviews=True,
            website=True,
        ),
        Business(
            name="B",
            rating=4.7,
            reviews=150,
            has_photos=True,
            has_posts=False,
            responds_to_reviews=True,
            website=True,
        ),
        Business(
            name="C",
            rating=4.6,
            reviews=100,
            has_photos=True,
            has_posts=True,
            responds_to_reviews=False,
            website=True,
        ),
        Business(
            name="D",
            rating=4.5,
            reviews=60,
            has_photos=True,
            has_posts=False,
            responds_to_reviews=False,
            website=False,
        ),
    ]


def test_detect_gaps_finds_all_weak_client_gaps():
    client = _client()
    gaps = detect_gaps(client, _strong_competitors())
    keys = {g.key for g in gaps}
    assert {"reviews", "photos", "posts", "responses", "website"} <= keys


def test_no_reviews_gap_when_client_leads():
    client = _client(reviews=500)
    gaps = detect_gaps(client, _strong_competitors())
    assert "reviews" not in {g.key for g in gaps}


def test_gaps_sorted_by_severity_desc():
    gaps = detect_gaps(_client(), _strong_competitors())
    sev = [g.severity for g in gaps]
    assert sev == sorted(sev, reverse=True)


def test_reviews_gap_severity_higher_when_far_below():
    far = detect_gaps(_client(reviews=5), _strong_competitors())
    near = detect_gaps(_client(reviews=120), _strong_competitors())
    far_sev = next(g.severity for g in far if g.key == "reviews")
    near_sev = next(g.severity for g in near if g.key == "reviews")
    assert far_sev > near_sev


def test_recommend_fixes_returns_exactly_five():
    client = _client()
    comps = _strong_competitors()
    fixes = recommend_fixes(client, comps, detect_gaps(client, comps))
    assert len(fixes) == 5


def test_recommend_fixes_fills_to_five_when_few_gaps():
    # Klient prawie idealny: malo luk, ale wciaz 5 rekomendacji (fillery).
    client = _client(
        reviews=500,
        rating=5.0,
        has_photos=True,
        has_posts=True,
        responds_to_reviews=True,
        website=True,
    )
    comps = _strong_competitors()
    fixes = recommend_fixes(client, comps, detect_gaps(client, comps))
    assert len(fixes) == 5


def test_score_weak_client_low_strong_client_high():
    comps = _strong_competitors()
    weak = compute_score(build_metrics(_client(), comps), _client(), comps)
    strong_client = _client(
        reviews=500,
        rating=5.0,
        has_photos=True,
        has_posts=True,
        responds_to_reviews=True,
        website=True,
    )
    strong = compute_score(build_metrics(strong_client, comps), strong_client, comps)
    assert weak < strong
    assert 0 <= weak <= 100 and 0 <= strong <= 100
    assert strong == 100


def test_metrics_flag_behind_correctly():
    metrics = build_metrics(_client(), _strong_competitors())
    reviews_m = next(m for m in metrics if m.key == "reviews")
    assert reviews_m.is_behind is True


def test_client_rank_by_reviews():
    ds = Dataset(
        query="mechanik",
        city="X",
        source="PRZYKLAD",
        businesses=[_client(reviews=20), *_strong_competitors()],
    )
    result = analyze(ds)
    # 4 konkurentow ma wiecej opinii => klient ostatni (5).
    assert result.client_rank == 5


def test_analyze_raises_without_client():
    ds = Dataset(
        query="q", city="c", source="PRZYKLAD", businesses=_strong_competitors()
    )
    with pytest.raises(ValueError):
        analyze(ds)


def test_analyze_raises_without_competitors():
    ds = Dataset(query="q", city="c", source="PRZYKLAD", businesses=[_client()])
    with pytest.raises(ValueError):
        analyze(ds)


def test_top_competitors_capped_at_four():
    many = _strong_competitors() + [
        Business(name="E", rating=4.9, reviews=999, has_photos=True),
        Business(name="F", rating=4.9, reviews=888, has_photos=True),
    ]
    ds = Dataset(query="q", city="c", source="PRZYKLAD", businesses=[_client(), *many])
    result = analyze(ds)
    assert len(result.competitors) == 4
    # Najsilniejsi (najwiecej opinii) trafiaja do tabeli.
    assert result.competitors[0].reviews == 999


def test_rating_gap_only_when_meaningfully_lower():
    # Klient 4.0, srednia ~4.65 => luka ratingu obecna.
    gaps = detect_gaps(_client(rating=4.0), _strong_competitors())
    assert "rating" in {g.key for g in gaps}
    # Klient 4.7 blisko sredniej => brak luki ratingu.
    gaps2 = detect_gaps(_client(rating=4.7), _strong_competitors())
    assert "rating" not in {g.key for g in gaps2}
