(() => {
  const el = (id) => document.getElementById(id);
  const log = el("pesan"), form = el("form"), input = el("input"), kirim = el("kirim"), hitung = el("hitung");
  const placeholderAwal = input.placeholder;
  const TEKS_IDLE = "Apakah Anda masih di sini? Ada yang bisa dibantu lagi?";
  const ALASAN = { pengguna: "ditutup oleh Anda", sensitif: "ditutup (topik sensitif)", auto: "ditutup otomatis" };

  let maxLen = 500, retensi = 90, cfg = { idle: 300, tutup: 60 };
  let sesiId = null, terkunci = false, idleTimer = null, tutupTimer = null, labels = {};

  // ---------- util ----------
  async function api(url, method = "GET", body) {
    const r = await fetch(url, { method, headers: { "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
    let d = {};
    try { d = await r.json(); } catch (e) { /* balasan bukan JSON */ }
    return { ok: r.ok, status: r.status, d };
  }

  function tambah(kelas, isi, wadah = log) {
    const m = document.createElement("div");
    m.className = "msg " + kelas;
    const b = document.createElement("div");
    b.className = "bubble";
    b.textContent = isi;
    m.appendChild(b);
    wadah.appendChild(m);
    wadah.scrollTop = wadah.scrollHeight;
    return m;
  }

  const IC_NAIK = '<svg class="ic" viewBox="0 0 24 24"><path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.3a2 2 0 0 0 2-1.7l1.4-9a2 2 0 0 0-2-2.3H14zM7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3"/></svg>';
  const IC_TURUN = '<svg class="ic" viewBox="0 0 24 24"><path d="M10 15v4a3 3 0 0 0 3 3l4-9V2H5.7a2 2 0 0 0-2 1.7l-1.4 9a2 2 0 0 0 2 2.3H10zM17 2h2.7A2.3 2.3 0 0 1 22 4v7a2.3 2.3 0 0 1-2.3 2H17"/></svg>';

  // jempol: rating jawaban (hanya intent dan nilai yang dikirim, tanpa teks dan tanpa identitas)
  function tambahRating(msg, intent) {
    const w = document.createElement("div");
    w.className = "rate";
    w.append("Membantu?");
    [[1, "naik", "Membantu", IC_NAIK], [-1, "turun", "Kurang membantu", IC_TURUN]].forEach(([nilai, kls, judul, svg]) => {
      const b = document.createElement("button");
      b.type = "button"; b.className = kls; b.title = judul; b.setAttribute("aria-label", judul);
      b.innerHTML = svg;
      b.addEventListener("click", () => {
        w.className = "rate selesai";
        w.textContent = "Terima kasih atas masukannya";
        api("/umpan-balik", "POST", { intent, nilai });
      });
      w.appendChild(b);
    });
    msg.appendChild(w);
  }

  function hapusAksi() { log.querySelectorAll(".actions").forEach((a) => a.remove()); }

  function aksi(msg, daftar) {
    const w = document.createElement("div");
    w.className = "actions";
    daftar.forEach(({ label, primary, fn }) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = label;
      if (primary) b.className = "primary";
      b.addEventListener("click", fn);
      w.appendChild(b);
    });
    msg.appendChild(w);
    log.scrollTop = log.scrollHeight;
  }

  function metaBot(msg, d, labelTopik) {
    const meta = document.createElement("div");
    meta.className = "meta";
    if (window.WARNA_TOPIK && window.WARNA_TOPIK[d.intent]) meta.style.setProperty("--tc", window.WARNA_TOPIK[d.intent]);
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
    if (d.rute_admin && d.kontak && !(d.tombol && d.tombol.length)) {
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

  // ---------- sesi: idle, auto-tutup, kunci ----------
  function hentikanTimer() { clearTimeout(idleTimer); clearTimeout(tutupTimer); }

  function jadwalIdle(detik) {
    hentikanTimer();
    if (terkunci) return;
    const t = detik == null ? cfg.idle : detik;
    idleTimer = setTimeout(cekStatus, t * 1000 + 400);
  }

  async function cekStatus() {
    if (terkunci || !sesiId) return;
    const { d } = await api("/sesi/status?sesi_id=" + sesiId);
    terapkan(d);
  }

  function terapkan(d) {
    if (d.status === "ditutup") { kunci(d.pesan_penutup); return; }
    if (d.status !== "aktif") return;
    if (d.menunggu) {
      tampilIdle();
      clearTimeout(tutupTimer);
      tutupTimer = setTimeout(cekStatus, (d.sisa_detik || 0) * 1000 + 400);
    } else {
      jadwalIdle(d.sisa_idle_detik);
    }
  }

  function tampilIdle(msgAda) {
    if (log.querySelector(".idle-prompt")) return;
    const m = msgAda || tambah("bot", TEKS_IDLE);
    m.classList.add("idle-prompt");
    aksi(m, [
      { label: "Ya, lanjut", primary: true, fn: lanjut },
      { label: "Tidak, selesai", fn: () => tutupSesi("pengguna") },
    ]);
  }

  async function lanjut() {
    hapusAksi();
    log.querySelectorAll(".idle-prompt").forEach((m) => m.classList.remove("idle-prompt"));
    const { ok, d } = await api("/sesi/lanjut", "POST", { sesi_id: sesiId });
    if (!ok) { if (d.status === "ditutup") kunci(d.pesan_penutup); return; }
    tambah("user", "Ya, lanjut");
    tambah("bot", d.respons);
    jadwalIdle();
  }

  async function tutupSesi(alasan) {
    hapusAksi();
    const { d } = await api("/sesi/tutup", "POST", { sesi_id: sesiId, alasan });
    kunci(d.pesan_penutup);
  }

  function kunci(teksPenutup) {
    terkunci = true;
    hentikanTimer();
    hapusAksi();
    log.querySelectorAll(".idle-prompt").forEach((m) => m.classList.remove("idle-prompt"));
    const m = tambah("bot closed", teksPenutup || "Percakapan ditutup. Terima kasih.");
    aksi(m, [{ label: "Mulai percakapan baru", primary: true, fn: mulaiBaru }]);
    input.disabled = true;
    kirim.disabled = true;
    input.placeholder = "Sesi ditutup. Mulai percakapan baru untuk bertanya lagi.";
  }

  async function mulaiBaru() {
    const { d } = await api("/sesi/baru", "POST");
    sesiId = d.sesi_id;
    terkunci = false;
    input.disabled = false;
    kirim.disabled = false;
    input.placeholder = placeholderAwal;
    log.innerHTML = "";
    sapa();
    input.focus();
    jadwalIdle();
  }

  function sapa() {
    tambah("bot", "Halo! Saya chatbot layanan akademik Prodi S1 Informatika. Tanyakan soal jadwal, KRS, UKT, cuti, skripsi, wisuda, dan topik akademik lain. Mohon jangan kirim NIM atau nomor HP.");
  }

  // ---------- kirim pesan ----------
  async function kirimPesan() {
    const teks = input.value.trim();
    if (!teks || kirim.disabled || terkunci) return;
    hapusAksi();
    log.querySelectorAll(".idle-prompt").forEach((m) => m.classList.remove("idle-prompt"));
    hentikanTimer();
    tambah("user", teks);
    input.value = ""; ubahTinggi(); updateHitung();
    kirim.disabled = true;
    const typing = tambah("bot typing", "");
    typing.querySelector(".bubble").innerHTML = "<span></span><span></span><span></span>";
    try {
      const body = { pesan: teks };
      if (sesiId) body.sesi_id = sesiId;
      const { ok, status, d } = await api("/chat", "POST", body);
      typing.remove();
      if (status === 409 && d.sesi_ditutup) { kunci(d.pesan_penutup); return; }
      if (!ok) {
        if (status === 404) sesiId = null;
        tambah("bot error", d.error || "Terjadi kesalahan. Coba lagi.");
        jadwalIdle();
        return;
      }
      sesiId = d.sesi_id;
      const m = tambah("bot" + (d.rute_admin ? " route" : ""), d.respons);
      metaBot(m, d, labels[d.intent]);
      if (d.intent !== "sensitif") tambahRating(m, d.intent);
      if (d.tombol && d.tombol.length) {
        const peta = {
          chat_admin: { label: "Chat Admin", primary: true, fn: () => window.open(d.chat_admin_url, "_blank", "noopener") },
          tutup: { label: "Tutup Percakapan", fn: () => tutupSesi("sensitif") },
        };
        aksi(m, d.tombol.map((t) => peta[t]).filter(Boolean));
      }
      jadwalIdle();
    } catch (e) {
      typing.remove();
      tambah("bot error", "Tidak dapat terhubung ke server. Periksa koneksi lalu coba lagi.");
      jadwalIdle();
    } finally {
      if (!terkunci) { kirim.disabled = false; input.focus(); }
    }
  }

  // ---------- inisialisasi ----------
  async function muat() {
    try {
      const info = await (await fetch("/api/info")).json();
      maxLen = info.max_len; retensi = info.retensi_hari;
      cfg = { idle: info.idle_detik, tutup: info.tutup_detik };
      input.maxLength = maxLen;
      const llmEl = el("llm-info"); if (llmEl) llmEl.hidden = !info.llm_aktif;
      const ul = el("topik") || document.createElement("ul");
      info.topik.forEach((t) => {
        labels[t.intent] = t.label;
        const li = document.createElement("li");
        const b = document.createElement("button");
        b.type = "button"; b.textContent = t.label;
        if (window.WARNA_TOPIK && window.WARNA_TOPIK[t.intent]) b.style.setProperty("--tc", window.WARNA_TOPIK[t.intent]);
        b.addEventListener("click", () => { if (terkunci) return; input.value = t.contoh; kirimPesan(); });
        li.appendChild(b); ul.appendChild(li);
      });
    } catch (e) { /* UI tetap jalan tanpa daftar topik */ }

    // pulihkan sesi aktif milik browser ini (mis. setelah halaman di-refresh)
    try {
      const { d } = await api("/sesi/status?muat=1");
      if (d.status === "aktif" && d.pesan && d.pesan.length) {
        sesiId = d.sesi_id;
        d.pesan.forEach((p) => tambah(p.peran === "user" ? "user" : "bot", p.teks));
        if (d.menunggu) {
          tampilIdle(log.lastElementChild);
          tutupTimer = setTimeout(cekStatus, (d.sisa_detik || 0) * 1000 + 400);
        } else {
          jadwalIdle(d.sisa_idle_detik);
        }
        return;
      }
    } catch (e) { /* mulai dari awal */ }
    sapa();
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

  // kartu topik di portal meminta chatbot langsung menjawab sebuah contoh pertanyaan
  window.addEventListener("tanya", async (e) => {
    if (!e.detail) return;
    if (terkunci) await mulaiBaru();
    input.value = e.detail;
    kirimPesan();
  });

  // ---------- riwayat (read-only), hanya ada di panel portal ----------
  const btnRiwayat = el("riwayat-btn"), panel = el("riwayat-panel"), isi = el("riwayat-isi"),
        judul = el("riwayat-judul"), kembali = el("riwayat-kembali"), areaChat = document.querySelector(".drawer .chat");

  function fmt(iso) {
    try { return new Date(iso).toLocaleString("id-ID", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }); }
    catch (e) { return iso; }
  }
  function statusTeks(s) { return s.status === "aktif" ? "Aktif" : "Ditutup" + (s.alasan ? ", " + (ALASAN[s.alasan] || s.alasan) : ""); }

  function tampilkanChat() { panel.hidden = true; areaChat.hidden = false; btnRiwayat.setAttribute("aria-expanded", "false"); input.focus(); }

  async function daftarRiwayat() {
    judul.textContent = "Riwayat percakapan";
    kembali.textContent = "Kembali ke percakapan";
    kembali.onclick = tampilkanChat;
    isi.innerHTML = "";
    const { d } = await api("/riwayat");
    const info = document.createElement("p");
    info.className = "r-info";
    info.textContent = "Riwayat hanya bisa dibaca, dikenali dari browser ini (tanpa login), dan dihapus otomatis setelah " + (d.retensi_hari || retensi) + " hari.";
    isi.appendChild(info);
    if (!d.sesi || !d.sesi.length) {
      const p = document.createElement("p");
      p.className = "r-kosong";
      p.textContent = "Belum ada percakapan.";
      isi.appendChild(p);
      return;
    }
    const ul = document.createElement("ul");
    ul.className = "r-list";
    d.sesi.forEach((s) => {
      const li = document.createElement("li");
      const b = document.createElement("button");
      b.type = "button";
      const t = document.createElement("span");
      t.className = "r-judul";
      t.textContent = s.judul || "Percakapan tanpa teks tersimpan";
      const m = document.createElement("span");
      m.className = "r-meta";
      m.textContent = fmt(s.mulai) + ", " + s.jumlah_pertanyaan + " pertanyaan, " + statusTeks(s);
      b.append(t, m);
      b.addEventListener("click", () => detailRiwayat(s.id));
      li.appendChild(b);
      ul.appendChild(li);
    });
    isi.appendChild(ul);
  }

  async function detailRiwayat(id) {
    const { ok, d } = await api("/riwayat/" + id);
    if (!ok) return;
    judul.textContent = "Percakapan " + fmt(d.sesi.mulai);
    kembali.textContent = "Semua riwayat";
    kembali.onclick = daftarRiwayat;
    isi.innerHTML = "";
    const banner = document.createElement("p");
    banner.className = "r-banner";
    banner.textContent = d.sesi.status === "aktif"
      ? "Sesi ini masih aktif. Kembali ke percakapan untuk melanjutkan."
      : "Sesi ini sudah ditutup (" + statusTeks(d.sesi).replace("Ditutup, ", "") + "). Hanya bisa dibaca, tidak bisa dilanjutkan.";
    isi.appendChild(banner);
    const wadah = document.createElement("div");
    wadah.className = "r-pesan";
    d.pesan.forEach((p) => tambah(p.peran === "user" ? "user" : "bot", p.teks, wadah));
    isi.appendChild(wadah);
  }

  if (btnRiwayat && panel) {
    btnRiwayat.addEventListener("click", () => {
      if (!panel.hidden) { tampilkanChat(); return; }
      areaChat.hidden = true; panel.hidden = false;
      btnRiwayat.setAttribute("aria-expanded", "true");
      daftarRiwayat();
    });
  }
})();
