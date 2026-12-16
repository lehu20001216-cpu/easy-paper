"""Allow running `python -m easy_paper <subcommand>`."""

from easy_paper.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
