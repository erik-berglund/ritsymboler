# Ritsymboler

Ett spel för mobilen där du lär dig ritsymboler för inomhusinstallation: 80 symboler i 9 avsnitt,
med svenska och finska namn.

- **Studiekort**: vänd korten och se namn, finskt namn och förklaring. Svep för nästa.
- **Vad är det?**: se symbolen, välj namnet bland fyra.
- **Hitta symbolen**: se namnet, välj rätt symbol bland fyra.
- **På finska**: se symbolen, välj det finska namnet.

Varje omgång går igenom alla symboler i avsnittet en gång och räknar missarna. Efteråt kan du öva bara
på dem du missade. Svarar du rätt tre gånger i rad på en symbol får den ★★★. Du får XP, nivåer och en
daglig svit. Framstegen sparas i webbläsaren på din egen enhet.

## Spela

Spelet är två statiska filer, `index.html` och `symbols.js`, utan server och utan beroenden.

- **På mobilen**: lägg mappen på valfri webbplats (till exempel GitHub Pages) och öppna adressen.
  Välj *Lägg till på hemskärmen* så startar det som en app.
- **På datorn**: öppna `index.html` direkt i webbläsaren.

## Symbolerna

`symbols.js` är genererad från kompendiet *Ritsymboler inomhusinstallation – kompendium* (PDF).
Ritningarna i PDF:en är vektorgrafik och kopieras som SVG med sin ursprungliga form. Om kompendiet ändras:

```bash
python3 -m venv .venv && .venv/bin/pip install pymupdf
.venv/bin/python tools/extract_symbols.py "Ritsymboler inomhusinstallation - kompendium.pdf"
```
