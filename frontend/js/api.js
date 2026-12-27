/**
 * HTTP client, formatting helpers, and view/RBAC constants.
 */
import { state } from "./state.js";

export const $ = (selector) => document.querySelector(selector);

export const VIEWS = {
  jadwal: ["Jadwal dinamis", ["teknisi", "penyelia", "admin"]],
  diag: ["Deteksi kondisi", ["teknisi", "penyelia", "admin"]],
  catat: ["Catat kalibrasi", ["teknisi", "penyelia"]],
  alat: ["Data alat", ["penyelia", "admin"]],
  lap: ["Laporan", ["teknisi", "penyelia", "admin"]],
  model: ["Model XGBoost", ["teknisi", "penyelia", "admin"]],
  uji: ["Pengujian UAT & SUS", ["penyelia", "admin"]],
  tentang: ["Metode & Pengolahan Data", ["teknisi", "penyelia", "admin"]],
};

export const STATUS_COLORS = {
  Terlambat: "--bad",
  Segera: "--soon",
  Perhatian: "--warn",
  Aman: "--ok",
};

export function ivLbl(iv) {
  if (iv < 12) return `Dipercepat (${iv - 12} vs 12 bln)`;
  if (iv > 12) return `Dapat ditunda (+${iv - 12} vs 12 bln)`;
  return "Sesuai 12 bln";
}

export function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));
}

export async function api(path, options = {}) {
  const response = await fetch("/api" + path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(state.token ? { Authorization: "Bearer " + state.token } : {}),
    },
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(
      typeof payload.detail === "string"
        ? payload.detail
        : "Permintaan ditolak: periksa isian"
    );
  }
  return payload;
}
