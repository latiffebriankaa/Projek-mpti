import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App.jsx";
import { AuthProvider } from "./auth.jsx";
import { KioskProvider } from "./kiosk.jsx";
import "./styles.css";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <KioskProvider>
          <App />
        </KioskProvider>
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>
);
