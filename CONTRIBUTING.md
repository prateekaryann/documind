# Contributing to DocuMind

Thanks for your interest. This is a personal reference project but PRs and issues are welcome.

## Ground rules

- **Open an issue first** for anything non-trivial (new feature, architectural change). It saves everyone time.
- **Small, focused PRs.** One logical change per PR.
- **Tests for new behavior.** If you add a route, add a test. If you add a service method, add a test.
- **Keep the diff reviewable.** Unrelated formatting / refactors in their own PR, please.

## Dev setup

```bash
git clone https://github.com/prateekaryann/documind.git
cd documind
cp .env.example .env

# One-command local environment
docker compose up -d

# Install dependencies (uv handles everything)
uv sync --all-extras --dev

# Run migrations
uv run alembic upgrade head
```

## Running quality gates locally

These are the exact commands CI runs. Run them before pushing.

```bash
uv run ruff check .            # lint
uv run ruff format --check .   # format check
uv run mypy src                # typecheck
uv run pytest -q               # tests
```

If a check fails locally, fix it locally. Don't rely on CI to tell you.

## Commit messages

- Imperative mood: "Add streaming endpoint", not "Added" or "Adding"
- Scope the subject line under 72 chars
- Explain the *why* in the body if it's not obvious

## Reporting bugs

Open an issue with:

1. What you were trying to do
2. What you expected to happen
3. What actually happened (logs, stack traces, request/response)
4. Minimal reproduction steps

## License

By contributing, you agree your contributions will be licensed under the same MIT License that covers the project.
