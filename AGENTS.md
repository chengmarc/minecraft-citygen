# Agent notes

## Release status

- **`2.1.1` is unreleased.** `version` in `pyproject.toml` is bumped, but there is no `v2.1.1` tag, GitHub release
  or Microsoft Store submission yet; `v2.1.0` is the version people have. What it will hold is under `[Unreleased]`
  in `docs/CHANGELOG.md`.
- When `2.1.1` is released ([docs/RELEASING.md](docs/RELEASING.md)), date its CHANGELOG section, add
  `docs/release-notes/RELEASE_NOTES_2.1.1.md`, and update or remove this note so the next agent doesn't carry stale
  status forward.
- The landing page (citygen.chengmarc.com) is not part of a release: Workers Builds deploys `src/` on every push to
  main.
