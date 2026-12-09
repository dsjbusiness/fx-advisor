---
name: verify
description: Sprawdzenie przed commitem w tym repo - przebieg end to end na sucho (bez sieci, maili, płatnych API i zapisu na zewnątrz). Użyj po każdej zmianie kodu, przed commitem.
---
# verify

## Uruchomienie (z katalogu głównego repo)
```
python scripts/verify/verify.py
```

Skrypt kopiuje repo do katalogu tymczasowego, usuwa z otoczenia klucze, blokuje sieć i podstawia atrapy.

## Co sprawdza
Składnia, testy z `tests/`, cały raport na danych syntetycznych (`--demo --no-email`), brak wysyłki bez klucza.

Nie sprawdza: prawdziwych kursów z EBC/NBP i dostarczenia maila.

## Oczekiwany wynik
Ostatnia linia `WYNIK verify: ZIELONY`, kod wyjścia 0. Każda linia `[BŁĄD]` = napraw przed commitem.

## Zakres według diffu
Zmiana tylko w `data/*` i plikach stanu: nic. Zmiana tylko wyglądu (CSS w `report.py`): sam `wyglad.py`. Zmiana kodu albo `data/events_*.yaml`: całość.

## Sprzątanie
Samo: katalog tymczasowy znika, repo zostaje bez zmian (skrypt to sprawdza). `verify.py` nie startuje serwerów ani przeglądarek; `wyglad.py` sam zamyka przeglądarkę, także po błędzie.

## Wygląd
```
python scripts/verify/wyglad.py
```
Raport `--demo` w 390 i 1440 px, porównany z merge-base z `origin/main` (te same dane, ten sam dzień). Kod 0 zgodne, 1 różnice (obrazy w `scripts/verify/out/`), 2 błąd. Zmiana zamierzona: obejrzyj `out/obecne`, potem `--aktualizuj` (wzorzec ważny do końca dnia). Wymaga Playwright i Pillow.

Potem, jeśli jest `scripts/visual-check/visual-check.mjs`, uruchom `node scripts/visual-check/visual-check.mjs --baza <lokalny adres>`. Brak pliku albo jego node_modules = jedna linia informacji, nie błąd.

## Uwaga
Workflow z harmonogramem bierze kod z `main`: scalenie = nowy kod od następnego przebiegu. Workflow GitHub nie uruchamiasz w ramach sprawdzenia. Strona (GitHub Pages z `main:/docs`, publiczna) zmienia się dopiero po przebiegu workflow, który generuje `docs/index.html`.
