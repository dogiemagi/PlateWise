import React from "react";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import { reportError } from "./api.js";
import ErrorBoundary from "./components/ErrorBoundary.jsx";
import { applyLook, getLook } from "./theme.js";
import "./styles.css";

applyLook(getLook()); // before first paint, so there's no flash of the wrong theme

window.addEventListener("error", (e) => reportError(e.message, e.error?.stack));
window.addEventListener("unhandledrejection", (e) => reportError(e.reason?.message || "unhandled rejection", e.reason?.stack));

createRoot(document.getElementById("root")).render(
  <ErrorBoundary>
    <App />
  </ErrorBoundary>,
);
