/**
 * View: Data Alat (master catalog dropdown, instrument CRUD, relational DB integrity monitor).
 */
import { $, api, esc } from "../api.js";
import { state } from "../state.js";

function updateMpePrev() {
  const rg = +$("#a_rg").value;
  const kl = +$("#a_kl").value;
  const sat = $("#a_sat").value.trim();
  $("#a_mpe_prev").value = rg > 0 && kl > 0 ? `${+((kl / 100) * rg).toPrecision(5)} ${sat}`.trim() : "";
}

function syncKatalogSelection() {
  const k = state.katalog.find((x) => x.id === $("#a_id").value);
  if (!k) {
    ["#a_nama", "#a_rg", "#a_sat", "#a_kl", "#a_th", "#a_mpe_prev"].forEach((s) => ($(s).value = ""));
    return;
  }
  $("#a_nama").value = k.nama;
  $("#a_jenis").value = k.jenis;
  $("#a_rg").value = k.rentang_ukur;
  $("#a_sat").value = k.satuan || "";
  $("#a_kl").value = k.kelas_akurasi_pct;
  $("#a_th").value = k.tahun_perolehan;
  $("#a_env").value = k.indeks_lingkungan;
  $("#a_jam").value = k.jam_pakai_per_bln;
  updateMpePrev();
}

function fillKatalogDropdown() {
  const fj = $("#a_fil_jenis").value;
  const avail = state.katalog.filter((k) => !k.terdaftar && (!fj || k.jenis === fj));
  $("#a_id").innerHTML = avail.length
    ? `<option value="">-- Pilih ID Alat dari Master Katalog (${avail.length} tersedia) --</option>` +
      avail.map((k) => `<option value="${esc(k.id)}">${esc(k.id)} - ${esc(k.nama)} (${esc(k.jenis)})</option>`).join("")
    : `<option value="">Semua alat pada jenis ini sudah terdaftar</option>`;
  $("#a_kat_hint").textContent = `Tersedia ${avail.length} ID belum terdaftar dari total ${state.katalog.length} katalog master.`;
  syncKatalogSelection();
}

function fillPelDropdown() {
  $("#a_pel_sel").innerHTML =
    state.pelanggan.map((p) => `<option value="${esc(p.nama)}">${esc(p.nama)} (${p.jumlah_alat} alat)</option>`).join("") +
    `<option value="__BARU__">+ Tambah unit / pelanggan baru...</option>`;
  $("#a_pel_baru_wrap").hidden = $("#a_pel_sel").value !== "__BARU__";
}

function renderMasterAlat() {
  const q = ($("#aq").value || "").trim().toLowerCase();
  const j = $("#aj").value || "";
  const rows = state.alat.filter(
    (x) =>
      (!j || x.jenis === j) &&
      (!q || [x.id, x.nama, x.pelanggan, x.jenis].some((s) => s.toLowerCase().includes(q)))
  );
  $("#alat_cnt").textContent = `${rows.length} dari ${state.alat.length} alat terdaftar`;
  $("#alat_tb").innerHTML = rows.length
    ? rows
        .map(
          (x) =>
            `<tr><td><code>${esc(x.id)}</code></td><td><b>${esc(x.nama)}</b></td><td>${esc(x.jenis)}</td><td>${esc(x.pelanggan)}</td><td>${x.rentang_ukur} ${esc(x.satuan || "")}</td><td>${x.kelas_akurasi_pct}% · MPE ${x.mpe}</td><td>${x.tahun_perolehan}</td><td>${x.jumlah_siklus} siklus</td><td>${
              x.interval_bln
                ? `<b>${x.interval_bln} bln</b><div class="mut">s.d. ${x.jatuh_tempo}</div>`
                : `<span class="mut">Belum dikalibrasi</span>`
            }</td></tr>`
        )
        .join("")
    : `<tr><td colspan="9" class="mut">Tidak ada alat yang cocok dengan filter.</td></tr>`;
}

