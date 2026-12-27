"""Rekayasa fitur, penjelasan rekomendasi, dan deteksi kondisi alat (Bab IV.1 & IV.2).
Dipakai bersama oleh train.py dan api.py agar transformasi fitur saat pelatihan dan prediksi identik."""
import numpy as np, pandas as pd

NUM = ['rentang_ukur', 'kelas_akurasi_pct', 'usia_alat_thn', 'siklus_ke', 'periode_bln',
       'jam_pakai_per_bln', 'jam_pakai_periode', 'as_left_prev_norm', 'as_found_prev_norm',
       'as_left_norm', 'drift_norm_per_bln', 'rasio_toleransi', 'intensitas_norm',
       'keparahan_lingkungan', 'luar_toleransi']
CAT = ['jenis_alat']
FEATURES = NUM + CAT
DRIFT_PAKAI = ['drift_norm_per_bln', 'rasio_toleransi', 'intensitas_norm', 'jam_pakai_per_bln', 'jam_pakai_periode']
RAW = ['jenis_alat', 'rentang_ukur', 'kelas_akurasi_pct', 'mpe', 'usia_alat_thn', 'siklus_ke', 'periode_bln',
       'jam_pakai_per_bln', 'indeks_lingkungan', 'as_left_sebelumnya', 'as_found_sebelumnya', 'as_found', 'as_left']

# Ambang aturan deteksi kondisi (12 parameter, Tabel Ambang Deteksi Kondisi Bab IV.2)
AMBANG = {
    'dekat_batas_toleransi': {'nilai': 0.70, 'satuan': 'fraksi MPE', 'status': 'Ground truth (ILAC-G24 / 70% MPE)'},
    'horizon_drift_cepat': {'nilai': 12, 'satuan': 'bulan', 'status': 'Asumsi operasional'},
    'horizon_drift_kritis': {'nilai': 6, 'satuan': 'bulan', 'status': 'Asumsi operasional'},
    'akselerasi_drift': {'nilai': 1.5, 'satuan': 'kali laju periode lalu', 'status': 'Asumsi operasional'},
    'drift_min_akselerasi': {'nilai': 0.005, 'satuan': 'fraksi MPE per bulan', 'status': 'Asumsi operasional'},
    'intensitas_tinggi': {'nilai': 0.60, 'satuan': 'jam per 400', 'status': 'Asumsi operasional'},
    'lingkungan_berat': {'nilai': 0.80, 'satuan': 'indeks per 5', 'status': 'Asumsi operasional'},
    'siklus_banyak': {'nilai': 6, 'satuan': 'siklus', 'status': 'Asumsi operasional'},
    'usia_tua': {'nilai': 8, 'satuan': 'tahun', 'status': 'Asumsi operasional'},
    'as_left_tinggi': {'nilai': 0.25, 'satuan': 'fraksi MPE', 'status': 'Asumsi operasional'},
    'data_janggal': {'nilai': 5.0, 'satuan': 'kali MPE', 'status': 'Asumsi operasional'},
    'riwayat_pendek': {'nilai': 2, 'satuan': 'siklus', 'status': 'Asumsi operasional'},
}


def build(df: pd.DataFrame) -> pd.DataFrame:
    """Mengubah atribut kalibrasi menjadi 16 fitur masukan (15 numerik + 1 kategorik).
    Simpangan dinormalisasi terhadap MPE agar sebanding lintas rentang ukur dan kelas akurasi."""
    d = pd.DataFrame(index=df.index)
    d['jenis_alat'] = df['jenis_alat']
    for c in ['rentang_ukur', 'kelas_akurasi_pct', 'usia_alat_thn', 'siklus_ke', 'periode_bln', 'jam_pakai_per_bln']:
        d[c] = df[c].astype(float)
    mpe = df['mpe'].astype(float)
    d['jam_pakai_periode'] = d['jam_pakai_per_bln'] * d['periode_bln']
    d['as_left_prev_norm'] = df['as_left_sebelumnya'].astype(float) / mpe
    d['as_found_prev_norm'] = df['as_found_sebelumnya'].astype(float) / mpe
    d['as_left_norm'] = df['as_left'].astype(float) / mpe
    d['drift_norm_per_bln'] = (df['as_found'] - df['as_left_sebelumnya']).astype(float) / (d['periode_bln'] * mpe)
    d['rasio_toleransi'] = df['as_found'].astype(float) / mpe
    d['intensitas_norm'] = np.minimum(d['jam_pakai_per_bln'] / 400, 1)
    d['keparahan_lingkungan'] = df['indeks_lingkungan'].astype(float) / 5
    d['luar_toleransi'] = (df['as_found'] > mpe).astype(float)
    return d[FEATURES]


