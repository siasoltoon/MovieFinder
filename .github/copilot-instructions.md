# Instructions for AI contributors

- Before changing code, read `PROJECT_STATUS.md`, `README.md`, and `CHANGELOG.md`.
- Treat `PROJECT_STATUS.md` as the current project handoff document; update it after each meaningful milestone.
- Verify repository state and GitHub Actions results; never claim an unrun test passed.
- Keep the application lightweight for low-memory Windows laptops.
- Add source integrations as isolated adapters with timeouts, error isolation, normalization, and tests.
- Never commit secrets, API keys, tokens, or local environment files.
- Do not bypass authentication, subscriptions, DRM, paywalls, geographic restrictions, or other access controls.
