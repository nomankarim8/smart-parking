# Docker Security

- Docker secrets are injected at runtime through environment variables or Compose variables.
- Do not place real secrets in `.env`, build arguments, Dockerfile instructions, or image layers.
- `.dockerignore` excludes `.env*`, virtual environments, uploads, backups, logs, caches, Git metadata, and model files.
- The backend Dockerfile runs as a dedicated non-root user.
- Docker runtime validation could not be performed because the Docker CLI is unavailable in this environment.
