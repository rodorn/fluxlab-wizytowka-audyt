"""Pobieranie local-packu Map Google z fallbackiem na wejscie JSON.

Scrape Map Google jest wrazliwy (JS, rotacja layoutu, ochrona przed botami).
Modul probuje publicznego endpointu wynikow lokalnych, a gdy trafi na blokade
albo tresc renderowana JS, zglasza LocalPackBlocked. Wtedy CLI korzysta z
wejscia JSON (realny eksport recznie zebranych danych lub zestaw PRZYKLAD).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .models import Business, Dataset

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0"


class LocalPackBlocked(RuntimeError):
    """Podnoszone, gdy nie da sie pobrac local-packu na zywo."""


def _import_requests():
    try:
        import requests  # noqa: PLC0415

        return requests
    except ImportError as e:  # pragma: no cover
        raise LocalPackBlocked(
            "Brak biblioteki requests. Zainstaluj zaleznosci albo uzyj --input JSON."
        ) from e


def fetch_local_pack(
    query: str, city: str, limit: int = 5, timeout: int = 15
) -> Dataset:
    """Proba pobrania local-packu na zywo. Rzuca LocalPackBlocked przy problemie.

    Uwaga: to sciezka best-effort. Google agresywnie broni sie przed scrapingiem
    i najczesciej zwraca strone wymagajaca JS lub CAPTCHA, dlatego produkcyjnie
    poleca sie sciezke --input JSON (patrz README).
    """
    requests = _import_requests()
    from bs4 import BeautifulSoup  # noqa: PLC0415

    phrase = f"{query} {city}".strip()
    url = "https://www.google.com/search"
    params = {"q": phrase, "tbm": "lcl", "hl": "pl", "gl": "pl"}
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "pl-PL,pl;q=0.9"}

    try:
        resp = requests.get(url, params=params, headers=headers, timeout=timeout)
    except Exception as e:  # noqa: BLE001
        raise LocalPackBlocked(f"Blad sieci przy pobieraniu Map: {e}") from e

    if resp.status_code != 200:
        raise LocalPackBlocked(f"Google zwrocil status {resp.status_code}.")

    lowered = resp.text.lower()
    if "recaptcha" in lowered or "/sorry/" in lowered or "unusual traffic" in lowered:
        raise LocalPackBlocked("Google pokazal CAPTCHA / wykryl nietypowy ruch.")

    businesses = _parse_local_results(resp.text, BeautifulSoup, limit=limit)
    if not businesses:
        raise LocalPackBlocked(
            "Nie udalo sie sparsowac wynikow (tresc renderowana JS lub zmiana layoutu)."
        )

    return Dataset(query=query, city=city, source="live", businesses=businesses)


def _parse_local_results(html_text: str, soup_cls, limit: int = 5) -> list[Business]:
    """Parsuje kafelki wynikow lokalnych. Best-effort, tolerancyjny na braki."""
    soup = soup_cls(html_text, "html.parser")
    results: list[Business] = []

    for block in soup.select("div.rllt__details"):
        text = block.get_text(" ", strip=True)
        name_el = block.select_one("div.dbg0pd, span.OSrXXb, div[role='heading']")
        name = name_el.get_text(strip=True) if name_el else _first_line(text)
        if not name:
            continue

        rating, reviews = _parse_rating_reviews(text)
        category = _parse_category(text)

        results.append(
            Business(
                name=name,
                category=category,
                rating=rating,
                reviews=reviews,
                # Tych sygnalow nie da sie wiarygodnie odczytac z local-packu
                # bez wejscia w kazda wizytowke; zostawiamy do uzupelnienia recznie.
                has_photos=False,
                has_posts=False,
                responds_to_reviews=False,
            )
        )
        if len(results) >= limit:
            break

    return results


def _first_line(text: str) -> str:
    return text.split("  ")[0].strip() if text else ""


def _parse_rating_reviews(text: str) -> tuple[float, int]:
    rating = 0.0
    reviews = 0
    m_rating = re.search(r"(\d[.,]\d)\s*(?:gwiazd|star|\()", text)
    if not m_rating:
        m_rating = re.search(r"\b(\d[.,]\d)\b", text)
    if m_rating:
        rating = float(m_rating.group(1).replace(",", "."))
    m_rev = re.search(
        r"\(?\s*([\d\s]{1,7})\s*\)?\s*(?:opini|recenz|review)", text, re.I
    )
    if m_rev:
        reviews = int(re.sub(r"\D", "", m_rev.group(1)) or 0)
    return rating, reviews


def _parse_category(text: str) -> str:
    m = re.search(r"(?:opini[ei]|reviews?)\s*[·•]\s*([^·•]+)", text, re.I)
    return m.group(1).strip() if m else ""


def load_from_json(path: str | Path) -> Dataset:
    """Wczytuje zestaw danych z pliku JSON (fallback / sciezka produkcyjna)."""
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    businesses = [Business.from_dict(b) for b in data.get("businesses", [])]
    return Dataset(
        query=data.get("query", ""),
        city=data.get("city", ""),
        source=data.get("source", "json"),
        businesses=businesses,
    )
