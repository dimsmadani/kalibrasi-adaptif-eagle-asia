"""Isi basis data dengan 12 alat dan riwayat kalibrasi SINTETIS dari dataset (untuk demonstrasi).
Dijalankan lewat API sendiri agar seluruh validasi, prediksi, dan penyimpanan teruji. Pakai: python seed_demo.py"""
import datetime as dt, random, sys
import pandas as pd
from fastapi.testclient import TestClient
import api

cl = TestClient(api.app); rng = random.Random(7)
tok = cl.post('/api/login', json={'username': 'penyelia', 'password': 'penyelia123'}).json()['token']
H = {'Authorization': 'Bearer ' + tok}
d = pd.read_csv(__import__('pathlib').Path(__file__).parent.parent / 'dataset' / 'dataset_kalibrasi_sintetis.csv')
PEL = ['Unit Operasional A', 'Unit Operasional B', 'Laboratorium Kalibrasi C']
ids = [i for j in ['Tekanan', 'Suhu', 'Kelistrikan', 'Massa'] for i in rng.sample(sorted(d[d.jenis_alat == j].id_alat.unique()), 3)]
for n, aid in enumerate(ids):
    g = d[d.id_alat == aid].sort_values('siklus_ke'); r = g.iloc[0]
    res = cl.post('/api/alat', headers=H, json=dict(id=aid, nama=r.nama_alat, jenis=r.jenis_alat, pelanggan=PEL[n % 3], rentang_ukur=r.rentang_ukur, satuan=r.satuan,
        kelas_akurasi_pct=r.kelas_akurasi_pct, tahun_perolehan=int(r.tahun_perolehan), indeks_lingkungan=int(r.indeks_lingkungan), jam_pakai_per_bln=float(g.jam_pakai_per_bln.mean())))
    if res.status_code == 409: print(aid, 'sudah ada, dilewati'); continue
    res.raise_for_status()
    selesai = dt.date.today() - dt.timedelta(days=rng.randint(30, 420))
    tgl = api.add_months(selesai, -int(g.periode_bln.sum()))
    for _, c in g.iterrows():
        tgl = api.add_months(tgl, int(c.periode_bln))
        body = dict(tanggal=tgl.isoformat(), as_found=c.as_found, as_left=c.as_left, periode_bln=int(c.periode_bln),
                    jam_pakai_per_bln=float(c.jam_pakai_per_bln), indeks_lingkungan=int(c.indeks_lingkungan))
        if c.siklus_ke == 1: body['as_left_sebelumnya'] = c.as_left_sebelumnya
        cl.post(f'/api/alat/{aid}/kalibrasi', headers=H, json=body).raise_for_status()
    print(aid, r.jenis_alat, len(g), 'siklus')
print('Selesai.', len(cl.get('/api/jadwal', headers=H).json()), 'alat terjadwal')
