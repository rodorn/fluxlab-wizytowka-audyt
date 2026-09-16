"""Logika porownania klient vs konkurenci i wykrywania luk w Wizytowce."""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import Business, Dataset

# Ile najlepszych konkurentow bierzemy do tabeli porownawczej.
TOP_COMPETITORS = 4


@dataclass
class Metric:
    """Jedna metryka klienta na tle konkurencji."""

    key: str
    label: str
    client_value: float
    competitor_avg: float
    competitor_best: float
    higher_is_better: bool = True

    @property
    def gap(self) -> float:
        """Roznica klient minus srednia konkurencji (dodatnia = klient lepszy)."""
        diff = self.client_value - self.competitor_avg
        return diff if self.higher_is_better else -diff

    @property
    def is_behind(self) -> bool:
        return self.gap < 0


@dataclass
class Gap:
    """Wykryta luka, ktora klient powinien nadrobic."""

    key: str
    title: str
    detail: str
    severity: int  # 1 (drobna) .. 3 (krytyczna)


@dataclass
class Fix:
    """Konkretna poprawka do wdrozenia."""

    title: str
    detail: str


@dataclass
class AuditResult:
    query: str
    city: str
    source: str
    client: Business
    competitors: list[Business]
    metrics: list[Metric] = field(default_factory=list)
    gaps: list[Gap] = field(default_factory=list)
    fixes: list[Fix] = field(default_factory=list)
    score: int = 0  # 0-100, im wyzej tym lepiej wypada klient

    @property
    def client_rank(self) -> int:
        """Pozycja klienta wg liczby opinii sposrod wszystkich firm (1 = najlepszy)."""
        ordered = sorted(
            [self.client, *self.competitors],
            key=lambda b: (b.reviews, b.rating),
            reverse=True,
        )
        for i, b in enumerate(ordered, 1):
            if b.is_client:
                return i
        return len(ordered)


