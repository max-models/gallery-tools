---
title: Publishing studies
description: Adding a study to a gallery and the rules a published study follows.
---

A gallery is a public repository of studies. To publish a study, add its folder to
`studies/<nn>_<name>/` of the gallery repository, directly, in a pull request into `devel`.
Keep private work in a separate studies repository; copy the study over when it is ready.

## What may be published

`gallery check` and the tests enforce the rules of a published study:

- a `result` (a novel result a paper will use) needs its `preprint`; verification, method,
  example and benchmark studies may go at once;
- it uses none of the `private_codes` of `gallery.yml`, unless it is an `example` or a
  `verification`: the public repository cannot install a private code, so it is left out of
  the install line, the page shows the cached result and the CI skips the study's smoke run;
- it imports no helper module of the repository, since only its own folder is part of the
  study;
- it is not a stub.

Files that should stay private simply stay out of the gallery repository.

## Steps

1. Add the study folder with `study.py`, `study.yml` and its cached `results/`.
2. In the gallery repository, run `uv sync --extra dev`, `uv run gallery check`, and
   `uv run gallery build <stem> --rerun <stem>` to fill the cache and check the page.
3. Commit the study and its cached result, and open a pull request into `devel`.

The checks run the studies' smoke presets and build the site from the cached results. Once
they pass and the pull request is merged, the site deploys from `devel`.

Codes that are built from source need system packages in the Tests and Docs workflows: add the
`apt-get install` step of `tests.yml` and `apt-packages` of `docs.yml`, as in this repository's
workflows.
