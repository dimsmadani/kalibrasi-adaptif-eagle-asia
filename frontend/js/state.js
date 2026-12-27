/**
 * Centralized UI state store for Aplikasi Kalibrasi Adaptif.
 */
export const state = {
  token: sessionStorage.getItem("t"),
  me: null,
  jadwal: [],
  diag: null,
  alat: [],
  katalog: [],
  pelanggan: [],
  evalData: null,
  activeKpi: "",
  activeDiagKpi: "",
  openDiagId: "",
};

export function setToken(token) {
  state.token = token;
  if (token) {
    sessionStorage.setItem("t", token);
  } else {
    sessionStorage.removeItem("t");
  }
}
