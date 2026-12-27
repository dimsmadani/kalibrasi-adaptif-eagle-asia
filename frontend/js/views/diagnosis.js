/**
 * View: Deteksi Kondisi Alat (12-parameter rule engine + SVG drift chart).
 */
import { $, api, esc } from "../api.js";
import { state } from "../state.js";
import { renderDiagChart } from "../components/charts.js";

export function renderDiag() {
  if (!state.diag) return;
  const rk = state.diag.ringkasan || {};
  const cards = [
    ["Kritis", "Kritis", rk.Kritis || 0],
    ["Waspada", "Waspada", rk.Waspada || 0],
    ["Normal", "Normal", rk.Normal || 0],
    ["Stabil", "Stabil", rk.Stabil || 0],
  ];
  $("#dkpis").innerHTML = cards
    .map(
      ([k, lbl, n]) =>
        `<button type="button" class="kpi ${state.activeDiagKpi === k ? "on" : ""}" data-dk="${k}"><b>${n}</b><span>${lbl}</span></button>`
    )
    .join("");

  const q = ($("#dq").value || "").trim().toLowerCase();
  const st = $("#ds").value || "";
  const rows = (state.diag.alat || []).filter(
    (x) =>
      (!st || x.kondisi === st) &&
      (!q || [x.alat_id, x.nama, x.pelanggan, x.jenis].some((s) => s.toLowerCase().includes(q)))
  );

  $("#dlist").innerHTML = rows.length
    ? rows
        .map((x) => {
          const open = state.openDiagId === x.alat_id;
          const p = x.perhitungan || {};
          const il = x.pembanding_ilac || {};
          return `<div class="diag-item">
            <div class="diag-head" data-did="${esc(x.alat_id)}">
              <div>
                <span class="b s-${esc(x.kondisi)}">${esc(x.kondisi)}</span>
                <b style="margin-left:6px">${esc(x.alat_id)} · ${esc(x.nama)}</b>
                <span class="mut"> · ${esc(x.pelanggan)}</span>
                <div class="diag-tags">${
                  x.temuan.length
                    ? x.temuan.map((t) => `<span class="b s-${esc(t.tingkat)}">${esc(t.judul)}</span>`).join("")
                    : `<span class="b s-Stabil">Tidak ada tanda penyimpangan berarti</span>`
                }</div>
              </div>
              <span class="mut">${x.interval_bln} bln · ${open ? "Tutup ▲" : "Rincian ▼"}</span>
            </div>
            ${
              open
                ? `<div class="diag-body">
              <div class="info-strip" style="margin-top:0">
                <div><span>Rasio Toleransi</span><b>${p.rasio_toleransi_pct}% MPE</b></div>
                <div><span>Laju Drift</span><b>${p.laju_drift_pct_per_bln}% MPE/bln</b></div>
                <div><span>Proyeksi 70% MPE</span><b>${p.proyeksi_70_mpe_bln != null ? p.proyeksi_70_mpe_bln + " bln" : "Stabil"}</b></div>
                <div><span>Interval Model</span><b>${p.interval_model_bln} bln (periode lalu ${p.periode_bln} bln)</b></div>
              </div>
              ${
                x.temuan.length
                  ? `<h3>Temuan (${x.temuan.length})</h3><ul>${x.temuan
                      .map(
                        (t) =>
                          `<li><b>${esc(t.judul)}</b> <span class="b s-${esc(t.tingkat)}">${esc(t.tingkat)}</span><br>${esc(t.bukti)} <span class="mut">Saran: ${esc(t.saran)}</span></li>`
                      )
                      .join("")}</ul>`
                  : ""
              }
              <h3>Pembanding Metode Konvensional (ILAC-G24 Staircase)</h3>
              <p style="margin:4px 0 8px">Konvensional: <b>${esc(il.konvensional)}</b> · Model XGBoost: <b>${esc(il.model)}</b> <span class="b ${
                    il.searah ? "s-Aman" : "s-Perhatian"
                  }">${il.searah ? "Searah" : "Berbeda arah"}</span></p>
              <h3>Grafik Kendali As-Found per Siklus</h3>
              ${renderDiagChart(x.riwayat)}
            </div>`
                : ""
            }
          </div>`;
        })
        .join("")
    : `<p class="mut">Tidak ada alat yang cocok dengan filter kondisi.</p>`;

  const amb = Object.entries(state.diag.ambang || {});
  $("#dambang").innerHTML = amb
    .map(
      ([k, v]) =>
        `<tr><td><code>${esc(k)}</code></td><td><b>${v.nilai}</b></td><td>${esc(v.satuan)}</td><td>${esc(v.status)}</td></tr>`
    )
    .join("");
}

export async function loadDiag() {
  $("#dlist").innerHTML = `<p class="mut">Memuat deteksi kondisi alat...</p>`;
  try {
    state.diag = await api("/diagnosis");
    renderDiag();
  } catch (err) {
    $("#dlist").innerHTML = `<span class="b s-Terlambat">${esc(err.message)}</span>`;
  }
}

export function initDiagnosisView() {
  $("#dkpis").onclick = (e) => {
    const b = e.target.closest(".kpi");
    if (!b) return;
    state.activeDiagKpi = state.activeDiagKpi === b.dataset.dk ? "" : b.dataset.dk;
    $("#ds").value = state.activeDiagKpi;
    renderDiag();
  };
  $("#dq").oninput = renderDiag;
  $("#ds").onchange = () => {
    state.activeDiagKpi = $("#ds").value;
    renderDiag();
  };
  $("#d_refresh").onclick = loadDiag;
  $("#dlist").onclick = (e) => {
    const h = e.target.closest(".diag-head");
    if (!h) return;
    state.openDiagId = state.openDiagId === h.dataset.did ? "" : h.dataset.did;
    renderDiag();
  };
}
