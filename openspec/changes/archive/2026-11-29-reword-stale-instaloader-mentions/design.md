# Design

## Context

See proposal.md. `impersonate-firefox-requests` (design D1, "Non-Goals") decided to keep the adapter module name, the `instaloader` backend value and the `instaloader_*` settings, because they are stored or configured and renaming them would need a migration for no gain. This change only makes the surrounding text agree with that.

## Goals / Non-Goals

**Goals:**
- Nothing outside archived history and the spike's measured record calls igft an instaloader tool.
- The offline test guards the library the adapter actually imports.

**Non-Goals:**
- Renaming the module, class, backend value, settings or session file name.
- Editing archived changes, or the measured blocks in `spike/findings.md`, which record what happened with instaloader at the time.

## Decisions

**D1. Keep the names, explain them once.** (Superseded by `rename-instaloader-names`, which renames them and removes the note.) The README gets one sentence next to the settings table: the `instaloader_` prefix and the `instaloader.session` file name are historical and kept so existing configs and session files keep working. Elsewhere text says "web adapter" or "the fetcher".

**D2. The offline test names `curl_cffi`.** `tests/test_cli_offline.py` fails if `curl_cffi` (or `igft.fetchers`) is in `sys.modules` after `list`, `first-seen` and `target list`. This keeps the structural property "offline commands never load the HTTP stack" that the original design relied on.

**D3. Old spikes keep their instaloader code and say how to run it.** `spike/instaloader_spike.py`, `end_of_list_probe.py` and `private_probe.py` still import instaloader and `requests`, which are no longer project dependencies. Their docstrings and the findings' "How to run" say to use `uv run --with instaloader==4.15.3`, as the instagrapi spike already does. They are throwaway scripts that produced the recorded findings, so they are not ported.

## Risks / Trade-offs

- **[Someone reads "instaloader" in a setting name and assumes the library is used]** Mitigation: the README sentence in D1.