def _avg(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _top_competitors(dataset: Dataset, limit: int = TOP_COMPETITORS) -> list[Business]:
    """Najsilniejsi konkurenci wg liczby opinii (proxy widocznosci w local-packu)."""
    comp = sorted(
        dataset.competitors,
        key=lambda b: (b.reviews, b.rating),
        reverse=True,
    )
    return comp[:limit]


def build_metrics(client: Business, competitors: list[Business]) -> list[Metric]:
    if not competitors:
        raise ValueError("Brak konkurentow do porownania.")

    def m(key, label, getter, higher=True) -> Metric:
        cvals = [float(getter(c)) for c in competitors]
        return Metric(
            key=key,
            label=label,
            client_value=float(getter(client)),
            competitor_avg=_avg(cvals),
            competitor_best=max(cvals) if higher else min(cvals),
            higher_is_better=higher,
        )

    return [
        m("reviews", "Liczba opinii", lambda b: b.reviews),
        m("rating", "Srednia ocen", lambda b: b.rating),
        m("has_photos", "Zdjecia w wizytowce", lambda b: 1 if b.has_photos else 0),
        m("has_posts", "Posty / aktualnosci", lambda b: 1 if b.has_posts else 0),
        m(
            "responds_to_reviews",
            "Odpowiedzi na opinie",
            lambda b: 1 if b.responds_to_reviews else 0,
        ),
        m("website", "Strona WWW", lambda b: 1 if b.website else 0),
    ]


def detect_gaps(client: Business, competitors: list[Business]) -> list[Gap]:
    """Wykrywa luki klienta wzgledem konkurencji. Zwraca posortowane wg wagi."""
    gaps: list[Gap] = []
    comp_reviews = [c.reviews for c in competitors]
    comp_rating = [c.rating for c in competitors if c.rating > 0]
    avg_reviews = _avg([float(x) for x in comp_reviews])
    avg_rating = _avg(comp_rating)
    best_reviews = max(comp_reviews) if comp_reviews else 0

    # Liczba opinii
    if client.reviews < avg_reviews:
        deficit = int(round(avg_reviews - client.reviews))
        sev = 3 if client.reviews < avg_reviews * 0.5 else 2
        gaps.append(
            Gap(
                key="reviews",
                title="Za malo opinii wzgledem konkurencji",
                detail=(
                    f"Klient ma {client.reviews} opinii, srednia konkurencji to "
                    f"{avg_reviews:.0f} (lider ma {best_reviews}). "
                    f"Brakuje okolo {deficit} opinii, zeby zrownac sie ze srednia. "
                    "Liczba i swiezosc opinii to jeden z najsilniejszych sygnalow "
                    "rankingowych w local-packu."
                ),
                severity=sev,
            )
        )

    # Srednia ocen
    if client.rating > 0 and avg_rating > 0 and client.rating < avg_rating - 0.1:
        gaps.append(
            Gap(
                key="rating",
                title="Nizsza srednia ocen niz konkurenci",
                detail=(
                    f"Ocena klienta {client.rating:.1f} przy sredniej konkurencji "
                    f"{avg_rating:.1f}. Warto systematycznie prosic zadowolonych "
                    "klientow o opinie i reagowac na negatywne."
                ),
                severity=2,
            )
        )

    # Zdjecia
    if not client.has_photos:
        share = _share(competitors, lambda c: c.has_photos)
        gaps.append(
            Gap(
                key="photos",
                title="Brak zdjec w wizytowce",
                detail=(
                    f"Klient nie ma zdjec, a ma je {share:.0f}% konkurentow. "
                    "Wizytowki ze zdjeciami dostaja wiecej klikniec, prosb o trase "
                    "i telefonow."
                ),
                severity=3 if share >= 50 else 2,
            )
        )

    # Posty
    if not client.has_posts:
        share = _share(competitors, lambda c: c.has_posts)
        gaps.append(
            Gap(
                key="posts",
                title="Brak Postow (aktualnosci) w wizytowce",
                detail=(
                    f"Klient nie publikuje Postow, robi to {share:.0f}% konkurentow. "
                    "Regularne Posty (promocje, aktualnosci) sygnalizuja, ze firma "
                    "jest aktywna."
                ),
                severity=1,
            )
        )

    # Odpowiedzi na opinie
    if not client.responds_to_reviews:
        share = _share(competitors, lambda c: c.responds_to_reviews)
        gaps.append(
            Gap(
                key="responses",
                title="Brak odpowiedzi na opinie",
                detail=(
                    f"Klient nie odpowiada na opinie, robi to {share:.0f}% "
                    "konkurentow. Odpowiedzi buduja zaufanie i pokazuja Google, "
                    "ze wizytowka jest zarzadzana."
                ),
                severity=2,
            )
        )

    # Strona WWW
    if not client.website:
        gaps.append(
            Gap(
                key="website",
                title="Brak strony WWW podpietej do wizytowki",
                detail=(
                    "Do wizytowki nie jest podpieta strona WWW. Podpiecie strony "
                    "(lub prostego landinga) zwieksza wiarygodnosc i konwersje."
                ),
                severity=2,
            )
        )

    gaps.sort(key=lambda g: g.severity, reverse=True)
    return gaps


def _share(competitors: list[Business], pred) -> float:
    if not competitors:
        return 0.0
    return 100.0 * sum(1 for c in competitors if pred(c)) / len(competitors)


def recommend_fixes(
    client: Business, competitors: list[Business], gaps: list[Gap]
) -> list[Fix]:
    """Buduje liste 5 konkretnych poprawek na bazie wykrytych luk."""
    catalog: dict[str, Fix] = {
        "reviews": Fix(
            "Uruchom pozyskiwanie opinii",
            "Wysylaj klientom bezposredni link do wystawienia opinii (SMS lub "
            "wizytowka NFC przy kasie). Cel: 8-12 nowych opinii miesiecznie, "
            "az przekroczysz srednia konkurencji.",
        ),
        "rating": Fix(
            "Podnies srednia ocen",
            "Reaguj na negatywne opinie i proaktywnie zbieraj pozytywne od "
            "zadowolonych klientow, aby srednia rosla powyzej konkurencji.",
        ),
        "photos": Fix(
            "Dodaj zdjecia (min. 15-20)",
            "Wgraj zdjecia warsztatu/serwisu, zespolu, realizacji przed i po oraz "
            "logo i zdjecie w tle. Dodawaj nowe co 2-3 tygodnie.",
        ),
        "posts": Fix(
            "Publikuj Posty co tydzien",
            "Krotkie Posty: promocja, sezonowa usluga (np. wymiana opon), "
            "godziny w swieta. Utrzymuje wizytowke jako aktywna.",
        ),
        "responses": Fix(
            "Odpowiadaj na wszystkie opinie",
            "Odpowiadaj na 100% opinii w ciagu 48h, takze pozytywne. Szablony "
            "przyspieszaja prace, a Google premiuje zarzadzane wizytowki.",
        ),
        "website": Fix(
            "Podepnij strone WWW",
            "Podepnij strone lub prosty landing z usluga, cennikiem i formularzem, "
            "aby zwiekszyc konwersje z wizytowki.",
        ),
    }

    fixes: list[Fix] = []
    for g in gaps:
        if g.key in catalog and catalog[g.key] not in fixes:
            fixes.append(catalog[g.key])

    # Uzupelnienie do 5 uniwersalnymi dobrymi praktykami, jesli luk bylo mniej.
    fillers = [
        Fix(
            "Uzupelnij kategorie i uslugi",
            "Ustaw precyzyjna kategorie glowna i dodaj kategorie dodatkowe oraz "
            "liste uslug z opisami. To pomaga trafiac w wiecej zapytan.",
        ),
        Fix(
            "Uzupelnij pelne dane NAP",
            "Zadbaj o spojna nazwe, adres i telefon (NAP) w wizytowce i na stronie "
            "oraz o poprawne godziny otwarcia, takze swiateczne.",
        ),
        Fix(
            "Wlacz wiadomosci i Q&A",
            "Wlacz czat/wiadomosci i uzupelnij sekcje pytan i odpowiedzi typowymi "
            "pytaniami klientow, aby wychwytywac kontakt.",
        ),
        Fix(
            "Dodawaj zdjecia regularnie",
            "Utrzymuj naplyw nowych zdjec (realizacje, zespol) co 2-3 tygodnie, "
            "bo swiezosc tresci wzmacnia pozycje w local-packu.",
        ),
        Fix(
            "Monitoruj pozycje w local-packu",
            "Sprawdzaj co miesiac pozycje na kluczowe frazy i reaguj, gdy "
            "konkurenci przyspieszaja z opiniami lub zdjeciami.",
        ),
    ]
    for f in fillers:
        if len(fixes) >= 5:
            break
        fixes.append(f)

    return fixes[:5]


def compute_score(
    metrics: list[Metric], client: Business, competitors: list[Business]
) -> int:
    """Prosty wynik 0-100: ile metryk klient wygrywa/remisuje z konkurencja."""
    if not metrics:
        return 0
    points = 0.0
    for m in metrics:
        if m.competitor_best == 0 and m.competitor_avg == 0:
            points += 1.0
            continue
        if not m.is_behind:
            points += 1.0
        elif m.competitor_avg > 0 and m.client_value >= m.competitor_avg * 0.7:
            points += 0.5
    return int(round(100 * points / len(metrics)))


def analyze(dataset: Dataset) -> AuditResult:
    client = dataset.client
    if client is None:
        raise ValueError(
            "W zbiorze nie oznaczono klienta (is_client=true). "
            "Ustaw flage dla firmy audytowanej."
        )
    competitors = _top_competitors(dataset)
    if not competitors:
        raise ValueError("Brak konkurentow w zbiorze do porownania.")

    metrics = build_metrics(client, competitors)
    gaps = detect_gaps(client, competitors)
    fixes = recommend_fixes(client, competitors, gaps)
    score = compute_score(metrics, client, competitors)

    return AuditResult(
        query=dataset.query,
        city=dataset.city,
        source=dataset.source,
        client=client,
        competitors=competitors,
        metrics=metrics,
        gaps=gaps,
        fixes=fixes,
        score=score,
    )
