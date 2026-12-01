# northwaves-site

Förbeställningssida för NorthWaves ADHD Edition. En enda statisk sida, inga beroenden.

- `index.html` – sidan. Produkter, priser och betallänkar ändras i `CONFIG` överst i skriptet.
- `img/` – produktbilder (utklippta ur `mockup.jpg`).
- `MASTERPROMPT.md` – prompt för att driva märket med en AI-assistent.

Beställningar går via Instagram-DM: sidan bygger ordertexten, kunden klistrar in den.
Sätt `buyUrl` på en produkt för att byta till en "Köp nu"-knapp med betallänk.
