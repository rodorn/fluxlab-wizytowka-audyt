# FluxLab, audyt Wizytowki Google (local pack)

Narzedzie CLI, ktore dla frazy i miasta (np. `mechanik Grodzisk Mazowiecki`)
zbiera z local-packu Map Google top firm, buduje tabele **klient vs 4 konkurentow**,
wykrywa luki w Wizytowce Google (Google Business Profile) i proponuje 5 poprawek,
a na koniec generuje **1-stronicowy raport PDF**.

Beachhead: warsztaty, komisy i serwisy samochodowe, ale narzedzie dziala dla
dowolnej lokalnej branzy (fryzjer, dentysta, restauracja, kancelaria).

## Co dokladnie robi

Dla kazdej firmy w local-packu porownuje:

- liczba opinii i srednia ocen,
- czy sa zdjecia,
- czy sa Posty (aktualnosci),
- czy firma odpowiada na opinie,
- czy jest podpieta strona WWW.

Nastepnie liczy wynik 0-100 (w ilu elementach klient dorownuje lub wyprzedza
konkurencje), wskazuje pozycje klienta w local-packu wg liczby opinii, wypisuje
luki posortowane wg wagi i proponuje 5 konkretnych poprawek.

## Zrodlo danych: live vs JSON

Scrape Map Google jest wrazliwy (JS, ochrona przed botami, rotacja layoutu).
Narzedzie ma dwie sciezki:

1. **`--live "fraza" "miasto"`** (best-effort): proba pobrania publicznego endpointu
   wynikow lokalnych przez `requests` + `beautifulsoup4`. Google czesto zwraca
   strone renderowana JS lub CAPTCHA, wtedy program zglasza czytelny blad i
   podpowiada uzycie JSON. To normalne, nie polegaj na tym produkcyjnie.
2. **`--input plik.json`** (sciezka produkcyjna): wczytuje dane local-packu z pliku
   JSON. Dane zbierasz recznie (5 minut na wpisanie z ekranu Map) albo z platnego
   API (np. SerpAPI / Places API) i mapujesz na format z `examples/`.
3. **`--example`**: wbudowany zestaw `PRZYKLAD` do dema end-to-end.

Format JSON: patrz `examples/PRZYKLAD_mechanik_grodzisk.json`. Firme klienta
oznaczasz `"is_client": true`.

## Uruchomienie

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Demo end-to-end (generuje out/sample_audyt.pdf, oznaczony jako PRZYKLAD):
python -m fluxlab_wizytowka.cli --example --pdf out/sample_audyt.pdf

# Realny audyt z recznie zebranego JSON:
python -m fluxlab_wizytowka.cli --input client_data/warsztat.json \
    --client-name "Auto Serwis Kowalski" --pdf out/audyt_kowalski.pdf

# Proba live (czesto blokowana przez Google):
python -m fluxlab_wizytowka.cli --live "mechanik" "Grodzisk Mazowiecki"
```

PDF powstaje przez `google-chrome-stable --headless --print-to-pdf` (musi byc w PATH).

## Testy

```bash
pip install pytest
python -m pytest -q
```

Testy pokrywaja logike porownania, wykrywania luk, liczenia wyniku i parsowania.

## Cennik (FluxLab)

- **Audyt + optymalizacja Wizytowki: 400-900 zl** (jednorazowo). Audyt PDF plus
  wdrozenie poprawek: zdjecia, kategorie, Posty, opis, ustawienie pozyskiwania opinii.
- **Prowadzenie Wizytowki: 300-700 zl/mc.** Comiesieczne Posty, odpowiedzi na opinie,
  nowe zdjecia, monitoring pozycji w local-packu i raport.

## Bezpieczenstwo

Zadnych sekretow w kodzie. Raporty realnych klientow (`out/*.pdf`, `client_data/`)
sa w `.gitignore` i nie trafiaja do repo. Jedyny commitowany PDF to
`out/sample_audyt.pdf` (dane PRZYKLAD).

---

Wersja online: https://fluxlab.pl/pilnowanie-wizytowki-google. FluxLab, automatyzacja procesow i wdrozenia AI dla malych firm. https://fluxlab.pl
