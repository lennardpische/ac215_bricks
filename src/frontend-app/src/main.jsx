import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import Home from "./components/Home.jsx";
import "./styles.css";

// / is the home page; the app is at /build. A share link (/?building=...) still opens the app.
const home = window.location.pathname === "/" && !new URLSearchParams(window.location.search).has("building");

createRoot(document.getElementById("root")).render(
  <StrictMode>
    {home ? <Home /> : <App />}
  </StrictMode>,
);
