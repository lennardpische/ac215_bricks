import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import Gallery from "./components/Gallery.jsx";
import Home from "./components/Home.jsx";
import "./styles.css";

// / is the home page, /gallery the gallery; the app is at /build. A share link (/?building=...) still opens the app.
const path = window.location.pathname.replace(/\/+$/, "") || "/";
const home = path === "/" && !new URLSearchParams(window.location.search).has("building");

createRoot(document.getElementById("root")).render(
  <StrictMode>
    {home ? <Home /> : path === "/gallery" ? <Gallery /> : <App />}
  </StrictMode>,
);
