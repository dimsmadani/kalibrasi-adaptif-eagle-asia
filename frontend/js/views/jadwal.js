/**
 * View: Jadwal Kalibrasi Dinamis (KPI cards, priority alerts, filterable table & detail panel).
 */
import { $, api, esc, ivLbl, STATUS_COLORS } from "../api.js";
import { state } from "../state.js";

let navigateFn = null;

function renderKpis() {
  const cnt = { total: state.jadwal.length, Terlambat: 0, Segera: 0, Perhatian: 0, Aman: 0 };
  state.jadwal.forEach((x) => {
    if (cnt[x.status] !== undefined) cnt[x.status]++;
  });
  const items = [
    ["", "Total Alat Terjadwal", cnt.total],
    ["Terlambat", "Terlambat", cnt.Terlambat],
    ["Segera", "Segera (≤ 30 hari)", cnt.Segera],
    ["Perhatian", "Perhatian (31-90 hari)", cnt.Perhatian],
    ["Aman", "Aman (> 90 hari)", cnt.Aman],
  ];
  $("#kpis").innerHTML = items
    .map(
      ([st, lbl, n]) =>
        `<button type="button" class="kpi ${state.activeKpi === st ? "on" : ""}" data-st="${st}"><b>${n}</b><span>${lbl}</span></button>`
    )
    .join("");
}

export function renderJadwal() {
  const q = ($("#jq").value || "").trim().toLowerCase();
  const st = $("#js").value || "";
  state.activeKpi = st;
  renderKpis();

  const rows = state.jadwal.filter(
    (x) =>
      (!st || x.status === st) &&
      (!q || [x.alat_id, x.nama, x.pelanggan, x.jenis].some((s) => s.toLowerCase().includes(q)))
  );
  $("#tb").innerHTML = rows.length
    ? rows
        .map(
          (x) =>
            `<tr class="row" data-id="${esc(x.alat_id)}" tabindex="0"><td><b>${esc(x.alat_id)}</b><div class="mut">${esc(x.nama)}</div></td><td>${esc(x.pelanggan)}</td><td><b>${x.interval_bln} bln</b><div class="mut">${ivLbl(x.interval_bln)}</div></td><td>${x.jatuh_tempo}</td><td>${x.sisa_hari} hari</td><td><span class="b s-${x.status}">${x.status}</span></td><td>${esc(x.peringatan)}</td></tr>`
        )
        .join("")
    : `<tr><td colspan="7" class="mut">Tidak ada alat yang cocok dengan filter.</td></tr>`;
}

function openDetail(id) {
  const x = state.jadwal.find((i) => i.alat_id === id);
  if (!x) return;
  const det = $("#det");
  det.hidden = false;
  const canCatat = state.me && ["teknisi", "penyelia"].includes(state.me.peran);
  det.innerHTML = `<div class="box-head"><div><h2>${esc(x.alat_id)} · ${esc(x.nama)}</h2><p class="mut">Model: ${esc(x.model)} · siklus ke-${x.siklus_ke} · kalibrasi terakhir ${x.kalibrasi_terakhir} · unit: ${esc(x.pelanggan)}</p></div>${
    canCatat ? `<button type="button" class="btn sm" id="det_catat">Catat Kalibrasi Alat Ini</button>` : ""
  }</div>
  <div><span class="big">${x.interval_bln}</span> bulan <span class="b s-Info">${ivLbl(x.interval_bln)}</span></div>
  <h3>Mengapa rekomendasi ini?</h3><ul>${x.alasan.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>
  <p class="mut" style="margin-top:8px">Keputusan akhir ada pada personel berwenang (ILAC-G24 / OIML D 10).</p>`;
  if ($("#det_catat")) {
    $("#det_catat").onclick = () => navigateFn && navigateFn("catat", { alatId: x.alat_id });
  }
  det.scrollIntoView({ behavior: "smooth" });
}

export async function loadJadwal() {
  $("#tb").innerHTML = `<tr><td colspan="7" class="mut">Memuat jadwal kalibrasi...</td></tr>`;
  try {
    state.jadwal = await api("/jadwal");
    const alerts = state.jadwal.filter((x) => x.status !== "Aman" || x.interval_bln < 12).slice(0, 4);
    $("#al").innerHTML = alerts.length
      ? `<div class="box"><h2>Peringatan Prioritas (${alerts.length})</h2>` +
        alerts
          .map(
            (x) =>
              `<div class="alr" style="--c:var(${STATUS_COLORS[x.status]})"><b>${esc(x.alat_id)} · ${esc(x.nama)}</b> (${x.status})<br>${esc(x.peringatan)}. Jatuh tempo ${x.jatuh_tempo}.</div>`
          )
          .join("") +
        "</div>"
      : "";
    renderJadwal();
  } catch (err) {
    $("#tb").innerHTML = `<tr><td colspan="7"><span class="b s-Terlambat">${esc(err.message)}</span></td></tr>`;
  }
}

export function initJadwalView(onNavigate) {
  navigateFn = onNavigate;
  $("#kpis").onclick = (e) => {
    const b = e.target.closest(".kpi");
    if (!b) return;
    state.activeKpi = b.dataset.st;
    $("#js").value = state.activeKpi;
    renderKpis();
    renderJadwal();
  };
  $("#jq").oninput = renderJadwal;
  $("#js").onchange = renderJadwal;
  $("#jreset").onclick = () => {
    $("#jq").value = "";
    $("#js").value = "";
    renderJadwal();
  };
  $("#j_refresh").onclick = loadJadwal;
  $("#tb").onclick = (e) => {
    const row = e.target.closest("tr[data-id]");
    if (row) openDetail(row.dataset.id);
  };
  $("#tb").onkeydown = (e) => {
    if (e.key === "Enter" || e.key === " ") {
      const row = e.target.closest("tr[data-id]");
      if (row) {
        e.preventDefault();
        openDetail(row.dataset.id);
      }
    }
  };
}
