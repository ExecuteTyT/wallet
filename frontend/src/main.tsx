import React from "react";
import { createRoot } from "react-dom/client";
import { QueryClientProvider } from "@tanstack/react-query";
import "./styles.css";
import { App } from "./App";
import { queryClient } from "./lib/queryClient";
import { initSentry } from "./lib/sentry";
import { getWebApp } from "./lib/telegram";

initSentry();
getWebApp()?.ready();
getWebApp()?.expand();

const root = document.getElementById("root");
if (!root) throw new Error("Root element missing");

createRoot(root).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>
  </React.StrictMode>,
);
