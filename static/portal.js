(() => {
  const halaman = [...document.querySelectorAll("[data-page]")];
  const tautan = [...document.querySelectorAll("[data-nav]")];
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---- navigasi halaman statis ----
  function tampil() {
    const nama = (location.hash || "#beranda").slice(1);
    const aktif = halaman.some((h) => h.dataset.page === nama) ? nama : "beranda";
    halaman.forEach((h) => { h.hidden = h.dataset.page !== aktif; });
    tautan.forEach((a) => {
      if (a.dataset.nav === aktif) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
  }
  window.addEventListener("hashchange", tampil);
  tampil();

  // ---- tombol masuk Chatbot FAQ ----
  const drawer = document.getElementById("chat-drawer");
  const fab = document.getElementById("chat-toggle");
  const tutup = document.getElementById("chat-close");

  function buka() {
    drawer.hidden = false;
    fab.setAttribute("aria-expanded", "true");
    fab.hidden = true;
    const input = document.getElementById("input");
    if (input && !input.disabled) input.focus();
  }
  function tutupPanel() {
    drawer.hidden = true;
    fab.hidden = false;
    fab.setAttribute("aria-expanded", "false");
    fab.focus();
  }
  fab.addEventListener("click", buka);
  tutup.addEventListener("click", tutupPanel);
  document.querySelectorAll("[data-open-chat]").forEach((b) => b.addEventListener("click", buka));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !drawer.hidden) tutupPanel(); });

  // ---- kartu topik (klik -> buka chatbot dan langsung bertanya) ----
  const warna = window.WARNA_TOPIK || {};
  fetch("/api/info").then((r) => r.json()).then((info) => {
    const tiles = document.getElementById("tiles");
    info.topik.forEach((t) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "flex cursor-pointer flex-col gap-1 rounded-[20px] border border-(--tc)/30 bg-(--tc)/10 p-4 text-left text-ink transition hover:-translate-y-1.25 hover:-rotate-[.6deg] hover:bg-(--tc)/20 hover:shadow-xl hover:shadow-(--tc)/30";
      b.style.setProperty("--tc", warna[t.intent] || "#7c8cff");
      const ikon = (window.IKON_TOPIK || {})[t.intent] || "i-chat";
      const ti = document.createElement("span");
      ti.className = "mb-2 grid size-10 place-items-center rounded-[13px] bg-(--tc) text-white shadow-lg shadow-(--tc)/45";
      ti.innerHTML = '<svg class="ic"><use href="#' + ikon + '"/></svg>';
      const j = document.createElement("strong"); j.className = "text-[15px]"; j.textContent = t.label;
      const c = document.createElement("span"); c.className = "text-[12.5px] text-muted"; c.textContent = "\u201C" + t.contoh + "\u201D";
      b.append(ti, j, c);
      b.addEventListener("click", () => { buka(); window.dispatchEvent(new CustomEvent("tanya", { detail: t.contoh })); });
      tiles.appendChild(b);
    });
  }).catch(() => {});

  // ---- contoh percakapan yang mengetik sendiri (dekoratif) ----
  const demo = document.getElementById("demo-body");
  const contoh = [
    {"q": "min krs ku blm di acc pa", "tag": "KRS", "warna": warna.krs, "a": "Jika KRS belum di-ACC, silakan hubungi Dosen PA secara sopan untuk meminta validasi. Apabila Dosen PA berhalangan hingga mendekati tenggat, segera hubungi admin prodi."},
    {"q": "cara bayar ukt", "tag": "UKT", "warna": warna.ukt, "a": "Informasi tagihan, kanal pembayaran bank mitra, dan prosedur pengajuan penyesuaian UKT tersedia di laman resmi UKT UNP."},
    {"q": "rekomendasi warung bakso", "tag": null, "a": "Maaf, saya belum memahami pertanyaan itu. Silakan hubungi admin prodi."}
  ];
  const tidur = (ms) => new Promise((r) => setTimeout(r, ms));

  function bubble(kelas, teks) {
    const { m, b } = UI.pesan(kelas, teks || "");
    if (kelas.includes("typing")) UI.titikMengetik(b);
    demo.appendChild(m);
    return { m, b };
  }

  async function putar() {
    let i = 0;
    for (;;) {
      const s = contoh[i++ % contoh.length];
      demo.innerHTML = "";
      const u = bubble("user", "");
      u.b.classList.add(..."after:ml-0.5 after:inline-block after:h-[1em] after:w-0.5 after:animate-kedip after:bg-current after:align-[-2px] after:content-['']".split(" "));
      for (const ch of s.q) { u.b.textContent += ch; await tidur(42); }
      u.b.classList.remove(..."after:ml-0.5 after:inline-block after:h-[1em] after:w-0.5 after:animate-kedip after:bg-current after:align-[-2px] after:content-['']".split(" "));
      await tidur(300);
      const bt = bubble("bot typing", "");
      await tidur(900);
      bt.m.remove();
      const r = bubble(s.tag ? "bot" : "bot route", s.a);
      if (s.tag) {
        const meta = UI.wadahMeta();
        meta.appendChild(UI.tagTopik(s.tag, s.warna));
        r.m.appendChild(meta);
      }
      await tidur(3600);
    }
  }
  if (demo) {
    if (reduce) {
      const s = contoh[0];
      bubble("user", s.q);
      bubble("bot", s.a);
    } else {
      putar();
    }
  }
})();
