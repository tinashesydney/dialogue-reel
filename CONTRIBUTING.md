# Contributing

Thanks for your interest. This is a small project maintained by one person, so please be patient with replies.

- **Bugs and ideas:** open an issue. Include the command you ran, the output and your Python, FFmpeg and operating system versions. A short script that shows the problem helps a lot.
- **Pull requests:** keep them small and focused. Add or update tests in `tests/` and make sure `pytest` passes.
- **Tests must not use the internet.** Use `--voices offline` or the `synthesise(..., backend='offline')` function, as the existing tests do. A test fixture blocks edge-tts so nothing slips through.
- **Never commit keys, tokens, `.env` files or real media.** The example makes its own pictures and music from code. Check `git diff --staged` before you commit.

Set up for development:

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -e ".[test]"
    pytest

FFmpeg needs to be installed for the end-to-end tests; without it they are skipped.

By contributing you agree that your work is released under the MIT licence in `LICENSE`.
