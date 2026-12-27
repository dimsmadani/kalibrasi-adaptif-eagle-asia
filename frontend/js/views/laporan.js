/**
 * View: Laporan per Unit / Pelanggan & Sebaran Jatuh Tempo per Bulan.
 */
import { $, api, esc } from "../api.js";

export async function loadLaporan() {
  try {
    const r = await api("/laporan");
    $("#lt").innerHTML = r.per_pelanggan.length
      ? r.per_pelanggan
          .map(
            (x) =>
              `<tr><td><b>${esc(x.pelanggan)}</b></td><td>${x.jumlah_alat}</td><td>${x.terlambat}</td><td>${x.dipercepat}</td><td>${x.rata2_interval_bln} bln</td></tr>`
          )
          .join("")
      : `<tr><td colspan="5" class="mut">Belum ada data laporan.</td></tr>`;

    const entries = Object.entries(r.sebaran_jatuh_tempo_per_bulan);
    const maxVal = Math.max(...entries.map((x) => x[1]), 1);
    $("#dist").innerHTML = entries.length
      ? entries
          .map(
            ([bulan, n]) =>
              `<div class="mut"><b>${bulan}</b>: ${n} alat</div><div style="height:11px;background:var(--line);border-radius:6px;margin:4px 0 11px"><i style="display:block;height:100%;width:${(n / maxVal) * 100}%;background:var(--acc);border-radius:6px"></i></div>`
          )
          .join("")
      : `<p class="mut">Belum ada data sebaran jatuh tempo.</p>`;
  } catch (err) {
    $("#lt").innerHTML = `<tr><td colspan="5"><span class="b s-Terlambat">${esc(err.message)}</span></td></tr>`;
  }
}
