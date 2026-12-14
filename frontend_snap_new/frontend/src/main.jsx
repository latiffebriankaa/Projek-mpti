import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App.jsx";
import { AuthProvider } from "./auth.jsx";
import { KioskProvider } from "./kiosk.jsx";
import { ToastProvider } from "./components/Toast.jsx";
import "@fontsource/poppins/latin-400.css";
import "@fontsource/poppins/latin-500.css";
import "@fontsource/poppins/latin-600.css";
import "@fontsource/poppins/latin-700.css";
import "./styles.css";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <KioskProvider>
          <ToastProvider>
            <App />
          </ToastProvider>
        </KioskProvider>
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>
);
