"""Pelatihan dan evaluasi model tunggal XGBoost Regression (Revisi Seminar Hasil Bab IV.1).
Model utama: XGBoost Regression dengan pembanding garis dasar interval tetap 12 bulan.
Pembagian data: 80% latih / 20% uji berbasis grup alat (kolom split) + 5-Fold Cross Validation
berbasis grup alat pada data latih (kolom fold_cv) untuk penalaan hiperparameter dan early stopping.
Pemakaian: python train.py [--data ../dataset/dataset_kalibrasi_sintetis.csv] [--n-iter 30]"""
import argparse, json, os, time, joblib
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "2")
os.environ.setdefault("LOKY_MAX_CPU_COUNT", "2")
import numpy as np, pandas as pd
from scipy.stats import randint, uniform
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import PredefinedSplit, RandomizedSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from xgboost import XGBRegressor
from features import build, NUM, CAT, DRIFT_PAKAI, RAW

SEED = 42
N_JOBS = min(os.cpu_count() or 2, 4)


def prep():
    num = [('imp', SimpleImputer(strategy='median'))]
    return ColumnTransformer([('num', Pipeline(num), NUM), ('cat', OneHotEncoder(handle_unknown='ignore'), CAT)])


def metrik(y, p):
    e = p - y
    return dict(
        MAE=float(mean_absolute_error(y, p)),
        RMSE=float(np.sqrt(mean_squared_error(y, p))),
        MAPE=float(np.mean(np.abs(e) / y) * 100),
        R2=float(r2_score(y, p)),
        persen_terlalu_panjang=float((e > 0).mean() * 100),
        persen_terlalu_panjang_gt3bln=float((e > 3).mean() * 100),
        persen_terlalu_panjang_gt6bln=float((e > 6).mean() * 100),
        bias_rata2_bln=float(e.mean()),
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default=str(__import__('pathlib').Path(__file__).parent.parent / 'dataset' / 'dataset_kalibrasi_sintetis.csv'))
    ap.add_argument('--n-iter', type=int, default=30)
    ap.add_argument('--out', default='models')
    a = ap.parse_args()

    df = pd.read_csv(a.data)
    tr, te = df[df.split == 'latih'], df[df.split == 'uji']
    Xtr, ytr, Xte, yte = build(tr[RAW]), tr.interval_target_bln.values, build(te[RAW]), te.interval_target_bln.values
    folds = tr.fold_cv.values - 1
    ps = PredefinedSplit(test_fold=folds)
    print(f"latih {len(tr)} baris / uji {len(te)} baris / alat latih {tr.id_alat.nunique()}, uji {te.id_alat.nunique()}")

    t0 = time.time()
    est = Pipeline([('prep', prep()), ('m', XGBRegressor(random_state=SEED, n_jobs=N_JOBS, tree_method='hist'))])
    space = {
        'm__learning_rate': uniform(0.02, 0.28),
        'm__max_depth': randint(3, 9),
        'm__n_estimators': randint(100, 600),
        'm__subsample': uniform(0.6, 0.4),
        'm__colsample_bytree': uniform(0.6, 0.4),
        'm__reg_lambda': uniform(0.5, 9.5),
        'm__reg_alpha': uniform(0, 1),
    }

    s = RandomizedSearchCV(est, space, n_iter=a.n_iter, cv=ps, scoring='neg_mean_absolute_error', random_state=SEED, n_jobs=1, refit=False)
    s.fit(Xtr, ytr)
    params = {k: (v.item() if hasattr(v, 'item') else v) for k, v in s.best_params_.items()}
    best = clone(est).set_params(**params)

    # Penghentian dini memakai lipatan 5 sebagai validasi internal
    pp = prep().fit(Xtr[folds != 4])
    es = XGBRegressor(
        **{k[3:]: v for k, v in params.items() if k != 'm__n_estimators'},
        n_estimators=2000, early_stopping_rounds=30, random_state=SEED, n_jobs=N_JOBS, tree_method='hist',
    )
    es.fit(pp.transform(Xtr[folds != 4]), ytr[folds != 4], eval_set=[(pp.transform(Xtr[folds == 4]), ytr[folds == 4])], verbose=False)
    params['m__n_estimators'] = int(es.best_iteration) + 1
    best.set_params(m__n_estimators=params['m__n_estimators'])

    cv = []
    for f in range(5):
        m = clone(best).fit(Xtr[folds != f], ytr[folds != f])
        cv.append(mean_absolute_error(ytr[folds == f], m.predict(Xtr[folds == f])))

    best.fit(Xtr, ytr)
    pt = best.predict(Xte).clip(3, 36)
    pt_bulat = np.round(pt)

    imp = {k: float(v) for k, v in zip(best.named_steps['prep'].get_feature_names_out(), best.named_steps['m'].feature_importances_)}
    xgb_res = dict(
        parameter=params,
        cv_mae_rata2=float(np.mean(cv)),
        cv_mae_std=float(np.std(cv)),
        cv_mae_per_lipatan=[float(x) for x in cv],
        uji=metrik(yte, pt),
        uji_bulat=metrik(yte, pt_bulat),
        detik=round(time.time() - t0, 1),
        feature_importance_top10=dict(sorted(imp.items(), key=lambda kv: -kv[1])[:10]),
        porsi_importance_drift_dan_pemakaian=float(sum(v for k, v in imp.items() if k.split('__')[-1] in DRIFT_PAKAI)),
    )

    hasil = {
        'XGBoost': xgb_res,
        'Garis dasar tetap 12 bulan': dict(uji=metrik(yte, np.full(len(yte), 12.0))),
    }
    print(f"XGBoost            CV MAE {xgb_res['cv_mae_rata2']:.2f}±{xgb_res['cv_mae_std']:.2f}  uji MAE {xgb_res['uji']['MAE']:.2f} RMSE {xgb_res['uji']['RMSE']:.2f} MAPE {xgb_res['uji']['MAPE']:.1f}% R2 {xgb_res['uji']['R2']:.3f}")

    os.makedirs(a.out, exist_ok=True)
    joblib.dump(best, f"{a.out}/best_model.joblib")
    meta = dict(
        model_terbaik='XGBoost',
        kriteria_pemilihan='Model tunggal XGBoost Regression dengan penalaan 5-Fold Group CV pada data latih',
        dilatih=time.strftime('%Y-%m-%d %H:%M:%S'),
        data=a.data,
        n_latih=len(tr),
        n_uji=len(te),
        n_alat_latih=int(tr.id_alat.nunique()),
        n_alat_uji=int(te.id_alat.nunique()),
        fitur=NUM + CAT,
        hasil=hasil,
        catatan='Model XGBoost Regression dilatih menggunakan 16 fitur hasil rekayasa fitur (feature engineering) berbasis daftar komponen helikopter Mi-17V-5 (HA-5159) dan ground truth ambang 70% MPE (ILAC-G24 / OIML D 10).',
    )
    json.dump(meta, open(f"{a.out}/metrics.json", 'w', encoding='utf-8'), indent=2, ensure_ascii=False)
    pd.DataFrame([
        dict(model=k, **{m: v['uji'][m] for m in ['MAE', 'RMSE', 'MAPE', 'R2', 'persen_terlalu_panjang']}, cv_mae=v.get('cv_mae_rata2'))
        for k, v in hasil.items()
    ]).to_csv(f"{a.out}/perbandingan_model.csv", index=False)
    print("Model tersimpan:", f"{a.out}/best_model.joblib")


if __name__ == '__main__':
    main()
