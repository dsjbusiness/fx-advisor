"""Testy repo + cały raport na danych syntetycznych (--demo --no-email)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from _baza import *


def raport():
    mod = importuj("main.py", "main")
    kod = mod.main(["--demo", "--no-email", "--out", "r.html"])
    assert kod in (0, None), kod
    html = Path("r.html").read_text(encoding="utf-8")
    assert len(html) > 3000 and "EUR" in html and "PLN" in html, len(html)


def decyzja_o_mailu():
    # bez RESEND_API_KEY nic nie może wyjść
    import data_layer, notify
    notify.urlopen = lambda *a, **k: (_ for _ in ()).throw(AssertionError("próba wysyłki bez klucza"))
    main = sys.modules["main"]
    analiza = main.run_analysis(demo=True)
    notify.send_email(analiza, "<p>x</p>")


uruchom(("testy", lambda: testy("-m", "unittest", "discover", "-s", "tests")),
        ("raport demo", raport), ("mail bez klucza", decyzja_o_mailu))