def alasan(f: dict, iv: int) -> list:
    """Menyusun daftar penjelasan berbasis nilai fitur di balik rekomendasi interval."""
    L = []
    if f['luar_toleransi']:
        L.append("Simpangan as-found melewati batas kesalahan maksimum (MPE): alat sempat bekerja di luar toleransi.")
    L.append(f"Laju drift {f['drift_norm_per_bln']*100:.1f}% MPE/bulan; {f['rasio_toleransi']*100:.0f}% MPE terpakai dalam {f['periode_bln']:.0f} bulan.")
    if f['intensitas_norm'] >= 0.6: L.append(f"Intensitas pemakaian tinggi ({f['jam_pakai_per_bln']:.0f} jam/bulan).")
    elif f['intensitas_norm'] <= 0.2: L.append(f"Intensitas pemakaian rendah ({f['jam_pakai_per_bln']:.0f} jam/bulan).")
    if f['keparahan_lingkungan'] >= 0.8: L.append("Lingkungan operasi berat.")
    L.append(f"Rekomendasi {iv} bulan, " + ("lebih cepat dari praktik 12 bulan." if iv < 12 else "lebih lambat dari praktik 12 bulan karena alat stabil." if iv > 12 else "sama dengan praktik 12 bulan."))
    return L


def peringatan(f: dict, iv: int, hari: int) -> str:
    if f['luar_toleransi']: t = "Perlu dikalibrasi lebih cepat karena simpangan as-found melewati batas toleransi"
    elif iv < 12:
        w = ("intensitas pemakaian tinggi" if f['intensitas_norm'] >= 0.6 else "lingkungan operasi berat" if f['keparahan_lingkungan'] >= 0.8
             else "laju drift tinggi" if f['rasio_toleransi'] >= 0.5 else "akumulasi drift dan siklus kalibrasi")
        t = "Perlu dikalibrasi lebih cepat karena " + w
    elif iv > 12: t = "Dapat dijadwalkan lebih lama karena alat stabil dan pemakaian rendah"
    else: t = "Sesuai jadwal umum 12 bulan"
    if hari < 0: t = f"Terlambat {-hari} hari. " + t
    elif hari <= 30: t = f"Jatuh tempo {hari} hari lagi. " + t
    return t


