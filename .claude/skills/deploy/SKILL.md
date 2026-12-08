---
name: deploy
description: Commit and push the pending changes in this repo and publish the site to GitHub Pages (https://wtiben.github.io/huis-3d/). Use when the user types /deploy or asks to publish, deploy or put the changes online. DO NOT USE on your own after making changes; publishing happens in bulk, only on request.
---

# Deploy

Run from the repo root (`C:\Projects\huis-mama`).

1. **Commit.** `git status`; if there are changes, stage them (`git add -A`; photos, `site/` and build output
   are gitignored) and commit with a short Dutch message that sums up what changed since the last commit.
   Nothing to commit is fine: go on.
2. **Push.** `git push` (the repo's credential helper pins the account Wtiben; don't switch `gh` accounts).
3. **Build and publish.** `node deploy.mjs` (builds changed designs with Blender and Edge, then force-pushes
   `site/` as one commit to `gh-pages`). Takes up to a few minutes when a model has to be rebuilt; run it with a
   long timeout.
4. **Check.** Wait until the Pages build is done, then confirm the site answers:
   ```
   GH_TOKEN=$(gh auth token -u Wtiben) gh api repos/Wtiben/huis-3d/pages/builds/latest --jq .status   # until "built"
   curl -s -o /dev/null -w "%{http_code}\n" https://wtiben.github.io/huis-3d/
   ```
5. **Report** in one or two lines: the commit, which designs were rebuilt, and the link.

If a step fails, stop there and report the error; don't retry with `--force` or other workarounds.
