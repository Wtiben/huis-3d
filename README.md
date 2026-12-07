# Benedenverdieping in 3D

Een 3D-model van een benedenverdieping, met een dashboard om verschillende ontwerpen (bijvoorbeeld keukenideeën)
naast elkaar te bekijken. De site is statisch en draait op GitHub Pages.

## Opbouw

| Pad | Wat |
|---|---|
| `plattegrond/plattegrond.json` | De basis: wanden, openingen, ruimtes, vaste elementen, trap (cm). |
| `ontwerpen/*.json` | Eén bestand per ontwerp: naam, beschrijving en een `patch` op de basis. |
| `plattegrond/build_model.py` | Bouwt het model in Blender (met `blender_import.py` en `detail.py`) en exporteert `.glb`. |
| `plattegrond/viewer.template.html` | De three.js-viewer: deuren openen, rondlopen, zon, plafond en lampen. |
| `web/index.html` | Het dashboard. |
| `build-site.mjs` | Bouwt `site/`: per ontwerp model, plattegrond (SVG) en thumbnail. |
| `serve.mjs` | Bekijk `site/` lokaal op http://localhost:8080. |
| `deploy.mjs` | Bouwt en zet `site/` op de `gh-pages`-branch. |

## Gebruik

```
node build-site.mjs        # ontwerpen bouwen (ongewijzigde worden overgeslagen; --force bouwt alles)
node serve.mjs             # lokaal bekijken
node deploy.mjs            # publiceren naar GitHub Pages
```

Nodig: Node 18+, Blender (env `BLENDER` of de nieuwste in Program Files) en Microsoft Edge voor de thumbnails.

Los bestand zonder server: `blender -b --factory-startup --python plattegrond/build_model.py` en daarna
`node plattegrond/make-viewer.mjs` geven `plattegrond/huis.html` met het model erin.
