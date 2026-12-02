import React from "react";
import ReactDOM from "react-dom/client";

import App from "./App";
import ErrorBoundary from "./components/ErrorBoundary";
import { initDisplay } from "./displayTheme";
import "./index.css";

initDisplay();

const root = document.getElementById("root")!;

// A <meta> policy cannot forbid framing, so refuse it here.
if (window.self !== window.top) {
  root.textContent = "Almanac does not run inside another site's frame.";
} else {
  ReactDOM.createRoot(root).render(
    <React.StrictMode>
      <ErrorBoundary>
        <App />
      </ErrorBoundary>
    </React.StrictMode>
  );
}
