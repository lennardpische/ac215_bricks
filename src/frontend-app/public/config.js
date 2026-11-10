// Runtime configuration, loaded before the app. This default is for `npm run dev` on a laptop. In the container,
// docker-entrypoint.sh rewrites this file from $API_BASE_URL at startup, so one image serves any API address
// (localhost in compose, the API's Cloud Run URL in the cloud) without a rebuild.
window.BRICKEDUP_CONFIG = {
  apiBaseUrl: "http://localhost:8000",
};
