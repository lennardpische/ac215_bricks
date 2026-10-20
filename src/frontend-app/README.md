# Frontend App

Empty on purpose for Milestones 2 and 3. The web page is a static page served by `api-service`
(`src/api-service/api_service/static/`): one HTML file and a few ES modules, with no build step and no second
container. The reasons are in [src/api-service/WALKTHROUGH.md](../api-service/WALKTHROUGH.md).

This folder is kept for a separate JavaScript app (e.g. React, with its own `package.json`, `Dockerfile` and
`tests/`) once the UI outgrows one page, planned for Milestone 4.
