/**
 * View: Catat Hasil Kalibrasi (dropdown sync + live MPE ratio hint + XGBoost prediction).
 */
import { $, api, esc, ivLbl } from "../api.js";
import { state } from "../state.js";

function updateAfHint() {
  const a = state.alat.find((x) => x.id === $("#k_alat").value);
  const v = $("#k_af").value;
  if (!a || v === "") {
    $("#k_af_hint").textContent = "Simpangan sebelum penyetelan.";
    return;
  }
  const ratio = (+v / a.mpe) * 100;
  const status =
    ratio > 1000
      ? "Melebihi batas 10x MPE (akan ditolak)"
      : ratio > 100
      ? "Di luar toleransi (>100% MPE)"
      : ratio >= 70
      ? "Mendekati batas toleransi"
      : "Dalam batas aman toleransi";
  $("#k_af_hint").textContent = `${ratio.toFixed(1)}% dari MPE (${status})`;
}

function syncCatatAlat() {
  const a = state.alat.find((x) => x.id === $("#k_alat").value);
  if (!a) {
    $("#k_nama").value = "";
    $("#k_jenis_pel").value = "";
    $("#k_mpe_disp").value = "";
    $("#k_meta").innerHTML = "";
    return;
  }
  $("#k_nama").value = a.nama;
  $("#k_jenis_pel").value = `${a.jenis} · ${a.pelanggan}`;
  $("#k_mpe_disp").value = `${a.mpe} ${a.satuan || ""} (maks 10x: ${(a.mpe * 10).toPrecision(4)})`.trim();
  $("#k_meta").innerHTML = `<div><span>Rentang Ukur</span><b>${a.rentang_ukur} ${esc(a.satuan || "")}</b></div><div><span>Kelas Akurasi</span><b>${a.kelas_akurasi_pct}%</b></div><div><span>Default Jam Pakai</span><b>${a.jam_pakai_per_bln} jam/bln</b></div><div><span>Default Lingkungan</span><b>Indeks ${a.indeks_lingkungan} / 5</b></div><div><span>Siklus Tercatat</span><b>${a.jumlah_siklus} siklus${
    a.kalibrasi_terakhir ? " (terakhir " + a.kalibrasi_terakhir + ")" : ""
  }</b></div>`;
  updateAfHint();
}

export async function loadCatat(preId) {
  try {
    state.alat = await api("/alat");
    $("#k_alat").innerHTML = state.alat.length
      ? state.alat.map((x) => `<option value="${esc(x.id)}">${esc(x.id)}</option>`).join("")
      : `<option value="">Belum ada alat terdaftar</option>`;
    if (preId && state.alat.some((x) => x.id === preId)) {
      $("#k_alat").value = preId;
    }
    $("#k_tgl").value = new Date().toISOString().slice(0, 10);
    syncCatatAlat();
  } catch (err) {
    $("#k_res").innerHTML = `<span class="b s-Terlambat">${esc(err.message)}</span>`;
  }
}

export function initCatatView() {
  $("#k_alat").onchange = syncCatatAlat;
  $("#k_af").oninput = updateAfHint;
  $("#k_clear").onclick = () => {
    ["#k_af", "#k_al", "#k_per", "#k_jam", "#k_env"].forEach((s) => ($(s).value = ""));
    $("#k_res").innerHTML = "";
    updateAfHint();
  };

  $("#k_go").onclick = async () => {
    const optNum = (sel) => ($(sel).value === "" ? undefined : +$(sel).value);
    if (!$("#k_alat").value) {
      $("#k_res").innerHTML = `<span class="b s-Terlambat">Pilih ID alat terlebih dahulu.</span>`;
      return;
    }
    if ($("#k_af").value === "" || $("#k_al").value === "") {
      $("#k_res").innerHTML = `<span class="b s-Terlambat">As-found dan as-left wajib diisi.</span>`;
      return;
    }
    $("#k_go").disabled = true;
    try {
      const r = await api(`/alat/${$("#k_alat").value}/kalibrasi`, {
        method: "POST",
        body: {
          tanggal: $("#k_tgl").value,
          as_found: +$("#k_af").value,
          as_left: +$("#k_al").value,
          periode_bln: optNum("#k_per"),
          jam_pakai_per_bln: optNum("#k_jam"),
          indeks_lingkungan: optNum("#k_env"),
        },
      });
      const d = r.diagnosis;
      const diagHtml = d
        ? `<div style="margin-top:10px;padding-top:10px;border-top:1px solid var(--line)"><b>Deteksi kondisi:</b> <span class="b s-${esc(d.kondisi)}">${esc(d.kondisi)}</span>${
            d.temuan.length
              ? `<ul>${d.temuan
                  .map(
                    (t) =>
                      `<li><b>${esc(t.judul)}</b> (<span class="b s-${esc(t.tingkat)}">${esc(t.tingkat)}</span>): ${esc(t.bukti)} <span class="mut">${esc(t.saran)}</span></li>`
                  )
                  .join("")}</ul>`
              : ""
          }</div>`
        : "";
      $("#k_res").innerHTML = `<div class="box" style="margin:0;border-color:var(--acc);background:var(--surf)"><div><span class="big">${r.interval_bln}</span> bulan · jatuh tempo <b>${r.jatuh_tempo}</b> <span class="b s-Aman">${ivLbl(r.interval_bln)}</span></div><p class="mut" style="margin:4px 0 8px">Alat: <b>${esc(r.alat_id)}</b> (${esc($("#k_nama").value)}) · Siklus ke-${r.siklus_ke} · Model ${esc(r.model)}</p><ul>${r.alasan
        .map((a) => `<li>${esc(a)}</li>`)
        .join("")}</ul>${diagHtml}<p class="mut" style="margin-top:8px">Keputusan akhir ada pada personel berwenang (ILAC-G24 / OIML D 10).</p></div>`;
      state.alat = await api("/alat");
      syncCatatAlat();
    } catch (err) {
      $("#k_res").innerHTML = `<span class="b s-Terlambat">${esc(err.message)}</span>`;
    } finally {
      $("#k_go").disabled = false;
    }
  };
}