def diagnosa(f: dict, iv: int, drift_lalu: float = None) -> dict:
    """Indikasi kondisi alat berdasarkan 12 ambang perhitungan (bukan diagnosis kerusakan fisik)."""
    temuan = []
    rasio = float(f.get('rasio_toleransi') or 0.0)
    drift = float(f.get('drift_norm_per_bln') or 0.0)
    as_left = float(f.get('as_left_norm') or 0.0)
    intens = float(f.get('intensitas_norm') or 0.0)
    jam = float(f.get('jam_pakai_per_bln') or 0.0)
    env = float(f.get('keparahan_lingkungan') or 0.0)
    siklus = int(round(float(f.get('siklus_ke') or 1)))
    usia = float(f.get('usia_alat_thn') or 0.0)
    per = float(f.get('periode_bln') or 12.0)

    # 1. Di luar toleransi (Kritis)
    if rasio > 1.0:
        temuan.append({
            'judul': 'Di luar toleransi',
            'tingkat': 'Kritis',
            'bukti': f'As-found {rasio*100:.0f}% MPE (batas 100%).',
            'saran': 'Tinjau hasil pengukuran sejak kalibrasi terakhir, persingkat interval, dan jadwalkan kalibrasi ulang lebih awal.'
        })
    # 2. Mendekati batas toleransi (Waspada)
    elif rasio >= AMBANG['dekat_batas_toleransi']['nilai']:
        temuan.append({
            'judul': 'Mendekati batas toleransi',
            'tingkat': 'Waspada',
            'bukti': f'As-found {rasio*100:.0f}% MPE (ambang aman 70% MPE).',
            'saran': 'Pantau pergeseran pada siklus berikutnya dan pertimbangkan percepatan kalibrasi.'
        })

    # 3. Drift cepat (Kritis <= 6 bln, Waspada <= 12 bln)
    waktu_70 = None
    if drift > 0:
        sisa_margin = max(0.0, AMBANG['dekat_batas_toleransi']['nilai'] - as_left)
        waktu_70 = sisa_margin / drift if drift > 1e-9 else None
        if waktu_70 is not None and waktu_70 <= AMBANG['horizon_drift_kritis']['nilai']:
            temuan.append({
                'judul': 'Drift cepat',
                'tingkat': 'Kritis',
                'bukti': f'Laju {drift*100:.2f}% MPE/bulan; diproyeksikan mencapai 70% MPE dalam {waktu_70:.1f} bulan.',
                'saran': 'Persingkat interval sesuai proyeksi dan periksa penyebab pergeseran komponen.'
            })
        elif waktu_70 is not None and waktu_70 <= AMBANG['horizon_drift_cepat']['nilai']:
            temuan.append({
                'judul': 'Drift cepat',
                'tingkat': 'Waspada',
                'bukti': f'Laju {drift*100:.2f}% MPE/bulan; diproyeksikan mencapai 70% MPE dalam {waktu_70:.1f} bulan.',
                'saran': 'Monitor stabilitas alat dan hindari perpanjangan interval melebihi 12 bulan.'
            })

    # 4. Drift makin cepat (Waspada)
    if drift_lalu is not None and drift >= AMBANG['drift_min_akselerasi']['nilai'] and drift_lalu > 0:
        if drift >= AMBANG['akselerasi_drift']['nilai'] * drift_lalu:
            temuan.append({
                'judul': 'Drift makin cepat',
                'tingkat': 'Waspada',
                'bukti': f'Laju drift naik dari {drift_lalu*100:.2f}% menjadi {drift*100:.2f}% MPE/bulan (>= 1,5x).',
                'saran': 'Periksa indikasi keausan komponen atau perubahan kondisi pemakaian alat.'
            })

    # 5. Penyetelan kurang memulihkan (Waspada)
    if as_left >= AMBANG['as_left_tinggi']['nilai']:
        temuan.append({
            'judul': 'Penyetelan kurang memulihkan',
            'tingkat': 'Waspada',
            'bukti': f'As-left tersisa {as_left*100:.0f}% MPE (ambang 25% MPE).',
            'saran': 'Evaluasi kualitas penyetelan atau pertimbangkan perbaikan/penggantian unit.'
        })

    # 6. Rekomendasi perlu ditinjau (Waspada)
    if waktu_70 is not None and iv > waktu_70 * 1.35 and rasio >= 0.5:
        temuan.append({
            'judul': 'Rekomendasi perlu ditinjau',
            'tingkat': 'Waspada',
            'bukti': f'Interval model {iv} bulan lebih panjang dibanding proyeksi 70% MPE ({waktu_70:.1f} bulan).',
            'saran': 'Personel berwenang disarankan meninjau ulang dan memilih interval lebih konservatif.'
        })

    # 7. Data tidak wajar (Waspada)
    if rasio >= AMBANG['data_janggal']['nilai']:
        temuan.append({
            'judul': 'Data tidak wajar',
            'tingkat': 'Waspada',
            'bukti': f'As-found mencapai {rasio:.1f}x MPE (ambang data janggal 5x MPE).',
            'saran': 'Verifikasi ulang satuan pengukuran dan catatan lembar kerja kalibrasi.'
        })

    # 8. Intensitas pemakaian tinggi (Waspada jika rasio >= 0.7, selain itu Info)
    if intens >= AMBANG['intensitas_tinggi']['nilai']:
        temuan.append({
            'judul': 'Intensitas pemakaian tinggi',
            'tingkat': 'Waspada' if rasio >= 0.7 else 'Info',
            'bukti': f'{jam:.0f} jam/bulan (ternormalisasi {intens:.2f}; ambang 0,60).',
            'saran': 'Pertimbangkan rotasi dengan alat cadangan atau interval lebih pendek.'
        })

    # 9. Lingkungan operasi berat (Info)
    if env >= AMBANG['lingkungan_berat']['nilai']:
        temuan.append({
            'judul': 'Lingkungan operasi berat',
            'tingkat': 'Info',
            'bukti': f'Indeks keparahan {int(round(env*5))}/5 (ambang 4/5).',
            'saran': 'Kurangi paparan getaran, suhu ekstrem, kelembapan, atau debu bila memungkinkan.'
        })

    # 10. Penuaan komponen (Info)
    if siklus >= AMBANG['siklus_banyak']['nilai'] or usia >= AMBANG['usia_tua']['nilai']:
        temuan.append({
            'judul': 'Penuaan komponen',
            'tingkat': 'Info',
            'bukti': f'Siklus ke-{siklus}, usia alat {usia:.1f} tahun.',
            'saran': 'Cadangan penyetelan berpotensi menipis; pantau kestabilan komponen.'
        })

    # 11. Riwayat pendek (Info)
    if siklus <= AMBANG['riwayat_pendek']['nilai']:
        temuan.append({
            'judul': 'Riwayat pendek',
            'tingkat': 'Info',
            'bukti': f'Baru memiliki {siklus} siklus tercatat (ambang <= 2 siklus).',
            'saran': 'Tinjau rekomendasi secara hati-hati hingga riwayat kalibrasi lebih panjang.'
        })

    # 12. Interval di batas (Info)
    if iv in (3, 36):
        temuan.append({
            'judul': 'Interval di batas',
            'tingkat': 'Info',
            'bukti': f'Rekomendasi menyentuh batas {"minimum 3" if iv == 3 else "maksimum 36"} bulan.',
            'saran': 'Pastikan kesesuaian interval dengan kebijakan mutu dan pedoman ILAC-G24.'
        })

    tingkat_set = {t['tingkat'] for t in temuan}
    if 'Kritis' in tingkat_set:
        kondisi = 'Kritis'
    elif 'Waspada' in tingkat_set:
        kondisi = 'Waspada'
    elif rasio < 0.5 and iv > 12:
        kondisi = 'Stabil'
    else:
        kondisi = 'Normal'

    # Pembanding metode konvensional (staircase ILAC-G24 sederhana)
    konv = 'memperpendek interval' if rasio >= 0.7 else 'memperpanjang interval' if rasio < 0.3 else 'mempertahankan 12 bulan'
    mdl = 'memperpendek interval' if iv < 12 else 'memperpanjang interval' if iv > 12 else 'mempertahankan 12 bulan'
    return {
        'kondisi': kondisi,
        'temuan': temuan,
        'perhitungan': {
            'rasio_toleransi_pct': round(rasio * 100, 1),
            'laju_drift_pct_per_bln': round(drift * 100, 2),
            'proyeksi_70_mpe_bln': round(waktu_70, 1) if waktu_70 is not None else None,
            'periode_bln': int(round(per)),
            'interval_model_bln': iv,
        },
        'pembanding_ilac': {
            'konvensional': konv,
            'model': mdl,
            'searah': konv == mdl,
        }
    }
