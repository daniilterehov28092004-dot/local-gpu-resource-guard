"""Allow ``python -m gpu_guard`` when using the project-local interpreter."""

from .cli import main

raise SystemExit(main())
