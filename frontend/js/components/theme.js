/**
 * Light / dark theme switcher persisted in localStorage.
 */
import { $ } from "../api.js";

export function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  localStorage.setItem("theme", theme);
  const btn = $("#theme_btn");
  if (btn) btn.textContent = theme === "dark" ? "Tema Terang" : "Tema Gelap";
}

export function initTheme() {
  const initial =
    localStorage.getItem("theme") ||
    (matchMedia("(prefers-color-scheme:dark)").matches ? "dark" : "light");
  applyTheme(initial);
  $("#theme_btn").onclick = () =>
    applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
}
