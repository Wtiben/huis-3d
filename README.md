# Benedenverdieping in 3D

Een 3D-model van een benedenverdieping, met een dashboard om verschillende ontwerpen (bijvoorbeeld keukenideeën)
naast elkaar te bekijken. De site is statisch en draait op GitHub Pages.

## Opbouw

| Pad | Wat |
|---|---|
| `plattegrond/plattegrond.json` | Het huis, gedeeld door alle ontwerpen: wanden, openingen, ruimtes, trap, radiatoren (cm). |
| `ontwerpen/*.json` | Eén bestand per ontwerp: de inrichting (keuken, tegels, modellen), zie `ontwerpen/README.md`. |
| `plattegrond/inrichting.py` | Bouwt de inrichting van een ontwerp (keuken als data, tegels, modellen). |
| `assets/` | Gedownloade modellen (`tools/models.mjs`, skill `/model`). |
| `plattegrond/build_model.py` | Bouwt het model in Blender (met `blender_import.py` en `detail.py`) en exporteert `.glb`. |
| `plattegrond/viewer.template.html` | De three.js-viewer: deuren openen, rondlopen, zon, plafond en lampen. |
| `web/index.html` | Het dashboard. |
| `build-site.mjs` | Bouwt `site/`: het huis één keer, per ontwerp de inrichting en een thumbnail, plus de plattegrond. |
| `dev.mjs` | Dev-server met live reload op http://localhost:5173 (`npm run dev`). |
| `serve.mjs` | Bekijk `site/` lokaal op http://localhost:8080, zonder bouwen of herladen. |
| `deploy.mjs` | Bouwt en zet `site/` op de `gh-pages`-branch. |

## Gebruik

```
npm run dev                # lokaal werken: bouwt bij elke wijziging opnieuw en herlaadt de browser
node build-site.mjs        # ontwerpen bouwen (ongewijzigde worden overgeslagen; --force bouwt alles)
node serve.mjs             # de gebouwde site lokaal bekijken
node deploy.mjs            # publiceren naar GitHub Pages (of /deploy in Claude Code)
```

`npm run dev` let op `web/`, `ontwerpen/` en `plattegrond/`: een wijziging aan een pagina herlaadt direct, een
wijziging aan een ontwerp of de plattegrond bouwt het model opnieuw (zonder thumbnail) en herlaadt dan. De camera
blijft na het herladen staan waar hij stond.

Nodig: Node 18+, Blender (env `BLENDER` of de nieuwste in Program Files) en Microsoft Edge voor de thumbnails.

Los bestand zonder server: `blender -b --factory-startup --python plattegrond/build_model.py` en daarna
`node plattegrond/make-viewer.mjs` geven `plattegrond/huis.html` met het model erin.
