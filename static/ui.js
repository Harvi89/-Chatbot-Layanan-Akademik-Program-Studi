// Pembangun elemen bersama (chat penuh, panel portal, contoh percakapan). Semua gaya = kelas Tailwind.
// Catatan: Tailwind memindai berkas ini, jadi tulis nama kelas utuh (jangan disusun dari potongan string).
(() => {
  const WARNA_DEFAULT = "var(--accent)";

  const BUBBLE = {
    dasar: "rounded-[18px] border px-4 py-2.5 whitespace-pre-wrap wrap-anywhere",
    bot: "rounded-tl-md border-line bg-card shadow-sm shadow-brand/10",
    user: "rounded-tr-md border-transparent bg-linear-to-br from-brand to-brand-2 text-white shadow-lg shadow-brand/30",
    error: "rounded-tl-md border-err bg-transparent text-err",
    route: "rounded-tl-md border-warn-line bg-warn-bg",
    closed: "rounded-tl-md border-dashed border-line bg-transparent text-muted",
  };

  // kelas: "user", "bot", "bot error", "bot route", "bot closed", "bot typing"
  function pesan(kelas, isi) {
    const jenis = kelas.split(" ");
    const user = jenis[0] === "user";
    const m = document.createElement("div");
    m.className = "msg max-w-[min(640px,92%)] animate-masuk " + kelas + " " +
      (user
        ? "flex flex-col items-end gap-1.5 self-end"
        : "grid grid-cols-[32px_minmax(0,1fr)] gap-x-2.5 gap-y-1.5 *:not-first:col-start-2");
    if (!user) {
      const av = document.createElement("span");
      av.className = "bot-av size-8 self-start rounded-[11px]";
      av.setAttribute("aria-hidden", "true");
      m.appendChild(av);
    }
    const b = document.createElement("div");
    const varian = user ? BUBBLE.user : (BUBBLE[jenis[1]] || BUBBLE.bot);
    b.className = "bubble " + BUBBLE.dasar + " " + varian;
    if (jenis.includes("typing")) b.className += " inline-flex gap-1.25 px-4 py-3.75 w-fit";
    b.textContent = isi;
    m.appendChild(b);
    return { m, b };
  }

  function titikMengetik(b) {
    b.textContent = "";
    ["bg-brand", "bg-brand-2 [animation-delay:.15s]", "bg-brand-3 [animation-delay:.3s]"].forEach((k) => {
      const s = document.createElement("span");
      s.className = "size-1.75 animate-lompat rounded-full " + k;
      b.appendChild(s);
    });
  }

  function tagTopik(label, warna) {
    const t = document.createElement("span");
    t.className = "inline-flex items-center gap-1.5 rounded-full border border-(--tc)/40 bg-(--tc)/15 py-px pr-2.5 pl-2 font-bold text-[color-mix(in_srgb,var(--tc)_45%,var(--text))] before:size-1.75 before:rounded-full before:bg-(--tc) before:content-['']";
    t.style.setProperty("--tc", warna || WARNA_DEFAULT);
    t.textContent = label;
    return t;
  }

  function wadahMeta() {
    const meta = document.createElement("div");
    meta.className = "meta flex flex-wrap items-center gap-x-3 gap-y-1.5 px-0.5 text-xs text-muted";
    return meta;
  }

  // meter kecocokan: lebar isi = skor
  function meter(pct, warna) {
    const k = document.createElement("span");
    k.className = "inline-flex items-center gap-1.75";
    k.title = "Tingkat kecocokan pertanyaan dengan topik";
    k.style.setProperty("--tc", warna || WARNA_DEFAULT);
    const i = document.createElement("i");
    i.className = "block h-1.5 w-16 overflow-hidden rounded-[3px] bg-line";
    const b = document.createElement("b");
    b.className = "block h-full origin-left animate-isi rounded-[3px] bg-(--tc)";
    b.style.width = Math.max(4, Math.min(100, pct)) + "%";
    i.appendChild(b);
    k.append(i, "kecocokan " + pct + "%");
    return k;
  }

  const KELAS_LINK = "font-semibold text-brand-ink no-underline hover:underline";

  // blok "Rujukan" untuk jawaban RAG: potongan yang dipakai menjawab, dapat dibuka/tutup
  function rujukan(daftar) {
    const d = document.createElement("details");
    d.className = "group rounded-xl border border-line bg-card/60 text-xs text-muted open:bg-card";
    const s = document.createElement("summary");
    s.className = "flex cursor-pointer list-none items-center gap-1.5 px-3 py-1.5 font-semibold text-brand-ink select-none [&::-webkit-details-marker]:hidden";
    s.innerHTML = '<svg class="ic size-3.5"><use href="#i-book"/></svg><span></span>' +
      '<svg class="ic ml-auto size-3.5 transition-transform group-open:rotate-90" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6"/></svg>';
    s.querySelector("span").textContent = "Rujukan (" + daftar.length + ")";
    d.appendChild(s);
    const ul = document.createElement("ul");
    ul.className = "m-0 flex list-none flex-col gap-2 border-t border-line px-3 py-2.5";
    daftar.forEach((r) => {
      const li = document.createElement("li");
      li.className = "flex flex-col gap-0.5";
      const j = document.createElement("strong");
      j.className = "text-ink";
      j.textContent = r.judul + (r.berkas ? " · " + r.berkas : "");
      const c = document.createElement("span");
      c.className = "leading-snug";
      c.textContent = r.cuplikan;
      li.append(j, c);
      if (r.sumber) {
        const a = document.createElement("a");
        a.href = r.sumber; a.target = "_blank"; a.rel = "noopener"; a.textContent = "Buka sumber";
        a.className = KELAS_LINK + " w-fit";
        li.appendChild(a);
      }
      ul.appendChild(li);
    });
    d.appendChild(ul);
    return d;
  }

  const AKSI_DASAR = "cursor-pointer rounded-full border px-3.75 py-1.75 text-[13px] font-semibold transition hover:-translate-y-px";
  const AKSI = {
    biasa: AKSI_DASAR + " border-line bg-card text-ink hover:border-brand hover:bg-raised",
    primary: AKSI_DASAR + " border-transparent bg-linear-to-br from-brand to-brand-2 text-white shadow-md shadow-brand/30 hover:brightness-110",
  };

  window.UI = {
    pesan, titikMengetik, tagTopik, wadahMeta, meter, rujukan, KELAS_LINK, AKSI,
    // tombol topik cepat: "list" = sidebar halaman penuh, "chips" = panel portal
    tombolTopik(varian, warna) {
      const b = document.createElement("button");
      b.type = "button";
      b.style.setProperty("--tc", warna || WARNA_DEFAULT);
      b.className = varian === "chips"
        ? "w-auto cursor-pointer rounded-full border border-(--tc)/40 bg-(--tc)/10 py-1.25 pr-3.25 pl-2.75 text-[13px] font-semibold whitespace-nowrap text-ink transition hover:-translate-y-0.5 hover:bg-(--tc)/20"
        : "flex w-full cursor-pointer items-center gap-2.5 rounded-xl border-0 bg-transparent px-2.5 py-2 text-left text-sm font-medium text-ink transition before:size-2.5 before:shrink-0 before:rounded-full before:bg-(--tc) before:content-[''] hover:translate-x-0.5 hover:bg-(--tc)/15 max-[860px]:w-auto max-[860px]:rounded-full max-[860px]:border max-[860px]:border-line max-[860px]:px-3 max-[860px]:py-1.25 max-[860px]:whitespace-nowrap max-[860px]:text-[13px]";
      return b;
    },
  };
})();
