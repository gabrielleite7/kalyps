import "@fontsource/inter/400.css";
import "@fontsource/inter/500.css";
import "@fontsource/inter/600.css";
import "@fontsource/jetbrains-mono/400.css";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./index.css";
import Island from "./Island";
import { isTauri } from "./lib/api";

const label = isTauri ? (await import("@tauri-apps/api/window")).getCurrentWindow().label : "main";
if (label === "island") document.body.classList.add("island");
createRoot(document.getElementById("root")!).render(label === "island" ? <Island /> : <App />);
