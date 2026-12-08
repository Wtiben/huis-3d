---
name: model
description: Find a ready-made 3D model on Sketchfab or BlenderKit (tap, sink, cooker hood, sofa, rug, TV, lamp, ...), download it into assets/ and place it in the house model. Use when the user types /model, asks for a better or realistic model of an object, or wants to add furniture or appliances to the plan or a design.
---

# Models from Sketchfab and BlenderKit

Tool: `node tools/models.mjs` (keys `SKETCHFAB_TOKEN` and `BLENDERKIT_API_KEY` are user environment variables;
the tool reads them itself). Any license is fine: this is a personal demo, no credits needed.

1. **Search** both sources at once, in English, with previews:
   `node tools/models.mjs search "kitchen faucet" --limit 8 --thumbs <scratchpad>/m-<thing>`
   `--source sf|bk` limits to one; BlenderKit returns free models only (`--paid` shows the rest, but those
   need a plan to download). Prefer models under ~50k faces: phones have to draw them.
2. **Show options.** Look at the previews, drop the wrong ones (whole kitchens, cartoons, junk), and show the
   user the best 3 to 6 as a numbered contact sheet with faces, source and link. Let the user pick.
3. **Add** the pick: `node tools/models.mjs add <ref> <asset-id>` with the ref from the search (`sf:…` or
   `bk:…`) and a short id (a-z0-9-, e.g. `kraan-boog`). It writes `assets/models/<id>.glb` and records the source
   in `assets/models.json`.
4. **Place** it: add to `inrichting.assets` of a design (`ontwerpen/<id>.json`; `basis.json` is the current
   situation). A design that `extends` another and sets `assets` replaces that whole list, so copy the entries
   it should keep:
   ```json
   { "asset": "kraan-boog", "at": [432, 855, 90], "facing": "-x", "size": { "h": 38 },
     "anchor": "bottom", "rotate": 90, "hide": ["kraan voet", "kraan uitloop"] }
   ```
   `at` is plan cm (x east, y towards the garden, z height of the anchor); `facing` is where the model's front
   looks; `size` scales uniformly to w/d/h in cm; `anchor` is `bottom`, `top` (sinks in a counter), `back` or `back-bottom` (wall mounted);
   `stretch: true` scales w/d/h independently; `rotate` adds degrees when the model's front is not its +Z; `hide` removes the simple objects it replaces
   (names from `build_model.py`).
5. **Check**: rebuild (the dev server does it by itself) and look at it close up with a `#cam=` screenshot from
   a plain `node serve.mjs` (headless screenshots hang on the dev server's live-reload connection); fix
   `facing`/`rotate`/`size` until it sits right. Report what was added.

Don't commit or deploy; that is `/deploy`.
