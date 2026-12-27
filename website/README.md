# rattle-gpu documentation

This Astro site reads its parent checkout during the build. The resulting `dist/` contains only static files, including local fonts and images. No compiler, proof checker, GPU, account or runtime API is required to serve it.

## Local development

Use Git, Node 24 and npm. Keep the parent checkout and its Git metadata available during development and builds. From the repository root run

```sh
cd website
npm ci
npm run dev
```

For a production preview run

```sh
npm run build
npm run preview -- --port 3000
```

For Cloudflare Pages keep the full checkout available, set the build root to `website`, use `npm run build` and publish `dist` at the origin root. For GitHub Pages the workflow builds with `npm run build -- --base /rattle-gpu` and uploads only `website/dist`. To test this build, run `npm run preview -- --base /rattle-gpu --port 4179` and then `SITE_ORIGIN=http://127.0.0.1:4179 BASE_PATH=/rattle-gpu npm run qa`.

## Checks

```sh
npm test
npm run lint
npm run check
npm run build
```

With the production preview on port 3000, run `npm run qa` from a second shell. Set `CHROMIUM` to the local browser executable if it differs from /usr/bin/chromium. Set `SHOTS` to a directory to capture full-page PNGs. Optionally set `PAGES=intro,compilation` to inspect a subset.

The tests exercise both thread schedules with and without a barrier, compare the two-pass implementation with direct 25-tap convolution, verify the proof’s rounding counterexample, check the stage recurrence through the largest grid, check reference hashes and exercise the rendered controls. The browser tests check page width, links, local assets, both themes, keyboard access and reduced-motion mode. They never run AnTT.

## Editorial workflow

1. Start with a merged revision. Review changes in CLAIMS, EVIDENCE and the roadmap first. Classify each statement by its scope, premises and status. Preserve negative results and the measurement protocol.
2. Add or edit a chapter in `src/data.ts` and at the same position in `src/source.ts`. Update group boundaries and numeric cross-references when inserting chapters. Routes, navigation and search use the page list. Section names supply fragment IDs.
3. For a finding with calculated values or direct cross-references, use the results list in `src/source.ts`. Plain records live in `src/data.ts`. The build reads committed source material from Git at HEAD via `src/snapshot.ts`. Commit changed research inputs before previewing them and restart the dev server after a revision change. GitHub references, article excerpts, search destinations and line numbers all use that commit. Evidence links open the record heading and claims prefer full statements over summary rows. E119 timings, E126 observations and E149 counts are read from their records. Check the surrounding interpretation whenever these change.
4. Only repository-controlled strings belong in the static HTML templates. Escape imported text and keep reader input out of raw HTML. Put calculations in `src/math.ts`, drawing in `src/figures.ts` and browser behavior in `src/client.ts`. Prefer small deterministic examples checked against the actual source. Distinguish a local calculation from a recorded proof.
5. Check the column order of TRUST and the ladder whenever those tables change. Review the function slices against the source and walkthrough, including the placement of each highlighted operation. Copy the two original scene PNGs and both mark SVGs from `docs/assets/` if updated. After manually reviewing each change, refresh the fingerprint file from this directory with `cut -c67- sources.sha256 | xargs sha256sum > sources.next && mv sources.next sources.sha256`. Add new tracked inputs to the list when adding examples.
6. Rebuild and inspect at a narrow phone width, tablet width and full desktop width. Check the original images, proof labels, chart units and small-screen legibility. The bundled scene images are recorded renders. The ray diagram is a separate 2D example. The 64 × 48 simulator observations are independent of the 320 × 240 CPU reference images.


### Rechecking the MIR excerpt

The fixture is the function portion of the text produced by the repository's MIR dumper for upstream 3237c1496. The display uses the five operation lines. It was generated from source with the compiler's mir step. This step does not check a proof. To compare it after upstream changes, activate the installed Rattle environment and run `bash refresh-mir.sh` from this directory. The script writes generated files under the repository's ignored out/ and reports a diff. Review all five operations, the register mapping and the source spans before replacing the fixture.

### Finding and extending sections

Each entry in `articles` is a heading and its rendered HTML. The search endpoint in `src/pages/search.json.ts` uses the same heading IDs as the article template. The browser fetches this index only on opening search. It includes claim and evidence identifiers, including historical records. A glossary entry is also a search result, with its destination chapter set in `src/data.ts`. Use the `term` helper to open a contextual definition, and test both the match and return to the article with Escape.

The entry-point figure uses 128 threads per block and one eight-byte return value. Its small grid deliberately caps the example at two blocks. The reduction figure uses a different scale and handles the full design bound with BigInt. Keep their separate assumptions visible when extending either diagram.
