import React from "react";
import ReactDOM from "react-dom/client";

import App from "./App";
import { initDisplay } from "./displayTheme";
import "./index.css";

initDisplay();

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
