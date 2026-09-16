"""CLI audytu Wizytowki Google (FluxLab)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .analyze import analyze
from .report import html_to_pdf, render_html
from .scrape import LocalPackBlocked, fetch_local_pack, load_from_json

_EXAMPLE = (
    Path(__file__).resolve().parent.parent
    / "examples"
    / "PRZYKLAD_mechanik_grodzisk.json"
)


def _print_summary(result) -> None:
    r = result
    print(f"\n=== Audyt Wizytowki Google, zrodlo: {r.source} ===")
    print(f'Fraza: "{r.query} {r.city}"')
    print(f"Klient: {r.client.name}")
    print(f"Wynik: {r.score}/100, pozycja {r.client_rank} z {len(r.competitors) + 1}")
    print("\nMetryki (klient vs srednia konkurencji):")
    for m in r.metrics:
        flag = "  ponizej" if m.is_behind else "  ok"
        print(f"  - {m.label}: {m.client_value:g} vs {m.competitor_avg:.1f}{flag}")
    print(f"\nWykryte luki ({len(r.gaps)}):")
    for g in r.gaps:
        print(f"  [{g.severity}] {g.title}")
    print("\n5 poprawek:")
    for i, f in enumerate(r.fixes, 1):
        print(f"  {i}. {f.title}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="fluxlab-wizytowka",
        description="Audyt Wizytowki Google (local pack) dla lokalnych firm.",
    )
    p.add_argument("query", nargs="?", help='Fraza, np. "mechanik"')
    p.add_argument("city", nargs="?", help='Miasto, np. "Grodzisk Mazowiecki"')
    p.add_argument(
        "--input",
        "-i",
        help="Plik JSON z danymi local-packu (sciezka produkcyjna / fallback).",
    )
    p.add_argument(
        "--example",
        action="store_true",
        help="Uzyj wbudowanego zestawu PRZYKLAD (demo end-to-end).",
    )
    p.add_argument(
        "--live",
        action="store_true",
        help="Sprobuj pobrac local-pack na zywo (best-effort, czesto blokowane).",
    )
    p.add_argument("--client-name", help="Nazwa firmy klienta do naglowka raportu.")
    p.add_argument(
        "--pdf",
        default="out/audyt_wizytowka.pdf",
        help="Sciezka wynikowego PDF (domyslnie out/audyt_wizytowka.pdf).",
    )
    p.add_argument(
        "--no-pdf", action="store_true", help="Nie generuj PDF, tylko podsumowanie."
    )
    args = p.parse_args(argv)

    # Wybor zrodla danych.
    dataset = None
    if args.input:
        dataset = load_from_json(args.input)
    elif args.example:
        dataset = load_from_json(_EXAMPLE)
    elif args.live:
        if not (args.query and args.city):
            p.error("Tryb --live wymaga podania frazy i miasta.")
        try:
            dataset = fetch_local_pack(args.query, args.city)
            print(f"Pobrano na zywo {len(dataset.businesses)} firm z local-packu.")
        except LocalPackBlocked as e:
            print(f"Live nieudany: {e}", file=sys.stderr)
            print(
                "Uzyj --input z plikiem JSON (patrz README) albo --example dla demo.",
                file=sys.stderr,
            )
            return 2
    else:
        p.error(
            "Podaj zrodlo danych: --input plik.json, --example, albo --live 'fraza' 'miasto'."
        )

    # UWAGA: kolejnosc argument city moze nadpisac dane z JSON tylko gdy podane.
    if args.query and not dataset.query:
        dataset.query = args.query
    if args.city and not dataset.city:
        dataset.city = args.city

    try:
        result = analyze(dataset)
    except ValueError as e:
        print(f"Blad analizy: {e}", file=sys.stderr)
        return 1

    _print_summary(result)

    if not args.no_pdf:
        html_content = render_html(result, client_name=args.client_name)
        try:
            out = html_to_pdf(html_content, args.pdf)
            print(f"\nPDF zapisany: {out}")
        except RuntimeError as e:
            print(f"\nNie udalo sie wygenerowac PDF: {e}", file=sys.stderr)
            return 3

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
