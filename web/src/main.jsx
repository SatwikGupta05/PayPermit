import "./fonts.css";
import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import PayPermitLanding from "./PayPermitLanding.jsx";
import App from "./App.jsx";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<PayPermitLanding />} />
        <Route path="/app" element={<App />} />
        <Route path="*" element={<PayPermitLanding />} />
      </Routes>
    </BrowserRouter>
  </React.StrictMode>,
);
