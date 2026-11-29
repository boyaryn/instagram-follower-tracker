# Tasks

## 1. Offline test guards the real library (D2)

- [x] 1.1 In `tests/test_cli_offline.py` replace `instaloader` with `curl_cffi` in the module-name check and its test text; verify the test passes, and that it fails when a throwaway `import curl_cffi` is added to the top of `src/igft/cli/__init__.py` (then remove it).

## 2. Reword the stale mentions (D1)

- [x] 2.1 Reword the settings table rows in `README.md`, add the one-sentence note about the historical `instaloader` names, and reword the docstrings and comments in `src/igft/sessionfile.py`, `src/igft/fetchers/__init__.py`, `src/igft/cli/fetcher.py` and `tests/conftest.py`, and the tech stack line of `openspec/config.yaml`; verify `grep -rn -i instaloader README.md src tests openspec/config.yaml` lists only identifiers (settings, file name, backend value, module and class names) and the note, and `uv run pytest` passes.

## 3. Spike instructions (D3)

- [x] 3.1 Add the `uv run --with instaloader==4.15.3` instruction to the docstrings of `spike/instaloader_spike.py`, `spike/end_of_list_probe.py` and `spike/private_probe.py`, and to "How to run" in `spike/findings.md`; verify each script's `--help` works with `uv run --with instaloader==4.15.3 python spike/<script>.py --help`.

## 4. Check

- [x] 4.1 Run `openspec validate reword-stale-instaloader-mentions --strict` and `uv run pytest`; verify both pass.
