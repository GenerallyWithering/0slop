import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";
import { showLook } from "../lib/look";
import "../styles/theme.css";
import { App } from "./App";

showLook();
const place = document.getElementById("root");
if (!place) throw new Error("index.html has no root element");
createRoot(place).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>,
);
