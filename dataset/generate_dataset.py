"""
Pembangkit dataset SINTETIS riwayat kalibrasi (lampiran skripsi, Bab III.B).

Status data : SINTETIS. Nilai as-found, as-left, jam pakai, lingkungan, dan target
              dibangkitkan dari model degradasi di bawah. Bukan riwayat kalibrasi asli.
Bagian asli : hanya nama/jenis komponen, part no., referensi, dan interval TBO pabrikan
              yang diambil dari daftar komponen helikopter Mi-17V-5 HA-5159 (2020).

Pemakaian   : python generate_dataset.py <daftar_komponen.XLS> <folder_keluaran>
Reproduksi  : SEED tetap, hasil identik pada setiap eksekusi.
"""
import re, sys
import numpy as np
import pandas as pd

SEED, N_ALAT, TAHUN_REF = 42, 600, 2026
F = sys.argv[1] if len(sys.argv) > 1 else "daftar_komponen.XLS"
OUT = sys.argv[2] if len(sys.argv) > 2 else "."
SHEETS = ['Airframe & Related systems', 'Aircraft Equipment', 'Electronics',
          'Comp. not apply 2776', 'AC equip. not apply 2776']
COLS = ['no', 'passport', 'ref', 'desc', 'part', 'msn', 'md', 'sll', 'tsn', 'last',
        'overh', 'tbo', 'remain', 'due', 'status']

# ---- Parameter populasi (asumsi; sesuaikan dengan masukan personel teknis) ----
SHARE = {'Tekanan': .30, 'Suhu': .25, 'Kelistrikan': .25, 'Massa': .20}
SPEC = {  # rentang ukur, satuan, kelas akurasi (% rentang), laju drift dasar (fraksi MPE/bulan)
    'Tekanan':     dict(rg=[6, 10, 16, 25, 40, 100], sat='bar', cls=[0.5, 1.0, 1.6, 2.5], base=.042),
    'Suhu':        dict(rg=[100, 200, 400, 600],     sat='°C',  cls=[0.5, 1.0, 1.5],      base=.037),
    'Kelistrikan': dict(rg=[10, 50, 250, 600],       sat='A/V', cls=[0.5, 1.0, 1.5],      base=.031),
    'Massa':       dict(rg=[0.22, 6, 30, 300],       sat='kg',  cls=[0.05, 0.1, 0.2],     base=.050)}
MASSA_GENERIK = ['Timbangan analitik', 'Timbangan presisi', 'Timbangan lantai']
AMBANG = 0.7                      # ambang proyeksi drift = 70% MPE (margin keamanan)
BATAS = (3, 36)                   # batas interval (bulan)


def muat_daftar():
    out = []
    for s in SHEETS:
        d = pd.read_excel(F, engine="xlrd", sheet_name=s, header=None).iloc[4:, :15]
        d = d[d[3].notna() & d[0].notna() & (d[0].astype(str) != "Note:")].copy()
        d.columns = COLS
        d['sheet'] = s
        out.append(d)
    return pd.concat(out, ignore_index=True)


def jenis_dari(desc):
    u = str(desc).upper()
    if 'FUEL QUANTITY' in u: return 'Massa'
    if re.search(r'AMMETER|VOLTMETER|FREQUENCY', u): return 'Kelistrikan'
    if re.search(r'THERMO|TEMP', u) and re.search(r'GAUGE|INDICATOR|THERMOMETER|MEASURING|TRANSDUCER|METER', u) \
            and 'REGULATOR' not in u: return 'Suhu'
    if 'PRESS' in u and re.search(r'SENSOR|TRANSDUCER|GAUGE|PICK-UP|PICKUP', u): return 'Tekanan'
    return None


def tbo(x):
    m = re.match(r'\s*(\d+)\s*/\s*([\d.]+)', str(x))
    return (float(m.group(1)), float(m.group(2))) if m else (np.nan, np.nan)


def prototipe():
    a = muat_daftar()
    a['desc'] = a['desc'].astype(str).str.replace(r'\s+', ' ', regex=True).str.strip()
    a['jenis'] = a['desc'].map(jenis_dari)
    p = a[a['jenis'].notna()].copy()
    p[['tbo_jam', 'tbo_tahun']] = p['tbo'].apply(lambda x: pd.Series(tbo(x)))
    p['tahun_produksi'] = pd.to_datetime(p['md'], errors='coerce', dayfirst=True).dt.year
    return p[['sheet', 'ref', 'desc', 'part', 'jenis', 'tahun_produksi', 'tbo', 'tbo_jam', 'tbo_tahun', 'status']] \
        .reset_index(drop=True)


