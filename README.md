# Ideas

[Open the catalogue](https://vorgossos.github.io/ideas/)

A personal collection of essays, visualisations, slide decks and experiments for the web. Each piece lives at its own permanent address and can use its own design.

## Publish a page

From this checkout, give the importer a UTF-8 HTML file or a static folder with an `index.html`. It follows local references and writes a new top-level folder. It leaves the input alone.

```sh
python scripts/publish.py path/to/deck.html --slug ai-economics --title "The Economics of AI" --description "An interactive exploration of AI economics."
python scripts/check.py ai-economics
```

Review the files and the generated `preview.png`. Commit just the intended changes and push to `main`. GitHub Pages serves the repository root with `.nojekyll`. There is no build step. Once the deployment succeeds, run `python scripts/check.py ai-economics --live` and share the verified address.

| Option | Purpose |
|---|---|
| `--dry-run` | See which files would be copied before running the page. |
| `--include data/series.json` | Copy a dynamically selected file. Repeat for more files. |
| `--preview cover.png` | Supply your own 1200 × 630 PNG instead of a browser screenshot. |
| `--feature` | Add the page to the homepage. Optionally add `--category Essay`, `--thumbnail` or `--date YYYY-MM-DD`. |
| `--update` | Replace the complete contents of a clean, existing artefact at the same address. Retains listing status by default. |
| `--unlist` | On update, drop the catalogue entry and keep the public URL. |

Publishing and listing are separate. **Everything here is public**, including unlisted work, repository history and supporting files. The homepage reads only [catalogue.json](catalogue.json). To change visibility on the homepage alone, edit just that file.

The tools use Python 3.10+ and its standard library. Automatic screenshots use an installed Chrome, Chromium or Edge. The optional `--browser` checks also use Python Playwright. The published site needs none of these tools.

See [AGENTS.md](AGENTS.md) for the full workflow, mobile checks, previews, updates and removals. [templates/blank.html](templates/blank.html) is a starting point for new work.
