"""Wspólna część skilla verify: kopia repo w katalogu tymczasowym, bez sieci i bez sekretów."""
from __future__ import annotations

import importlib.util
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import types
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WRAZLIWE = re.compile(r"KEY|TOKEN|SECRET|PASS|WEBHOOK|SHEET|CREDENTIAL|MAIL|RESEND|GOOGLE|GA4|TELEGRAM|SMTP|_SA_", re.I)
# w procesach potomnych (testy) połączenia poza localhost też są blokowane
STRAZ = """import socket
_c = socket.socket.connect
def connect(self, a):
    if isinstance(a, tuple) and a[0] not in ("127.0.0.1", "::1", "localhost"):
        raise RuntimeError(f"verify: sieć zablokowana ({a[0]})")
    return _c(self, a)
socket.socket.connect = connect
"""
# plików z tokenami i hasłami nie kopiujemy nawet do katalogu tymczasowego
POMIN = re.compile(r"(^|/)(\.env|[^/]*(token|credentials)[^/]*\.json)$", re.I)
WYWOLANIA: list[tuple[str, str]] = []


def pliki() -> list[str]:
    out = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                         capture_output=True, check=True).stdout.decode("utf-8")
    return [p for p in out.split("\0") if p and (REPO / p).is_file()]


def stan_repo() -> str:
    return subprocess.run(["git", "-C", str(REPO), "status", "--porcelain"], capture_output=True, text=True).stdout


class Odpowiedz:
    def __init__(self, dane=None, status=200, tekst=None, naglowki=None):
        import json
        self._dane = dane
        self.status_code = status
        self.text = tekst if tekst is not None else json.dumps(dane)
        self.content = self.text.encode("utf-8")
        self.headers = naglowki or {}
        self.ok = status < 400
        self.url = ""
        self.encoding = "utf-8"
        self.apparent_encoding = "utf-8"

    def json(self):
        import json
        return self._dane if self._dane is not None else json.loads(self.text)

    def raise_for_status(self):
        if not self.ok:
            import requests
            raise requests.HTTPError(f"HTTP {self.status_code}", response=self)

    def iter_content(self, n=65536):
        yield self.content

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def atrapa_http(obsluga):
    """obsluga(metoda, url, kwargs) -> Odpowiedz. Każde wywołanie requests ląduje tutaj."""
    import requests

    def request(self, method, url, **kw):
        WYWOLANIA.append((method.upper(), url))
        r = obsluga(method.upper(), url, kw)
        if r is None:
            raise AssertionError(f"nieoczekiwane żądanie: {method} {url}")
        r.url = url
        return r

    requests.sessions.Session.request = request


def atrapa_modulu(nazwa: str, **atrybuty):
    """Podstawia moduł zewnętrznego klienta (nie musi być zainstalowany)."""
    czesci = nazwa.split(".")
    for i in range(len(czesci)):
        n = ".".join(czesci[: i + 1])
        if n not in sys.modules:
            sys.modules[n] = types.ModuleType(n)
        if i:
            setattr(sys.modules[".".join(czesci[:i])], czesci[i], sys.modules[n])
    for k, v in atrybuty.items():
        setattr(sys.modules[nazwa], k, v)
    return sys.modules[nazwa]


def importuj(sciezka: str, nazwa: str | None = None):
    p = Path.cwd() / sciezka
    nazwa = nazwa or p.stem
    spec = importlib.util.spec_from_file_location(nazwa, p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nazwa] = mod
    spec.loader.exec_module(mod)
    return mod


def testy(*polecenie: str) -> None:
    """Uruchamia testy repo w kopii; polecenie to argumenty po `python`."""
    r = subprocess.run([sys.executable, *polecenie], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=600)
    wyjscie = (r.stdout + r.stderr).strip().splitlines()
    print("\n".join(wyjscie[-(25 if r.returncode else 3):]))
    assert r.returncode == 0, f"testy czerwone (kod {r.returncode}): {' '.join(polecenie)}"


def skladnia() -> int:
    n = 0
    for p in pliki():
        if p.endswith(".py"):
            compile((Path.cwd() / p).read_bytes(), p, "exec")
            n += 1
    return n


def _kasuj(katalog: str) -> None:
    def onexc(f, p, e):
        os.chmod(p, 0o700)
        f(p)
    shutil.rmtree(katalog, onexc=onexc) if sys.version_info >= (3, 12) else shutil.rmtree(katalog, ignore_errors=True)


def uruchom(*kroki) -> None:
    """kroki: (nazwa, funkcja). Kod wyjścia 0 = wszystkie zielone."""
    start = time.time()
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    przed = stan_repo()
    lista = pliki()
    tmp = tempfile.mkdtemp(prefix="verify-")
    kopia = Path(tmp) / "repo"
    zle = []
    try:
        for p in lista:
            if POMIN.search(p):
                continue
            cel = kopia / p
            cel.parent.mkdir(parents=True, exist_ok=True)
            try:
                shutil.copy2(REPO / p, cel)
            except OSError:  # np. antywirus blokuje plik - sprawdzenie, które go potrzebuje, zgłosi brak
                print(f"UWAGA: nieczytelny plik, pominięty w kopii: {p}")
        straz = Path(tmp) / "straz"
        straz.mkdir()
        (straz / "sitecustomize.py").write_text(STRAZ, encoding="utf-8")
        for k in [k for k in os.environ if WRAZLIWE.search(k)]:
            del os.environ[k]
        os.environ.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1",
                          PYTHONPATH=os.pathsep.join([str(straz), str(kopia), str(kopia / "src")]))
        sys.dont_write_bytecode = True
        sys.path[:0] = [str(kopia), str(kopia / "src")]
        os.chdir(kopia)
        exec(STRAZ, {})
        time.sleep = lambda s: None  # pauzy grzecznościowe automatów nie mają sensu na atrapach
        for nazwa, f in (("składnia", lambda: print(f"{skladnia()} plików .py")), *kroki):
            t = time.time()
            try:
                f()
                print(f"[OK]   {nazwa} ({time.time() - t:.1f} s)")
            except BaseException as e:  # SystemExit z automatu to też porażka
                import traceback
                traceback.print_exc()
                print(f"[BŁĄD] {nazwa}: {type(e).__name__}: {e}")
                zle.append(nazwa)
    finally:
        os.chdir(REPO)
        _kasuj(tmp)
    if stan_repo() != przed:
        zle.append("repo zmienione przez sprawdzenie")
        print("[BŁĄD] sprawdzenie zmieniło pliki w repo")
    print(f"WYNIK verify: {'CZERWONY: ' + ', '.join(zle) if zle else 'ZIELONY'} ({time.time() - start:.1f} s)")
    sys.exit(1 if zle else 0)
