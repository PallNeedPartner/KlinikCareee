// Peningkatan sisi klien. File ini TIDAK boleh berisi secret/API key.
document.addEventListener("DOMContentLoaded", () => {
  // Toast: klik untuk menutup, hilang otomatis
  document.querySelectorAll("[data-dismiss]").forEach((el) => {
    el.addEventListener("click", () => el.remove());
    if (el.hasAttribute("data-autohide")) setTimeout(() => el.remove(), 5000);
  });

  // Toggle generik (menu mobile / sidebar)
  document.querySelectorAll("[data-toggle]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = document.querySelector(btn.dataset.toggle);
      if (!target) return;
      const cls = btn.dataset.toggleClass || "hidden";
      target.classList.toggle(cls);
      if (target.id === "sidebar") {
        document.getElementById("sidebarOverlay")?.classList.toggle("hidden", target.classList.contains(cls));
      }
    });
  });


  // Sidebar dashboard: desktop = ciutkan ke ikon (tersimpan), mobile = laci geser
  (() => {
    const sidebar = document.getElementById("sidebar");
    if (!sidebar) return;
    const overlay = document.querySelector("[data-sb-overlay]");
    const root = document.documentElement;
    const buttons = document.querySelectorAll("[data-sb-toggle]");
    const isDesktop = () => window.matchMedia("(min-width: 1024px)").matches;
    const sync = () => {
      const open = isDesktop() ? !root.classList.contains("sb-collapsed") : !sidebar.classList.contains("-translate-x-full");
      buttons.forEach((b) => b.setAttribute("aria-expanded", String(open)));
    };
    const closeDrawer = () => { sidebar.classList.add("-translate-x-full"); overlay?.classList.add("hidden"); sync(); };
    buttons.forEach((b) => b.addEventListener("click", () => {
      if (isDesktop()) {
        const collapsed = root.classList.toggle("sb-collapsed");
        try { localStorage.setItem("kc-sidebar", collapsed ? "collapsed" : "open"); } catch (_) {}
      } else {
        const hidden = sidebar.classList.toggle("-translate-x-full");
        overlay?.classList.toggle("hidden", hidden);
      }
      sync();
    }));
    overlay?.addEventListener("click", closeDrawer);
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !isDesktop()) closeDrawer(); });
    window.addEventListener("resize", () => { if (isDesktop()) { overlay?.classList.add("hidden"); sidebar.classList.add("-translate-x-full"); } sync(); });
    sync();
  })();

  // Dropdown <details>: tutup bila klik di luar / tekan Esc
  const dropdowns = document.querySelectorAll("details[data-dropdown]");
  document.addEventListener("click", (e) => dropdowns.forEach((d) => { if (!d.contains(e.target)) d.open = false; }));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") dropdowns.forEach((d) => (d.open = false)); });

  // Stepper jumlah
  document.querySelectorAll("[data-qty]").forEach((box) => {
    const input = box.querySelector("input");
    const min = +input.min || 1, max = +input.max || 10;
    box.querySelectorAll("[data-step]").forEach((b) => b.addEventListener("click", () => {
      input.value = Math.min(max, Math.max(min, (+input.value || min) + +b.dataset.step));
      if (box.hasAttribute("data-autosubmit")) input.form.submit();
    }));
  });

  // Countdown batas pembayaran
  document.querySelectorAll("[data-countdown]").forEach((el) => {
    const end = new Date(el.dataset.countdown).getTime();
    const tick = () => {
      const s = Math.max(0, Math.floor((end - Date.now()) / 1000));
      el.textContent = [Math.floor(s / 3600), Math.floor((s % 3600) / 60), s % 60].map((n) => String(n).padStart(2, "0")).join(":");
      if (s === 0) { clearInterval(t); location.reload(); }
    };
    const t = setInterval(tick, 1000); tick();
  });

  // Salin teks
  document.querySelectorAll("[data-copy]").forEach((b) => b.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(b.dataset.copy); const o = b.textContent; b.textContent = "Tersalin ✓"; setTimeout(() => (b.textContent = o), 1500); } catch (_) {}
  }));

  // Carousel banner otomatis
  document.querySelectorAll("[data-carousel]").forEach((root) => {
    const slides = [...root.querySelectorAll("[data-slide]")];
    const dots = [...root.querySelectorAll("[data-dot]")];
    if (!slides.length) return;
    const delay = +root.dataset.interval || 5500;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let i = 0, timer = null;
    const show = (n) => {
      i = (n + slides.length) % slides.length;
      slides.forEach((s, k) => { s.classList.toggle("is-active", k === i); s.setAttribute("aria-hidden", k !== i); });
      dots.forEach((d, k) => d.classList.toggle("is-active", k === i));
    };
    const stop = () => { clearInterval(timer); timer = null; };
    const play = () => { if (reduce || slides.length < 2) return; stop(); timer = setInterval(() => show(i + 1), delay); };
    root.querySelector("[data-prev]")?.addEventListener("click", () => { show(i - 1); play(); });
    root.querySelector("[data-next]")?.addEventListener("click", () => { show(i + 1); play(); });
    dots.forEach((d, k) => d.addEventListener("click", () => { show(k); play(); }));
    root.addEventListener("mouseenter", stop); root.addEventListener("mouseleave", play);
    root.addEventListener("focusin", stop); root.addEventListener("focusout", play);
    document.addEventListener("visibilitychange", () => (document.hidden ? stop() : play()));
    let x0 = null;
    root.addEventListener("touchstart", (e) => { x0 = e.touches[0].clientX; stop(); }, { passive: true });
    root.addEventListener("touchend", (e) => {
      if (x0 !== null) { const dx = e.changedTouches[0].clientX - x0; if (Math.abs(dx) > 40) show(i + (dx < 0 ? 1 : -1)); }
      x0 = null; play();
    });
    root.addEventListener("keydown", (e) => { if (e.key === "ArrowLeft") { show(i - 1); play(); } if (e.key === "ArrowRight") { show(i + 1); play(); } });
    show(0); play();
  });

  // Filter kategori produk (beranda)
  const tabs = document.querySelectorAll("[data-filter]");
  if (tabs.length) {
    const cards = document.querySelectorAll("#productGrid [data-cat]");
    tabs.forEach((t) => t.addEventListener("click", () => {
      tabs.forEach((x) => { const on = x === t; x.classList.toggle("bg-teal", on); x.classList.toggle("text-white", on); x.classList.toggle("bg-white", !on); x.classList.toggle("text-slate-600", !on); });
      cards.forEach((c) => (c.style.display = !t.dataset.filter || c.dataset.cat === t.dataset.filter ? "" : "none"));
    }));
  }
});
