/**
 * View: Pengujian UAT & SUS Persisten (>= 30 responden), Ekspor CSV, dan Lembar Black Box.
 */
import { $, api, esc } from "../api.js";
import { state } from "../state.js";

const LIKERT = [
  [1, "1 - Sangat tdk setuju"],
  [2, "2 - Tidak setuju"],
  [3, "3 - Netral"],
  [4, "4 - Setuju"],
  [5, "5 - Sangat setuju"],
];

const UAT_QUESTIONS = [
  "Fungsi aplikasi sudah lengkap untuk mendukung tugas penjadwalan kalibrasi",
  "Alur pengoperasian dan pemilihan ID alat mudah dipahami",
  "Jadwal dinamis, deteksi kondisi, peringatan status, dan tabel master tersaji dengan jelas",
  "Rekomendasi interval adaptif beserta alasannya masuk akal secara teknis",
];

const SUS_QUESTIONS = [
  "Saya berpikir akan sering menggunakan aplikasi ini",
  "Aplikasi ini terasa terlalu rumit tanpa perlu",
  "Saya merasa aplikasi ini mudah digunakan",
  "Saya memerlukan bantuan teknis untuk menggunakan aplikasi ini",
  "Berbagai fungsi pada aplikasi ini terpadu dengan baik",
  "Terlalu banyak ketidakkonsistenan pada aplikasi ini",
  "Sebagian besar orang akan belajar menggunakan aplikasi ini dengan cepat",
  "Aplikasi ini sangat merepotkan untuk digunakan",
  "Saya merasa sangat percaya diri saat menggunakan aplikasi ini",
  "Saya perlu mempelajari banyak hal sebelum dapat mulai menggunakan aplikasi ini",
];

const BLACKBOX_CASES = [
  ["Dropdown ID Alat (Data alat)", "Pilih ID dari katalog master", "Nama alat, jenis, rentang, akurasi & MPE otomatis terisi sinkron"],
  ["Daftar alat ID kembar", "Kirim ID yang sudah terdaftar", "Ditolak (409) dengan pesan galat"],
  ["Dropdown ID Alat (Catat kalibrasi)", "Pilih ID terdaftar", "Nama alat & MPE otomatis tampil, bebas salah ketik"],
  ["Catat kalibrasi valid", "as-found 0,6; as-left 0,1; 12 bln; 380 jam; indeks 4", "Rekomendasi interval adaptif dan alasan muncul"],
  ["Catat kalibrasi tidak valid", "Kolom kosong atau > 10x MPE", "Ditolak dengan pesan galat, tidak tersimpan"],
  ["Integritas basis data", "Buka tab Data alat -> Struktur Basis Data", "Seluruh relasi FK valid (0 pelanggaran)"],
  ["Filter & pencarian jadwal", "Ketik kata kunci / klik kartu KPI status", "Hanya baris alat yang sesuai tampil"],
  ["Penyimpanan UAT & SUS", "Simpan responden lalu muat ulang halaman", "Data responden tetap tersimpan & dapat diekspor CSV"],
  ["Hak akses peran", "Masuk sebagai teknisi / admin / penyelia", "Menu dan endpoint dibatasi sesuai peran"],
];

function skorSus() {
  return (
    [...document.querySelectorAll("#qs select")].reduce(
      (total, sel, idx) => total + (idx % 2 === 0 ? +sel.value - 1 : 5 - +sel.value),
      0
    ) * 2.5
  );
}

export async function loadEval() {
  try {
    state.evalData = await api("/evaluasi");
    const r = state.evalData.ringkasan;
    const rows = state.evalData.responden;
    const pct = Math.min(100, Math.round((r.n_responden / r.target_minimal) * 100));

    $("#eval_prog_txt").innerHTML = `Responden tercatat: <b>${r.n_responden} / ${r.target_minimal}</b> (${
      r.terpenuhi
        ? '<span class="b s-Aman">Target 30 responden terpenuhi</span>'
        : `kurang ${r.target_minimal - r.n_responden} responden lagi`
    })`;
    $("#eval_prog_bar").style.width = pct + "%";
    $("#eval_stats").innerHTML = r.n_responden
      ? `<div><span>Rata-rata Skor SUS</span><b>${r.rata2_sus} (${esc(r.kategori_sus)})</b></div>
         <div><span>Rentang SUS</span><b>${r.min_sus} - ${r.maks_sus}</b></div>
         <div><span>Rata-rata UAT</span><b>${r.rata2_uat} / 5 (${r.persen_uat}% · ${esc(r.kategori_uat)})</b></div>
         <div><span>Kewajaran Rekomendasi</span><b>${r.rata2_kewajaran} / 5</b></div>`
      : `<div><span>Status Pengujian Ulang</span><b>Belum ada responden tersimpan (target minimal 30 responden).</b></div>`;

    $("#srt").innerHTML = rows.length
      ? rows
          .map(
            (x, idx) =>
              `<tr><td>${rows.length - idx}</td><td><b>${esc(x.responden)}</b></td><td>${esc(x.peran_responden || "-")}</td><td><b>${x.skor_sus}</b></td><td><span class="b ${
                x.skor_sus > 68 ? "s-Aman" : "s-Perhatian"
              }">${esc(x.kategori_sus)}</span></td><td>${x.rata2_uat} / 5</td><td>${x.kewajaran_rekomendasi} / 5</td><td class="mut">${esc(x.dibuat)}</td><td><button type="button" class="btn danger sm" data-del="${x.id}">Hapus</button></td></tr>`
          )
          .join("")
      : `<tr><td colspan="9" class="mut">Belum ada responden tersimpan. Isi kuesioner di atas lalu klik Simpan.</td></tr>`;
  } catch (err) {
    $("#eval_prog_txt").innerHTML = `<span class="b s-Terlambat">${esc(err.message)}</span>`;
  }
}

