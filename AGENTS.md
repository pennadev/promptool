# Repository Guidelines

## Project Structure & Module Organization
- `main.py`: App entrypoint (PySide6).
- `app_controller.py`: Wires UI, services, and controllers.
- `controllers/`: UI logic (history, tree, prompts, patching).
- `services/`: Non-UI logic (directory scan, file IO, patches, state, prompt assembly).
- `ui/`: Widgets, dialogs, and styles (`theme.qss`).
- `constants.py`: Defaults (ignore patterns, token limits, settings path).
- `requirements.txt`: Runtime deps (PySide6, pyperclip, diff-match-patch).

## Build, Test, and Development Commands
- Create venv: `python -m venv venv && source venv/bin/activate`
- Install deps: `pip install -r requirements.txt`
- Run app: `python main.py`
- Type check (optional): `pyright` or `npx pyright` (config in `tool.pyright`).

## Coding Style & Naming Conventions
- Python 3.11, PEP 8, 4-space indentation, use type hints.
- Names: modules/files `snake_case.py`, classes `PascalCase`, functions/vars `snake_case`.
- Docstrings: triple-double quotes with a one-line summary.
- UI code in `ui/`; business logic in `services/`; glue in controllers.

## Testing Guidelines
- No formal tests yet. Prefer service/controller unit tests first.
- Suggested layout: `tests/services/test_*.py`, `tests/controllers/test_*.py`.
- Framework: `pytest` (add to dev deps) and run with `pytest -q`.
- Manual QA: `python main.py`, open a project, verify tree filtering, token counts, history, and patch apply.

## Commit & Pull Request Guidelines
- Commits: imperative mood, concise summary (≤72 chars), include scope when helpful.
  Example: `feat(tree): add extension filter to proxy model`.
- PRs: clear description, linked issue, reproduction/run steps, and screenshots/gifs for UI changes.
- Keep changes focused; note any migrations or setting changes (e.g., `DEFAULT_IGNORE_DIRS`).

## Security & Configuration Tips
- Never commit `venv/`, caches, or secrets; `.gitignore` already covers common folders.
- Patches write inside the chosen project root; review diffs in the Apply Patch dialog before applying.
- Respect ignore patterns in `constants.py` to avoid scanning large/vendor dirs.
