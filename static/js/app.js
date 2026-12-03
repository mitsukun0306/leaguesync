/* LeagueSync — 画面の動き（ライブラリなしの素の JavaScript） */
(() => {
  "use strict";
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  document.addEventListener("DOMContentLoaded", () => {
    /* --- ヘッダー：スクロールしたら影を付ける ---------------------------- */
    const header = document.querySelector(".site-header");
    const progress = document.querySelector(".scroll-progress");
    const supportsScrollTimeline = CSS.supports("animation-timeline: scroll()");
    const onScroll = () => {
      header?.classList.toggle("is-scrolled", window.scrollY > 8);
      if (progress && !supportsScrollTimeline) {
        const max = document.documentElement.scrollHeight - window.innerHeight;
        progress.style.setProperty("--scroll", max > 0 ? window.scrollY / max : 0);
      }
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();

    /* --- スマホのメニュー開閉 ------------------------------------------- */
    const toggle = document.querySelector(".nav-toggle");
    const nav = document.getElementById("site-nav");
    toggle?.addEventListener("click", () => {
      const open = toggle.getAttribute("aria-expanded") !== "true";
      toggle.setAttribute("aria-expanded", String(open));
      toggle.setAttribute("aria-label", open ? "メニューを閉じる" : "メニューを開く");
      nav.classList.toggle("is-open", open);
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && nav?.classList.contains("is-open")) toggle.click();
    });

    /* --- スクロールで要素をふわっと出す（IntersectionObserver） ---------- */
    const reveals = document.querySelectorAll(".reveal");
    if ("IntersectionObserver" in window && !reduceMotion) {
      const io = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            io.unobserve(entry.target);
          }
        });
      }, { threshold: 0.12, rootMargin: "0px 0px -40px 0px" });
      reveals.forEach((el) => io.observe(el));
    } else {
      reveals.forEach((el) => el.classList.add("is-visible"));
    }

    /* --- 数字のカウントアップ ------------------------------------------- */
    const counters = document.querySelectorAll("[data-count]");
    const countUp = (el) => {
      const target = parseInt(el.dataset.count, 10);
      if (Number.isNaN(target) || reduceMotion || target === 0) return;
      const start = performance.now();
      const duration = 1200;
      const tick = (now) => {
        const t = Math.min((now - start) / duration, 1);
        const eased = 1 - Math.pow(1 - t, 4);
        el.textContent = Math.round(target * eased);
        if (t < 1) requestAnimationFrame(tick);
      };
      el.textContent = "0";
      requestAnimationFrame(tick);
    };
    if ("IntersectionObserver" in window) {
      const cio = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) { countUp(entry.target); cio.unobserve(entry.target); }
        });
      }, { threshold: 0.5 });
      counters.forEach((el) => cio.observe(el));
    }

    /* --- カードのスポットライト（マウス位置を CSS 変数へ） --------------- */
    document.querySelectorAll(".spotlight").forEach((card) => {
      card.addEventListener("pointermove", (e) => {
        const r = card.getBoundingClientRect();
        card.style.setProperty("--mx", `${e.clientX - r.left}px`);
        card.style.setProperty("--my", `${e.clientY - r.top}px`);
      });
    });

    /* --- 3D チルト ------------------------------------------------------ */
    if (!reduceMotion && window.matchMedia("(hover: hover)").matches) {
      document.querySelectorAll(".tilt").forEach((el) => {
        el.addEventListener("pointermove", (e) => {
          const r = el.getBoundingClientRect();
          const x = (e.clientX - r.left) / r.width - 0.5;
          const y = (e.clientY - r.top) / r.height - 0.5;
          el.style.transform = `rotateY(${x * 14}deg) rotateX(${-y * 14}deg) translateY(-4px)`;
        });
        el.addEventListener("pointerleave", () => { el.style.transform = ""; });
      });
    }

    /* --- ボタンの波紋 --------------------------------------------------- */
    document.addEventListener("pointerdown", (e) => {
      const btn = e.target.closest(".btn");
      if (!btn || reduceMotion) return;
      const r = btn.getBoundingClientRect();
      const ripple = document.createElement("span");
      ripple.className = "ripple";
      ripple.style.left = `${e.clientX - r.left}px`;
      ripple.style.top = `${e.clientY - r.top}px`;
      btn.appendChild(ripple);
      ripple.addEventListener("animationend", () => ripple.remove());
    });

    /* --- トースト通知：閉じる・自動で消す ------------------------------- */
    document.querySelectorAll(".toast").forEach((toast, i) => {
      const close = () => {
        toast.classList.add("is-leaving");
        toast.addEventListener("animationend", () => toast.remove(), { once: true });
      };
      toast.querySelector(".toast-close")?.addEventListener("click", close);
      setTimeout(close, 5000 + i * 600);
    });

    /* --- 大会一覧：形式で絞り込み --------------------------------------- */
    document.querySelectorAll(".filter-bar .chip").forEach((chip, _, chips) => {
      chip.addEventListener("click", () => {
        chips.forEach((c) => { c.classList.toggle("is-active", c === chip); c.setAttribute("aria-pressed", String(c === chip)); });
        const kind = chip.dataset.filter;
        document.querySelectorAll("[data-kind]").forEach((card) => {
          card.classList.toggle("is-hidden", kind !== "all" && card.dataset.kind !== kind);
        });
      });
    });

    /* --- 名前で絞り込み（チーム・選手一覧） ----------------------------- */
    document.querySelectorAll("[data-search]").forEach((input) => {
      const items = document.querySelectorAll(input.dataset.search);
      input.addEventListener("input", () => {
        const q = input.value.trim().toLowerCase();
        items.forEach((item) => {
          const text = (item.dataset.searchItem || item.textContent).toLowerCase();
          item.classList.toggle("is-hidden", q !== "" && !text.includes(q));
        });
      });
    });

    /* --- 表の並べ替え（見出しクリック） --------------------------------- */
    document.querySelectorAll("table.sortable").forEach((table) => {
      const headers = table.querySelectorAll("th[data-sort]");
      headers.forEach((th) => {
        th.tabIndex = 0;
        const sort = () => {
          const index = [...th.parentNode.children].indexOf(th);
          const asc = th.getAttribute("aria-sort") !== "ascending";
          headers.forEach((h) => h.removeAttribute("aria-sort"));
          th.setAttribute("aria-sort", asc ? "ascending" : "descending");
          const tbody = table.tBodies[0];
          const rows = [...tbody.rows].filter((r) => r.cells.length > 1);
          const val = (row) => row.cells[index].textContent.trim();
          rows.sort((a, b) => {
            let x = val(a), y = val(b);
            if (th.dataset.sort === "num") { x = parseFloat(x) || 0; y = parseFloat(y) || 0; return asc ? x - y : y - x; }
            return asc ? x.localeCompare(y, "ja") : y.localeCompare(x, "ja");
          });
          rows.forEach((r) => tbody.appendChild(r));
        };
        th.addEventListener("click", sort);
        th.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); sort(); } });
      });
    });

    /* --- 試合入力：得点の ＋／− ボタン ---------------------------------- */
    document.querySelectorAll(".stepper").forEach((stepper) => {
      const input = stepper.querySelector("input");
      stepper.querySelectorAll(".step").forEach((btn) => {
        btn.addEventListener("click", () => {
          const current = parseInt(input.value, 10);
          const next = Math.max(0, (Number.isNaN(current) ? -1 : current) + Number(btn.dataset.step));
          input.value = Number.isNaN(current) && btn.dataset.step === "-1" ? "" : next;
          input.classList.remove("score-bump");
          void input.offsetWidth; // アニメーションをやり直すため
          input.classList.add("score-bump");
          input.dispatchEvent(new Event("change", { bubbles: true }));
        });
      });
    });

    /* --- 大会ページ：今見ている項目のタブを光らせる --------------------- */
    const tabs = document.querySelectorAll(".section-tabs a");
    if (tabs.length && "IntersectionObserver" in window) {
      const map = new Map([...tabs].map((a) => [a.getAttribute("href").slice(1), a]));
      const sio = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            tabs.forEach((a) => a.classList.remove("is-active"));
            map.get(entry.target.id)?.classList.add("is-active");
          }
        });
      }, { rootMargin: "-45% 0px -50% 0px" });
      map.forEach((_, id) => { const sec = document.getElementById(id); if (sec) sio.observe(sec); });
      tabs[0].classList.add("is-active");
    }
  });
})();