export function initEvaluasiView() {
  $("#uat").innerHTML = UAT_QUESTIONS.map(
    (q, i) =>
      `<div class="q"><span>${i + 1}. ${q}</span><select aria-label="UAT butir ${i + 1}">${LIKERT.map(
        ([v, t]) => `<option value="${v}" ${v === 4 ? "selected" : ""}>${t}</option>`
      ).join("")}</select></div>`
  ).join("");

  $("#qs").innerHTML = SUS_QUESTIONS.map(
    (q, i) =>
      `<div class="q"><span>${i + 1}. ${q}</span><select aria-label="SUS butir ${i + 1}">${LIKERT.map(
        ([v, t]) => `<option value="${v}" ${v === 3 ? "selected" : ""}>${t}</option>`
      ).join("")}</select></div>`
  ).join("");

  $("#qs").onchange = () => {
    $("#cur").textContent = "Skor sementara SUS: " + skorSus();
  };

  $("#addR").onclick = async () => {
    const nama = $("#rn").value.trim() || `Responden ${(state.evalData?.ringkasan?.n_responden || 0) + 1}`;
    const peran = $("#rp").value.trim();
    const uat = [...document.querySelectorAll("#uat select")].map((x) => +x.value);
    const sus = [...document.querySelectorAll("#qs select")].map((x) => +x.value);
    $("#addR").disabled = true;
    $("#eval_msg").textContent = "Menyimpan ke basis data...";
    try {
      const res = await api("/evaluasi", {
        method: "POST",
        body: { responden: nama, peran_responden: peran, uat, sus },
      });
      $("#rn").value = "";
      $("#rp").value = "";
      $("#eval_msg").innerHTML = `<span class="b s-Aman">Tersimpan: ${esc(res.responden)} (SUS ${res.skor_sus}, UAT ${res.rata2_uat})</span>`;
      await loadEval();
    } catch (err) {
      $("#eval_msg").innerHTML = `<span class="b s-Terlambat">${esc(err.message)}</span>`;
    } finally {
      $("#addR").disabled = false;
    }
  };

  $("#srt").onclick = async (e) => {
    const b = e.target.closest("button[data-del]");
    if (!b) return;
    if (!confirm("Hapus data responden ini dari basis data?")) return;
    try {
      await api("/evaluasi/" + b.dataset.del, { method: "DELETE" });
      await loadEval();
    } catch (err) {
      alert(err.message);
    }
  };

  $("#exp_csv").onclick = () => {
    const rows = state.evalData?.responden || [];
    if (!rows.length) {
      alert("Belum ada data responden untuk diekspor.");
      return;
    }
    const hdr = [
      "id",
      "responden",
      "peran_responden",
      "skor_sus",
      "kategori_sus",
      "rata2_uat",
      "kewajaran_rekomendasi",
      "uat_json",
      "sus_json",
      "dibuat",
    ];
    const lines = [
      hdr.join(","),
      ...rows.map((r) => hdr.map((k) => `"${String(r[k] ?? "").replace(/"/g, '""')}"`).join(",")),
    ];
    const blob = new Blob(["\uFEFF" + lines.join("\n")], { type: "text/csv;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "rekap_uat_sus.csv";
    a.click();
    URL.revokeObjectURL(a.href);
  };

  $("#bb").innerHTML =
    '<div class="scroll"><table><thead><tr><th>#</th><th>Skenario</th><th>Data Masukan</th><th>Hasil Diharapkan</th><th>Hasil Diperoleh</th><th>Status</th></tr></thead><tbody>' +
    BLACKBOX_CASES.map(
      (b, i) =>
        `<tr><td>${i + 1}</td><td><b>${b[0]}</b></td><td>${b[1]}</td><td>${b[2]}</td><td><input style="min-width:170px" aria-label="Hasil diperoleh ${i + 1}" placeholder="Catat hasil uji"></td><td><select aria-label="Status ${i + 1}"><option>Belum diuji</option><option>Lulus</option><option>Gagal</option></select></td></tr>`
    ).join("") +
    "</tbody></table></div>";

  $("#bb").onchange = () => {
    const vals = [...document.querySelectorAll("#bb select")].map((x) => x.value);
    const passed = vals.filter((x) => x === "Lulus").length;
    const failed = vals.filter((x) => x === "Gagal").length;
    const pending = vals.filter((x) => x === "Belum diuji").length;
    $("#bbp").textContent = `Lulus ${passed} dari ${BLACKBOX_CASES.length} kasus (${((passed / BLACKBOX_CASES.length) * 100).toFixed(0)}%), gagal ${failed}, belum diuji ${pending}`;
  };
}