def bangkitkan(proto):
    rng = np.random.default_rng(SEED)
    jenis_list, probs = list(SHARE), list(SHARE.values())
    baris = []
    for i in range(1, N_ALAT + 1):
        j = rng.choice(jenis_list, p=probs); S = SPEC[j]
        # --- pilih prototipe nama alat ---
        kand = proto[proto.jenis == j]
        if j == 'Massa' and rng.random() < 0.75:
            nama, ref, part, asal, tbo_bln = rng.choice(MASSA_GENERIK), '', '', 'asumsi populasi', np.nan
        else:
            r = kand.iloc[int(rng.integers(len(kand)))]
            nama, ref, part, asal = r.desc.title(), r.ref, r.part, 'daftar komponen HA-5159'
            tbo_bln = r.tbo_tahun * 12 if pd.notna(r.tbo_tahun) else np.nan
        rg, cl = float(rng.choice(S['rg'])), float(rng.choice(S['cls']))
        mpe = cl / 100 * rg
        # --- karakter unit ---
        u0 = float(np.clip(rng.lognormal(np.log(180), 0.55), 5, 600))   # jam/bulan
        env = int(rng.choice([1, 2, 3, 4, 5], p=[.15, .25, .3, .2, .1]))
        ue = float(rng.lognormal(0, 0.3))                               # keragaman antarunit
        n_siklus, usia0, cum = int(rng.integers(3, 9)), float(rng.uniform(0.5, 6)), 0
        al_prev, af_prev = 0.05 * mpe, np.nan
        unit = []
        for k in range(1, n_siklus + 1):
            p = int(rng.choice([6, 12, 12, 12, 12, 18, 24]))
            u = float(np.clip(u0 * rng.lognormal(0, 0.2), 5, 600))
            cum += p
            usia = usia0 + cum / 12
            lingk = 0.6 + 0.2 * (env - 1)
            dasar = S['base'] * ue * (u / 200) ** 1.3 * lingk
            drift = dasar * (1 + 0.03 * (k - 1) + 0.02 * min(usia, 15)) * p * mpe * rng.lognormal(0, 0.3)
            af = min(al_prev + drift, 5 * mpe)   # batas kewajaran fisik: maks 5 x MPE
            al = float(rng.uniform(0.02, 0.12) * mpe)
            laju_next = dasar * (1 + 0.03 * k + 0.02 * min(usia, 15))   # kondisi periode berikut dianggap sama
            mentah = (AMBANG * mpe - al) / (laju_next * mpe)
            iv = int(np.clip(round(mentah), *BATAS))
            unit.append(dict(
                id_alat=f"SYN-{i:04d}", jenis_alat=j, nama_alat=nama, ref_komponen_asal=ref, part_no_asal=part,
                asal_prototipe=asal, rentang_ukur=rg, satuan=S['sat'], kelas_akurasi_pct=cl, mpe=mpe,
                usia_alat_thn=round(usia, 2), siklus_ke=k, periode_bln=p, jam_pakai_per_bln=round(u, 1), jam_pakai_periode=round(u * p, 1),
                indeks_lingkungan=env, as_left_sebelumnya=al_prev, as_found_sebelumnya=af_prev, as_found=af, as_left=al,
                drift_per_bln=(af - al_prev) / p, drift_norm_per_bln=(af - al_prev) / (p * mpe),
                rasio_toleransi=af / mpe, intensitas_norm=min(u / 400, 1), keparahan_lingkungan=env / 5,
                luar_toleransi=int(af > mpe), interval_baku_pabrikan_bln=tbo_bln,
                interval_target_bln=iv, target_dibatasi=int(iv != round(mentah))))
            al_prev, af_prev = al, af
        tahun = int(round(TAHUN_REF - (usia0 + cum / 12)))
        for d in unit: d['tahun_perolehan'] = tahun
        baris += unit
    df = pd.DataFrame(baris)
    df.insert(0, 'id_baris', range(1, len(df) + 1))
    for c in ['mpe', 'as_left_sebelumnya', 'as_found_sebelumnya', 'as_found', 'as_left']: df[c] = df[c].round(6)
    for c in ['drift_per_bln', 'drift_norm_per_bln', 'rasio_toleransi', 'intensitas_norm']: df[c] = df[c].round(5)
    return df


def bagi(df):
    """Split 80/20 berstrata jenis_alat, dikelompokkan per id_alat; fold_cv 1-5 pada data latih (0 = uji)."""
    rng = np.random.default_rng(SEED + 1); sp, fo = {}, {}
    for j, g in df.groupby('jenis_alat'):
        ids = list(g.id_alat.unique()); rng.shuffle(ids); nt = int(round(len(ids) * 0.8))
        for a in ids[nt:]: sp[a], fo[a] = 'uji', 0
        for k, a in enumerate(ids[:nt]): sp[a], fo[a] = 'latih', k % 5 + 1
    df['split'] = df.id_alat.map(sp); df['fold_cv'] = df.id_alat.map(fo)
    return df


if __name__ == "__main__":
    proto = prototipe()
    df = bagi(bangkitkan(proto))
    proto.to_csv(f"{OUT}/prototipe_asli.csv", index=False)
    df.to_csv(f"{OUT}/dataset_kalibrasi_sintetis.csv", index=False)
    print(len(proto), "prototipe;", df.id_alat.nunique(), "alat;", len(df), "baris")
