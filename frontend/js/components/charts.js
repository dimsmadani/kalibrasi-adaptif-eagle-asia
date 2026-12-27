/**
 * Reusable SVG control chart for calibration drift history (% MPE).
 */
export function renderDiagChart(riwayat) {
  if (!riwayat || !riwayat.length) return "";
  const w = 520;
  const h = 120;
  const p = 28;
  const mx = Math.max(115, ...riwayat.map((r) => r.as_found_pct));
  const xAt = (i) =>
    riwayat.length === 1 ? w / 2 : p + (i * (w - 2 * p)) / (riwayat.length - 1);
  const yAt = (v) => h - p - (v / mx) * (h - 2 * p);
  const ptsAf = riwayat.map((r, i) => `${xAt(i).toFixed(1)},${yAt(r.as_found_pct).toFixed(1)}`).join(" ");
  const ptsAl = riwayat.map((r, i) => `${xAt(i).toFixed(1)},${yAt(r.as_left_pct).toFixed(1)}`).join(" ");
  const y100 = yAt(100).toFixed(1);
  const y70 = yAt(70).toFixed(1);

  return `<svg viewBox="0 0 ${w} ${h}" style="width:100%;max-width:540px;height:auto;display:block;margin-top:6px;background:var(--card);border:1px solid var(--line);border-radius:7px">
    <line x1="${p}" y1="${y100}" x2="${w - p}" y2="${y100}" stroke="#dc2626" stroke-dasharray="4 3" stroke-width="1.2"/>
    <text x="${p + 4}" y="${+y100 - 3}" fill="#dc2626" font-size="10">100% MPE</text>
    <line x1="${p}" y1="${y70}" x2="${w - p}" y2="${y70}" stroke="#d97706" stroke-dasharray="3 3" stroke-width="1"/>
    <text x="${w - p - 48}" y="${+y70 - 3}" fill="#d97706" font-size="10">70% MPE</text>
    <polyline fill="none" stroke="#94a3b8" stroke-dasharray="3 3" stroke-width="1.5" points="${ptsAl}"/>
    <polyline fill="none" stroke="var(--acc)" stroke-width="2.2" points="${ptsAf}"/>
    ${riwayat
      .map(
        (r, i) =>
          `<circle cx="${xAt(i).toFixed(1)}" cy="${yAt(r.as_found_pct).toFixed(1)}" r="3.5" fill="var(--acc)"/><text x="${xAt(i).toFixed(1)}" y="${h - 8}" text-anchor="middle" fill="var(--mut)" font-size="10">S${r.siklus_ke}</text>`
      )
      .join("")}
  </svg><div class="hint">Garis solid hijau = as-found (% MPE) tiap siklus; garis putus abu-abu = as-left. Sumbu bawah = nomor siklus.</div>`;
}
