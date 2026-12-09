"""Zrzuty raportu (--demo) w 390 i 1440 px i porównanie z wzorcem.

    python scripts/verify/wyglad.py                 porównaj
    python scripts/verify/wyglad.py --aktualizuj    przyjmij obecny wygląd jako wzorzec (na dziś)
    python scripts/verify/wyglad.py --baza <ref>    inna gałąź bazowa (domyślnie origin/main)

Raport demo zależy od daty, więc wzorzec żyje jeden dzień: domyślnie powstaje przy każdym
przebiegu z merge-base z gałęzią bazową, z obecnymi danymi (liczy się tylko kod).
Zrzuty leżą w scripts/verify/out/ (poza gitem). Kod wyjścia: 0 zgodne, 1 różnice, 2 błąd.
"""
import argparse
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import traceback
from datetime import date
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _baza import REPO, STRAZ, WRAZLIWE, pliki  # noqa: E402

from PIL import Image, ImageChops  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

OUT = Path(__file__).resolve().parent / "out"
SZEROKOSCI = {390: 844, 1440: 900}
PROG_KANALU = 24   # różnica na kanale, od której piksel liczy się jako inny
TOLERANCJA = 50    # dopuszczalna liczba innych pikseli
DANE = re.compile(r"^(data/|fx_.*state\.json$)")


def git(*args):
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, check=True).stdout


def kopiuj(cel, tylko=lambda p: True):
    for p in filter(tylko, pliki()):
        (cel / p).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / p, cel / p)


def raport(katalog, straz):
    """Generuje raport demo w katalogu (bez sieci i kluczy) i zwraca HTML bez godziny wygenerowania."""
    env = {k: v for k, v in os.environ.items() if not WRAZLIWE.search(k)}
    env.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(straz))
    r = subprocess.run([sys.executable, "main.py", "--demo", "--no-email", "--quiet", "--out", "r.html"],
                       cwd=katalog, env=env, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=300)
    if r.returncode:
        raise RuntimeError(f"main.py --demo: kod {r.returncode}\n{r.stderr[-2000:]}")
    html = (katalog / "r.html").read_text(encoding="utf-8")
    return re.sub(r"(\d{4}-\d{2}-\d{2}) \d{2}:\d{2}", r"\1 00:00", html)


def zrzuty(html, cel):
    shutil.rmtree(cel, ignore_errors=True)
    cel.mkdir(parents=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--font-render-hinting=none", "--disable-gpu"])
        try:
            for szer, wys in SZEROKOSCI.items():
                page = browser.new_page(viewport={"width": szer, "height": wys})
                page.route("**/*", lambda route: route.abort())  # raport ma działać bez sieci
                page.set_content(html, wait_until="load")
                page.evaluate("document.fonts.ready.then(() => true)")
                page.screenshot(path=str(cel / f"raport-{szer}.png"), full_page=True, animations="disabled")
                page.close()
        finally:
            browser.close()


def porownaj(a, b, roznica):
    ia, ib = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
    if ia.size != ib.size:
        return f"rozmiar {ia.size} -> {ib.size}"
    r, g, bl = ImageChops.difference(ia, ib).split()
    maska = ImageChops.lighter(ImageChops.lighter(r, g), bl).point(lambda v: 255 if v > PROG_KANALU else 0)
    inne = maska.histogram()[255]
    if inne <= TOLERANCJA:
        return None
    Image.composite(Image.new("RGB", ib.size, (255, 0, 255)), ib, maska).save(roznica)
    return f"{inne} pikseli inne"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--aktualizuj", action="store_true")
    ap.add_argument("--baza", default="origin/main")
    a = ap.parse_args()
    wzorzec, obecne, roznice, meta = OUT / "wzorzec", OUT / "obecne", OUT / "roznice", OUT / "wzorzec.txt"
    shutil.rmtree(roznice, ignore_errors=True)
    dzis = date.today().isoformat()
    with tempfile.TemporaryDirectory(prefix="fx-wyglad-", ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        straz = tmp / "straz"
        straz.mkdir()
        (straz / "sitecustomize.py").write_text(STRAZ, encoding="utf-8")
        teraz = tmp / "teraz"
        kopiuj(teraz)
        html = raport(teraz, straz)
        if a.aktualizuj:
            zrzuty(html, wzorzec)
            meta.write_text(f"reczny {dzis}\n", encoding="utf-8")
            print(f"Wzorzec zapisany w {wzorzec} (ważny do końca dnia)")
            return 0
        if meta.exists() and meta.read_text(encoding="utf-8").strip() == f"reczny {dzis}":
            print("Wzorzec: ręczny z dziś; usuń scripts/verify/out/, żeby wrócić do bazy")
        else:
            sha = git("merge-base", "HEAD", a.baza).decode().strip()
            baza = tmp / "baza"
            with tarfile.open(fileobj=io.BytesIO(git("archive", sha))) as tar:
                tar.extractall(baza, filter="data")
            kopiuj(baza, DANE.match)
            meta.unlink(missing_ok=True)
            zrzuty(raport(baza, straz), wzorzec)
            print(f"Wzorzec: baza {sha[:7]}")
        zrzuty(html, obecne)
    roznice.mkdir(parents=True, exist_ok=True)
    zle = 0
    for p in sorted(obecne.glob("*.png")):
        wynik = porownaj(wzorzec / p.name, p, roznice / p.name)
        print(f"{'RÓŻNICA' if wynik else 'OK     '} {p.stem}{': ' + wynik if wynik else ''}")
        zle += bool(wynik)
    if zle:
        print("Wygląd inny. Obejrzyj scripts/verify/out/obecne i out/roznice; zmiana zamierzona = --aktualizuj.")
        return 1
    print("wyglad: bez różnic")
    return 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(2)
