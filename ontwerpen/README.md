# Ontwerpen

Elk `.json`-bestand hier is één ontwerp op het dashboard. De bestandsnaam is de id (`basis.json` -> `viewer.html?d=basis`).

```json
{
  "name": "Keuken greeploos",
  "description": "Korte uitleg voor op de kaart.",
  "order": 10,
  "patch": { }
}
```

`patch` wordt over `plattegrond/plattegrond.json` heen gelegd: objecten worden samengevoegd, een lijst (`walls`,
`rooms`, `fixtures`, ...) vervangt de hele lijst. Een lege `patch` is de basis zoals hij is.

Bouwen en bekijken: `node build-site.mjs` en dan `node serve.mjs` (http://localhost:8080).
