# Ontwerpen

Het huis zelf (muren, deuren, ramen, trap, radiatoren, vloeren, cv-ketel, koof) staat in
`plattegrond/plattegrond.json` en is voor alle ontwerpen hetzelfde. Een ontwerp hier beschrijft alleen de
**inrichting**: keuken, tegels en losse modellen. De bestandsnaam is de id (`basis.json` -> `viewer.html?d=basis`).

```json
{
  "name": "Keuken greeploos",
  "description": "Korte uitleg voor op de kaart.",
  "order": 10,
  "extends": "basis",
  "inrichting": {
    "keuken": { "kleuren": { "front": "#e9e4da", "kast": "#e9e4da" }, "greep": "geen" },
    "tegels": [ { "rect": [439, 710, 440, 935], "hoogte": [90, 150], "kleur": "#9fb8a8" } ]
  }
}
```

`thumb`: `{ "cam": [x, y, z, tx, ty, tz] }` (meters, three.js-assen) zet de camera van de thumbnail, en de
beginstand van de viewer, op het onderwerp van het ontwerp, bijvoorbeeld de keuken; zonder `thumb` is het het overzicht van de hele verdieping.

`extends` neemt de inrichting van een ander ontwerp over; wat hier staat gaat eroverheen (objecten worden samengevoegd,
een lijst zoals `tegels`, `onderkasten` of `assets` vervangt de hele lijst). Zonder `extends` begin je leeg.

## inrichting

- `keuken`
  - `langs`: `{ "x": 440, "y": 770, "richting": "+y", "kijkt": "-x" }`: begin van de keuken op de muur, de richting
    waarin hij doorloopt en de kant waar de fronten naar kijken.
  - `onderkasten`: lijst van `{ "breedte": 60, "indeling": "lade+deur" | "deur" | "laden" }`, in volgorde.
  - `bovenkasten`: lijst van `{ "van": 0, "breedte": 60 }` (`van` = cm vanaf het begin; optioneel `hoogte: [150, 215]`, `diepte`).
  - `kleuren`: `kast`, `front`, `werkblad`, `plint` (hex).
  - `greep`: `"staaf"` of `"geen"`.
  - `werkblad`: `dikte`, `overstek`, `diepte` (cm).
  - `spoelbak`: `{ "midden": 85, "gat": [38, 36] }`: uitsparing in het werkblad (cm vanaf het begin; breedte x diepte).
- `tegels`: lijst van `{ "rect": [x0, y0, x1, y1], "hoogte": [0, 150], "kleur": "#ffffff", "patroon": "vierkant" }`;
  `patroon`: `vierkant` (15 x 15 cm), `metro` (30 x 7,5 cm, halfsteens) of `staand` (7,5 x 30 cm, gestapeld).
- `assets`: losse modellen uit `assets/models/`, zie de skill `/model`.

Maten in cm, in plattegrondcoordinaten (x naar het oosten, y naar de tuin). Bekijken: `npm run dev` of `/dev`.
