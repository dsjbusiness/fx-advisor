# fx-advisor - sygnały walutowe i raport mailowy.

Workflow z harmonogramem bierze kod z `main`: scalenie = nowy kod od następnego przebiegu.

## Weryfikacja
- Przed commitem użyj skilla `verify` (zakres według diffu).
- Sprawdzenie nie przechodzi po 3 rundach naprawy: nie przerywasz pracy i nie pytasz właściciela. Decydujesz sam: zmieniasz podejście, odkładasz drobną usterkę o małym wpływie do listy `DO-POPRAWY-POZNIEJ.md` (poza repo) albo pomijasz sprawdzenie, jeśli jest nietrafione, i jedziesz dalej. W raporcie jedna linijka: co i dlaczego.
- Jedyny bezpiecznik: zmiana dotykająca płatności, sald lub wypłat z czerwonym testem nie idzie na produkcję. Resztę zadania kończysz i wdrażasz normalnie, a w raporcie piszesz prostym językiem, co zostało wstrzymane.
- Każdy commit ma linijkę `Sprawdzone: testy / verify / visual-check / property / brak` (wpisujesz tylko to, co naprawdę przeszło).
- Niestabilny test: bez opóźnień i ponowień. Naprawiasz przyczynę albo usuwasz test i zapisujesz dlaczego.