export async function loadAlatTab() {
  try {
    const [kat, pel, al, db] = await Promise.all([
      api("/katalog"),
      api("/pelanggan"),
      api("/alat"),
      api("/db/ringkasan"),
    ]);
    state.katalog = kat;
    state.pelanggan = pel;
    state.alat = al;
    fillKatalogDropdown();
    fillPelDropdown();
    renderMasterAlat();

    $("#db_fk_badge").textContent = db.integritas_fk_ok
      ? "Integritas Foreign Key: Valid (0 pelanggaran)"
      : "Ada pelanggaran FK";
    $("#db_fk_badge").className = "b " + (db.integritas_fk_ok ? "s-Aman" : "s-Terlambat");
    $("#db_counts").innerHTML = Object.entries(db.jumlah_baris)
      .map(([t, n]) => `<div><span>Tabel <code>${t}</code></span><b>${n} baris</b></div>`)
      .join("");
    $("#db_rel_tb").innerHTML = db.relasi
      .map(
        (r) =>
          `<tr><td><code>${r.dari}</code></td><td><code>${r.ke}</code></td><td><span class="b s-Info">${r.kardinalitas}</span></td><td>${esc(r.kunci)}</td></tr>`
      )
      .join("");
  } catch (err) {
    $("#alat_tb").innerHTML = `<tr><td colspan="9"><span class="b s-Terlambat">${esc(err.message)}</span></td></tr>`;
  }
}

export function initAlatView() {
  $("#a_fil_jenis").onchange = fillKatalogDropdown;
  $("#a_id").onchange = syncKatalogSelection;
  $("#a_rg").oninput = updateMpePrev;
  $("#a_kl").oninput = updateMpePrev;
  $("#a_sat").oninput = updateMpePrev;
  $("#a_pel_sel").onchange = () => {
    const isNew = $("#a_pel_sel").value === "__BARU__";
    $("#a_pel_baru_wrap").hidden = !isNew;
    if (isNew) $("#a_pel_baru").focus();
  };
  $("#aq").oninput = renderMasterAlat;
  $("#aj").onchange = renderMasterAlat;

  $("#a_go").onclick = async () => {
    const id = $("#a_id").value.trim();
    const nama = $("#a_nama").value.trim();
    const pel =
      $("#a_pel_sel").value === "__BARU__" ? $("#a_pel_baru").value.trim() : $("#a_pel_sel").value.trim();
    if (
      !id ||
      !nama ||
      !pel ||
      !$("#a_rg").value ||
      !$("#a_kl").value ||
      !$("#a_th").value ||
      !$("#a_env").value ||
      !$("#a_jam").value
    ) {
      $("#a_res").innerHTML = `<span class="b s-Terlambat">Pilih ID alat dari dropdown dan lengkapi seluruh isian wajib.</span>`;
      return;
    }
    $("#a_go").disabled = true;
    try {
      const r = await api("/alat", {
        method: "POST",
        body: {
          id,
          nama,
          jenis: $("#a_jenis").value,
          pelanggan: pel,
          rentang_ukur: +$("#a_rg").value,
          satuan: $("#a_sat").value.trim(),
          kelas_akurasi_pct: +$("#a_kl").value,
          tahun_perolehan: +$("#a_th").value,
          indeks_lingkungan: +$("#a_env").value,
          jam_pakai_per_bln: +$("#a_jam").value,
        },
      });
      $("#a_res").innerHTML = `<span class="b s-Aman">Tersimpan: ${esc(r.id)} (${esc(r.nama)}) · MPE = ${r.mpe}</span>`;
      $("#a_pel_baru").value = "";
      await loadAlatTab();
    } catch (err) {
      $("#a_res").innerHTML = `<span class="b s-Terlambat">${esc(err.message)}</span>`;
    } finally {
      $("#a_go").disabled = false;
    }
  };
}
