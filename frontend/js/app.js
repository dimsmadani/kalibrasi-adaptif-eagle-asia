/**
 * Application entrypoint: wires theme, auth, RBAC navigation, and modular views.
 */
import { $, api, VIEWS } from "./api.js";
import { state, setToken } from "./state.js";
import { initTheme } from "./components/theme.js";
import { initAuth } from "./components/auth.js";
import { initJadwalView, loadJadwal } from "./views/jadwal.js";
import { initDiagnosisView, loadDiag } from "./views/diagnosis.js";
import { initCatatView, loadCatat } from "./views/catat.js";
import { initAlatView, loadAlatTab } from "./views/alat.js";
import { loadLaporan } from "./views/laporan.js";
import { loadModel } from "./views/model.js";
import { initEvaluasiView, loadEval } from "./views/evaluasi.js";

function showView(viewId, opts = {}) {
  document.querySelectorAll("main > section").forEach((sec) => {
    sec.hidden = sec.id !== "v-" + viewId;
  });
  document.querySelectorAll("#nav button").forEach((btn) => {
    const on = btn.dataset.v === viewId;
    btn.classList.toggle("on", on);
    btn.setAttribute("aria-selected", on ? "true" : "false");
  });

  const loaders = {
    jadwal: loadJadwal,
    diag: loadDiag,
    catat: () => loadCatat(opts.alatId),
    alat: loadAlatTab,
    lap: loadLaporan,
    model: loadModel,
    uji: loadEval,
  };
  if (loaders[viewId]) loaders[viewId]();
}

async function enterApp() {
  try {
    state.me = await api("/me");
  } catch {
    setToken(null);
    return;
  }
  $("#login").hidden = true;
  $("#app").hidden = false;
  $("#who").textContent = `${state.me.nama} · ${state.me.peran}`;
  $("#nav").innerHTML = Object.entries(VIEWS)
    .filter(([, cfg]) => cfg[1].includes(state.me.peran))
    .map(([key, cfg]) => `<button type="button" role="tab" data-v="${key}" aria-selected="false">${cfg[0]}</button>`)
    .join("");
  showView("jadwal");
}

function bootstrap() {
  initTheme();
  initAuth(enterApp);
  initJadwalView(showView);
  initDiagnosisView();
  initCatatView();
  initAlatView();
  initEvaluasiView();

  $("#nav").onclick = (e) => {
    const btn = e.target.closest("button[data-v]");
    if (btn) showView(btn.dataset.v);
  };

  if (state.token) {
    enterApp();
  }
}

bootstrap();
