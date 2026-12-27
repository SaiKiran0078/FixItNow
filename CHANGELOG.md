# Changelog

## Latest update (2026-12-26)

### Added
- "How it works" page with steps for customers and professionals, and common questions.
- Guided "List your service" page with live preview and saved draft.
- Site footer and show/hide password control.
- Response compression, long-term caching of build files, `Permissions-Policy` and HSTS over HTTPS.
- Dependabot configuration.

### Changed
- New visual design in light and dark themes, with self-hosted fonts.
- Pages other than Home load on demand.
- Newer React, React Leaflet and Vite; newer Python, Node.js and GitHub Actions in Docker and CI.
- Docker installs the frontend from the lockfile with `npm ci`.
- README rewritten with real screenshots.

### Fixed
- Several icons rendered as blank shapes.
- Demo credentials were shown on the production login page.
- Docker builds could copy a local `node_modules` into the image and fail; `.dockerignore` now sits at the project root.
- Removed a duplicated test, a route stand-in test that never ran and a second copy of the browser-testing guide.
