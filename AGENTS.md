# Repository Guidelines

## Project Structure & Module Organization
The repository is intentionally small: `du_recursive.py` in the root implements the entire CLI. Keep future modules under `src/` (for production code), `tests/` (for pytest suites), and `examples/` (for sample reports) so newcomers can find assets quickly. Console entry points should live in `src/cli/` and import core logic rather than duplicating filesystem traversal code.

## Build, Test, and Development Commands
- `python3 du_recursive.py --help` shows supported flags and is the fastest sanity check after edits.
- `python3 -m compileall du_recursive.py` verifies the file still compiles on baseline CPython.
- `pytest -q` (once a `tests/` tree exists) runs the unit suite; combine with `pytest -q --maxfail=1` for pre-push smoke checks.
- `python3 -m coverage run -m pytest && python3 -m coverage html` keeps coverage data current.

## Coding Style & Naming Conventions
Follow PEP 8 with 4-space indentation, 100-character soft limits, and snake_case names for functions, variables, and files. Keep public helpers type-annotated (see `collect_children` and `build_bar`) and prefer pathlib over raw `os.path` for new work. User-facing text is currently Spanish; match that language unless a flag introduces localization. Docstrings should be short imperative sentences and placed on every public function.

## Testing Guidelines
Use pytest; mirror the module name with `tests/test_du_recursive.py` and name tests `test_<behavior>`. Mock large directory trees with `tmp_path` fixtures instead of touching the real filesystem. Aim for ≥90% branch coverage on traversal utilities, and add regression tests whenever you touch edge cases such as symlinks, permission errors, or human-readable formatting.

## Commit & Pull Request Guidelines
There is no existing Git history here, so default to Conventional Commits (`feat:`, `fix:`, `refactor:`) written in the imperative mood and scoped when helpful (e.g., `feat(cli): add --dirs-only`). Every pull request should include: a concise description of the change, reproduction or verification steps (commands above), screenshots or snippets for new output, and references to any tracked issue. Small, reviewable PRs are favored over sweeping refactors.

## Security & Configuration Tips
The tool skips symlinks and warns on permission errors; keep it that way to avoid unexpected traversal of sensitive mounts. When adding new flags, guard against following user-provided paths out of the repo root, and always sanitize output intended for logs or terminals with limited encoding support.
