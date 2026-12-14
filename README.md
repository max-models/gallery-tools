# gallery-tools

[![Tests](https://github.com/max-models/gallery-tools/actions/workflows/tests.yml/badge.svg)](https://github.com/max-models/gallery-tools/actions/workflows/tests.yml)
[![Docs](https://github.com/max-models/gallery-tools/actions/workflows/docs.yml/badge.svg)](https://max-models.github.io/gallery-tools/)

The tools that run a gallery of computational studies (`gallery-tools`), with the example
gallery used to test and document them.
A study is a standalone script with its result cached and a status box that says what it
verifies and what it does not; the site (Astro + Starlight, the max-models theme) is built from
the cached results, so CI never reruns a long simulation.

A gallery is a repository of public studies, edited directly: to publish a study, add it in a
pull request, once it meets the rules (a novel result needs its preprint, private codes only in
examples and verifications, no helper modules). Private work stays in a separate studies
repository and is copied over when it is ready.

Documentation: <https://max-models.github.io/gallery-tools/>

## Commands

```bash
uv sync --extra dev
uv run gallery check                        # study.yml of every study, and the publication rules
uv run gallery build                        # the Studies pages, cache first
uv run gallery build --cached-only          # as in CI: never run a simulation
uv run pytest                               # the tools' tests and every study's smoke preset
make docs-dev                               # the site at http://localhost:4321/gallery-tools/
```

## Layout

| Path | What |
|---|---|
| `src/gallery_tools/` | the tools: `gallery check`, `build`, `list`, and the shared study tests |
| `studies/01_exponential_decay/` | the example study: `study.py`, `study.yml`, `results/` |
| `studies/02_leapfrog_energy/` | a study in another language: a C program, run and plotted by `study.py` |
| `gallery.yml` | the gallery: site, recorded codes, private codes, extra fields |
| `docs/` | the site; the Studies pages are generated |

Starting a gallery, adding a study and publishing are described in the
[guides](https://max-models.github.io/gallery-tools/guides/new-gallery/).
