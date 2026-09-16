"""Generowanie 1-stronicowego raportu HTML i konwersja do PDF przez Chrome."""

from __future__ import annotations

import html
import shutil
import subprocess
import tempfile
from datetime import date
from pathlib import Path

from .analyze import AuditResult
from .models import Business

_YES = "TAK"
_NO = "nie"
_SEV = {3: "krytyczna", 2: "wazna", 1: "drobna"}


def _b(value: bool) -> str:
    return _YES if value else _NO


def _cell(value: bool) -> str:
    cls = "ok" if value else "bad"
    return f"<td class='c {cls}'>{_b(value)}</td>"


def _num(value: float) -> str:
    if float(value) == int(value):
        return f"{int(value)}"
    return f"{value:.1f}".replace(".", ",")


def _rating(value: float) -> str:
    return f"{value:.1f}".replace(".", ",") if value else "brak"


def _column(b: Business, is_client: bool = False) -> str:
    cls = "client" if is_client else ""
    tag = "<div class='who'>KLIENT</div>" if is_client else ""
    return (
        f"<th class='{cls}'>{tag}{html.escape(b.name)}"
        f"<div class='cat'>{html.escape(b.category or 'brak kategorii')}</div></th>"
    )


def render_html(result: AuditResult, client_name: str | None = None) -> str:
    today = date.today().strftime("%d.%m.%Y")
    r = result
    client = r.client
    comps = r.competitors
    name = client_name or client.name
    is_sample = r.source.upper().startswith("PRZYKLAD")

    header_cols = _column(client, is_client=True)
    for c in comps:
        header_cols += _column(c)

    def row(label: str, getter, fmt) -> str:
        cells = f"<td class='c'>{fmt(getter(client))}</td>"
        for c in comps:
            cells += f"<td class='c'>{fmt(getter(c))}</td>"
        return f"<tr><td class='lbl'>{label}</td>{cells}</tr>"

    def bool_row(label: str, getter) -> str:
        cells = _cell(bool(getter(client)))
        for c in comps:
            cells += _cell(bool(getter(c)))
        return f"<tr><td class='lbl'>{label}</td>{cells}</tr>"

    table_rows = ""
    table_rows += row("Liczba opinii", lambda b: b.reviews, _num)
    table_rows += row("Srednia ocen", lambda b: b.rating, _rating)
    table_rows += bool_row("Zdjecia", lambda b: b.has_photos)
    table_rows += bool_row("Posty / aktualnosci", lambda b: b.has_posts)
    table_rows += bool_row("Odpowiedzi na opinie", lambda b: b.responds_to_reviews)
    table_rows += bool_row("Strona WWW", lambda b: b.website)

    gaps_html = ""
    for g in r.gaps[:6]:
        sev = _SEV.get(g.severity, "")
        gaps_html += (
            f"<li><span class='sev s{g.severity}'>{sev}</span>"
            f"<b>{html.escape(g.title)}.</b> {html.escape(g.detail)}</li>"
        )
    if not gaps_html:
        gaps_html = (
            "<li>Nie wykryto istotnych luk. Wizytowka klienta wypada dobrze.</li>"
        )

    fixes_html = ""
    for i, f in enumerate(r.fixes, 1):
        fixes_html += (
            f"<li><span class='n'>{i}</span><b>{html.escape(f.title)}.</b> "
            f"{html.escape(f.detail)}</li>"
        )

    total = len(comps) + 1
    sample_banner = (
        "<div class='sample'>DOKUMENT PRZYKLADOWY, dane wygenerowane na potrzeby "
        "demonstracji. To nie jest raport realnej firmy.</div>"
        if is_sample
        else ""
    )

    return f"""<!doctype html>
<html lang="pl">
<head>
<meta charset="utf-8">
<title>Audyt Wizytowki Google</title>
<style>
  @page {{ size: A4; margin: 12mm 12mm; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system, "Segoe UI", Arial, sans-serif; color: #1a1a1a;
         font-size: 10.5px; line-height: 1.4; margin: 0; }}
  h1 {{ font-size: 19px; margin: 0 0 2px; }}
  h2 {{ font-size: 12px; margin: 12px 0 5px; color: #1558d6;
        border-bottom: 2px solid #1558d6; padding-bottom: 2px; }}
  .brand {{ color: #1558d6; font-weight: 700; }}
  .meta {{ color: #666; font-size: 9.5px; margin-bottom: 8px; }}
  .hero {{ background: #1558d6; color: #fff; border-radius: 10px; padding: 12px 16px;
           margin: 8px 0 4px; display: flex; align-items: center; gap: 16px; }}
  .hero .score {{ font-size: 34px; font-weight: 800; line-height: 1; }}
  .hero .sub {{ font-size: 10.5px; opacity: .95; }}
  .hero .rank {{ font-size: 11px; font-weight: 700; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 4px; table-layout: fixed; }}
  th, td {{ text-align: center; padding: 4px 5px; border-bottom: 1px solid #eee;
           vertical-align: middle; word-wrap: break-word; }}
  th {{ background: #f3f6fc; font-size: 9px; color: #333; }}
  th.client {{ background: #1558d6; color: #fff; }}
  th .cat {{ font-weight: 400; font-size: 8px; color: inherit; opacity: .8; margin-top: 2px; }}
  th .who {{ font-size: 8px; font-weight: 700; letter-spacing: .5px; margin-bottom: 1px; }}
  td.lbl, th:first-child {{ text-align: left; font-weight: 600; background: #fafafa;
           width: 26%; font-size: 9.5px; }}
  td.c {{ font-variant-numeric: tabular-nums; }}
  td.ok {{ color: #158a3a; font-weight: 700; }}
  td.bad {{ color: #c0392b; font-weight: 700; }}
  ol, ul {{ margin: 4px 0; padding-left: 0; list-style: none; }}
  li {{ margin: 4px 0; padding-left: 2px; }}
  .n {{ display: inline-block; width: 15px; height: 15px; background: #1558d6; color: #fff;
        border-radius: 50%; text-align: center; font-size: 9px; line-height: 15px;
        font-weight: 700; margin-right: 5px; }}
  .sev {{ display: inline-block; font-size: 8px; text-transform: uppercase;
          padding: 1px 5px; border-radius: 4px; margin-right: 5px; font-weight: 700;
          color: #fff; }}
  .s3 {{ background: #c0392b; }}
  .s2 {{ background: #e08a00; }}
  .s1 {{ background: #7a8699; }}
  .cols {{ display: flex; gap: 18px; }}
  .cols > div {{ flex: 1; }}
  .footer {{ margin-top: 12px; padding-top: 6px; border-top: 1px solid #ddd;
             font-size: 8.5px; color: #777; display: flex; justify-content: space-between; }}
  .sample {{ background: #fff3cd; border: 1px solid #ffe08a; color: #7a5b00;
             padding: 4px 8px; border-radius: 5px; font-size: 9px; display: inline-block;
             margin-bottom: 8px; }}
</style>
</head>
<body>
  {sample_banner}
  <h1>Audyt <span class="brand">Wizytowki Google</span></h1>
  <div class="meta">Firma: {html.escape(name)} &nbsp;|&nbsp; Fraza: "{html.escape(r.query)} {html.escape(r.city)}"
     &nbsp;|&nbsp; Data: {today} &nbsp;|&nbsp; Zrodlo danych: {html.escape(r.source)}
     &nbsp;|&nbsp; FluxLab, fluxlab.pl</div>

  <div class="hero">
    <div><div class="score">{r.score}/100</div></div>
    <div>
      <div class="rank">Pozycja klienta: {r.client_rank} z {total} firm w local-packu (wg liczby opinii)</div>
      <div class="sub">Wynik pokazuje, w ilu kluczowych elementach wizytowki klient dorownuje
         lub wyprzedza {len(comps)} najsilniejszych konkurentow. Im wyzej, tym lepiej.</div>
    </div>
  </div>

  <h2>Klient na tle {len(comps)} konkurentow</h2>
  <table>
    <thead><tr><th>Element wizytowki</th>{header_cols}</tr></thead>
    <tbody>{table_rows}</tbody>
  </table>

  <div class="cols">
    <div>
      <h2>Wykryte luki</h2>
      <ul>{gaps_html}</ul>
    </div>
    <div>
      <h2>5 poprawek na start</h2>
      <ol>{fixes_html}</ol>
    </div>
  </div>

  <div class="footer">
    <span>FluxLab, audyt i optymalizacja Wizytowki Google, fluxlab.pl</span>
    <span>Dane local-packu Map Google. Sygnaly (zdjecia/Posty/odpowiedzi) weryfikowane w wizytowkach.</span>
  </div>
</body>
</html>"""


def html_to_pdf(html_content: str, output_pdf: str | Path) -> Path:
    """Konwertuje HTML do PDF przez google-chrome-stable --headless --print-to-pdf."""
    chrome = (
        shutil.which("google-chrome-stable")
        or shutil.which("google-chrome")
        or shutil.which("chromium")
    )
    if not chrome:
        raise RuntimeError("Nie znaleziono google-chrome-stable/chromium w PATH.")

    output_pdf = Path(output_pdf).resolve()
    output_pdf.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(
        "w", suffix=".html", delete=False, encoding="utf-8"
    ) as f:
        f.write(html_content)
        tmp_html = f.name

    try:
        with tempfile.TemporaryDirectory() as profile:
            cmd = [
                chrome,
                "--headless",
                "--no-sandbox",
                "--disable-gpu",
                f"--user-data-dir={profile}",
                "--no-pdf-header-footer",
                f"--print-to-pdf={output_pdf}",
                f"file://{tmp_html}",
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        if not output_pdf.exists():
            raise RuntimeError(
                f"Chrome nie wygenerowal PDF. stderr: {proc.stderr[:500]}"
            )
    finally:
        Path(tmp_html).unlink(missing_ok=True)
    return output_pdf
