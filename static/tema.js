// Tema terang (bawaan) / gelap. Dipasang di <head> agar tidak berkedip saat halaman dimuat.
(function () {
  var KEY = "tema-chatbot";
  function baca() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function simpan(v) { try { localStorage.setItem(KEY, v); } catch (e) { /* abaikan */ } }
  document.documentElement.dataset.tema = baca() === "dark" ? "dark" : "light";
  document.addEventListener("DOMContentLoaded", function () {
    var b = document.getElementById("tema-btn");
    if (!b) return;
    function tampil() {
      var gelap = document.documentElement.dataset.tema === "dark";
      b.setAttribute("aria-pressed", gelap ? "true" : "false");
      var t = b.querySelector(".tema-teks");
      if (t) t.textContent = gelap ? "Mode terang" : "Mode gelap";
    }
    b.addEventListener("click", function () {
      var gelap = document.documentElement.dataset.tema === "dark";
      document.documentElement.dataset.tema = gelap ? "light" : "dark";
      simpan(gelap ? "light" : "dark");
      tampil();
    });
    tampil();
  });
})();
