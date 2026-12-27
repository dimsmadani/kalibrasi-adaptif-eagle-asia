/**
 * Login form, password visibility toggle, quick demo credentials, and logout.
 */
import { $, api } from "../api.js";
import { setToken } from "../state.js";

export function initAuth(onAuthenticated) {
  $("#pw_tog").onclick = () => {
    const pwd = $("#p");
    const show = pwd.type === "password";
    pwd.type = show ? "text" : "password";
    $("#pw_tog").textContent = show ? "Tutup" : "Lihat";
  };

  document.querySelectorAll(".demo-btn").forEach((btn) => {
    btn.onclick = () => {
      $("#u").value = btn.dataset.du;
      $("#p").value = btn.dataset.dp;
      $("#le").textContent = "";
      $("#l_go").focus();
    };
  });

  $("#lf").onsubmit = async (e) => {
    e.preventDefault();
    const username = $("#u").value.trim();
    const password = $("#p").value;
    if (!username || !password) {
      $("#le").textContent = "Nama pengguna dan kata sandi wajib diisi.";
      return;
    }
    $("#l_go").disabled = true;
    $("#le").textContent = "";
    try {
      const res = await api("/login", {
        method: "POST",
        body: { username, password },
      });
      setToken(res.token);
      $("#p").value = "";
      await onAuthenticated();
    } catch (err) {
      $("#le").textContent = err.message;
    } finally {
      $("#l_go").disabled = false;
    }
  };

  $("#out").onclick = () => {
    setToken(null);
    $("#app").hidden = true;
    $("#login").hidden = false;
    $("#u").focus();
  };
}
