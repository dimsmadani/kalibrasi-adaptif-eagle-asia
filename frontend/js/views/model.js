/**
 * View: Model Prediksi XGBoost Regression, Feature Importance & Retrain action.
 */
import { $, api, esc } from "../api.js";
import { state } from "../state.js";

export async function loadModel() {
  try {
    const m = await api("/model");
    const h = m.hasil;
    const fmt = (x) => (x == null ? "-" : x.toFixed(2));
    const xgb = h["XGBoost"] || Object.values(h)[0];

    $("#mi").innerHTML =
      `<p>Model aktif: <b>${esc(m.model_terbaik)} Regression</b> (${esc(m.kriteria_pemilihan)}). Dilatih ${esc(m.dilatih)}; data latih ${m.n_latih} baris (${m.n_alat_latih || 480} alat), data uji ${m.n_uji} baris (${m.n_alat_uji || 120} alat).</p>
      <div class="scroll"><table><thead><tr><th>Pendekatan</th><th>5-Fold CV MAE</th><th>MAE Uji (bln)</th><th>RMSE (bln)</th><th>MAPE (%)</th><th>R²</th><th>% Terlalu Longgar</th></tr></thead><tbody>` +
      Object.entries(h)
        .map(
          ([k, v]) =>
            `<tr ${k === m.model_terbaik ? 'style="background:var(--accbg);font-weight:700"' : ""}><td>${esc(k)}</td><td>${fmt(v.cv_mae_rata2)}${
              v.cv_mae_std != null ? " ± " + v.cv_mae_std.toFixed(2) : ""
            }</td><td>${fmt(v.uji.MAE)}</td><td>${fmt(v.uji.RMSE)}</td><td>${fmt(v.uji.MAPE)}</td><td>${v.uji.R2.toFixed(3)}</td><td>${fmt(v.uji.persen_terlalu_panjang)}%</td></tr>`
        )
        .join("") +
      `</tbody></table></div><p class="mut" style="margin-top:8px">${esc(m.catatan)}</p>`;

    if (xgb && xgb.feature_importance_top10) {
      $("#mfi_box").hidden = false;
      const entries = Object.entries(xgb.feature_importance_top10).slice(0, 8);
      const maxVal = Math.max(...entries.map((x) => x[1]), 0.01);
      $("#mfi").innerHTML = entries
        .map(([k, v]) => {
          const lbl = k.replace(/^num__|^cat__/, "");
          return `<div class="fbar-row"><div class="fbar-lbl"><code>${esc(lbl)}</code><b>${(v * 100).toFixed(1)}%</b></div><div class="fbar-track"><div class="fbar-fill" style="width:${((v / maxVal) * 100).toFixed(1)}%"></div></div></div>`;
        })
        .join("");
    }

    $("#rt").innerHTML =
      state.me?.peran === "penyelia"
        ? '<button type="button" class="btn alt" id="rb">Latih Ulang Model XGBoost</button> <span id="rm" class="mut"></span>'
        : "";
    if ($("#rb")) {
      $("#rb").onclick = async () => {
        $("#rb").disabled = true;
        $("#rm").textContent = "Melatih ulang model XGBoost, mohon tunggu...";
        try {
          const r = await api("/model/retrain?n_iter=15", { method: "POST" });
          $("#rm").textContent = "Selesai. Model aktif: " + r.model_terbaik;
          loadModel();
        } catch (err) {
          $("#rm").textContent = err.message;
          $("#rb").disabled = false;
        }
      };
    }
  } catch (err) {
    $("#mi").innerHTML = `<span class="b s-Terlambat">${esc(err.message)}</span>`;
  }
}
