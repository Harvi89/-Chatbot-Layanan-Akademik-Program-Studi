(() => {
  const el = (id) => document.getElementById(id);
  const log = el("pesan"), form = el("form"), input = el("input"), kirim = el("kirim"), hitung = el("hitung");
  let maxLen = 500;

  function tambah(kelas, isi) {
    const m = document.createElement("div");
    m.className = "msg " + kelas;
    const b = document.createElement("div");
    b.className = "bubble";
    b.textContent = isi;
    m.appendChild(b);
    log.appendChild(m);
    log.scrollTop = log.scrollHeight;
    return m;
  }

  function metaBot(msg, d, labelTopik) {
    const meta = document.createElement("div");
    meta.className = "meta";
    if (labelTopik && !d.fallback && d.intent !== "sensitif") {
      const t = document.createElement("span");
      t.className = "topic-tag";
      t.textContent = labelTopik;
      meta.appendChild(t);
      const pct = Math.round(d.skor * 100);
      const k = document.createElement("span");
      k.className = "meter";
      k.setAttribute("title", "Tingkat kecocokan pertanyaan dengan topik");
      k.innerHTML = '<i><b style="width:' + Math.max(4, Math.min(100, pct)) + '%"></b></i>kecocokan ' + pct + "%";
      meta.appendChild(k);
    }
    if (d.sumber) {
      const a = document.createElement("a");
      a.href = d.sumber; a.target = "_blank"; a.rel = "noopener"; a.textContent = "Sumber";
      meta.appendChild(a);
    }
    if (d.diperbarui) {
      const s = document.createElement("span");
      s.textContent = "Diperbarui " + d.diperbarui;
      meta.appendChild(s);
    }
    if (d.rute_admin && d.kontak) {
      const s = document.createElement("span");
      s.className = "admin-note";
      s.append("Hubungi admin: ");
      const a = document.createElement("a");
      a.href = "mailto:" + d.kontak; a.textContent = d.kontak;
      s.appendChild(a);
      meta.appendChild(s);
    }
    if (meta.childNodes.length) msg.appendChild(meta);
  }

  let labels = {};
  async function muat() {
    try {
      const info = await (await fetch("/api/info")).json();
      maxLen = info.max_len;
      input.maxLength = maxLen;
      el("llm-info").hidden = !info.llm_aktif;
      const ul = el("topik");
      info.topik.forEach((t) => {
        labels[t.intent] = t.label;
        const li = document.createElement("li");
        const b = document.createElement("button");
        b.type = "button"; b.textContent = t.label;
        b.addEventListener("click", () => { input.value = t.contoh; kirimPesan(); });
        li.appendChild(b); ul.appendChild(li);
      });
    } catch (e) { /* UI tetap jalan tanpa daftar topik */ }
    tambah("bot", "Halo! Saya chatbot layanan akademik Prodi S1 Informatika. Tanyakan soal jadwal, KRS, UKT, cuti, skripsi, wisuda, dan topik lain di samping. Mohon jangan kirim NIM atau nomor HP.");
  }

  async function kirimPesan() {
    const teks = input.value.trim();
    if (!teks || kirim.disabled) return;
    tambah("user", teks);
    input.value = ""; ubahTinggi(); updateHitung();
    kirim.disabled = true;
    const typing = tambah("bot typing", "");
    typing.querySelector(".bubble").innerHTML = "<span></span><span></span><span></span>";
    try {
      const r = await fetch("/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ pesan: teks }) });
      const d = await r.json();
      typing.remove();
      if (!r.ok) { tambah("bot error", d.error || "Terjadi kesalahan. Coba lagi."); return; }
      const m = tambah("bot" + (d.rute_admin ? " route" : ""), d.respons);
      metaBot(m, d, labels[d.intent]);
    } catch (e) {
      typing.remove();
      tambah("bot error", "Tidak dapat terhubung ke server. Periksa koneksi lalu coba lagi.");
    } finally {
      kirim.disabled = false; input.focus();
    }
  }

  function ubahTinggi() { input.style.height = "auto"; input.style.height = Math.min(input.scrollHeight, 140) + "px"; }
  function updateHitung() {
    const n = input.value.length;
    hitung.textContent = n > maxLen * 0.8 ? n + "/" + maxLen : "";
    hitung.classList.toggle("near", n > maxLen * 0.9);
  }

  form.addEventListener("submit", (e) => { e.preventDefault(); kirimPesan(); });
  input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); kirimPesan(); } });
  input.addEventListener("input", () => { ubahTinggi(); updateHitung(); });
  muat();
})();
