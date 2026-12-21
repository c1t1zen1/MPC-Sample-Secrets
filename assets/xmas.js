/* MPC SAMPLE // SECRET GUIDEBOOK BIBLE: holiday edition (front page only).
   Runs from Dec 1 to Jan 6 in the visitor's own time zone, then switches itself off.
   Force it on or off for testing with ?xmas=1 or ?xmas=0.
   Snow and lights respect prefers-reduced-motion; the SNOW button is remembered per browser. */
(function () {
  "use strict";
  const q = new URLSearchParams(location.search).get("xmas");
  const now = new Date(), m = now.getMonth(), d = now.getDate();
  const inSeason = (m === 11) || (m === 0 && d <= 6);
  if (q === "0" || (!inSeason && q !== "1")) return;

  const hero = document.querySelector(".hero");
  if (!hero) return;
  document.body.classList.add("xmas");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  };

  /* ---- ribbon ---- */
  const ribbon = document.createElement("p");
  ribbon.className = "xmas-ribbon";
  ribbon.innerHTML = "<span>// Season's <b>beatings</b> · holiday edition</span>";
  const snowBtn = document.createElement("button");
  snowBtn.type = "button";
  ribbon.appendChild(snowBtn);
  const kicker = hero.querySelector(".kicker");
  kicker ? kicker.after(ribbon) : hero.prepend(ribbon);

  /* ---- snow (square "pixels", like the LCD) ---- */
  const cv = document.createElement("canvas");
  cv.className = "xmas-snow";
  cv.setAttribute("aria-hidden", "true");
  hero.prepend(cv);
  const ctx = cv.getContext("2d");
  let flakes = [], raf = 0, W = 0, H = 0, dpr = 1;
  let snowOn = store.get("mpc-xmas-snow") !== "off" && !still;

  function size() {
    dpr = Math.min(2, window.devicePixelRatio || 1);
    W = cv.clientWidth; H = cv.clientHeight;
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const n = Math.round(Math.min(140, W * H / 9000));
    flakes = Array.from({ length: n }, () => flake(true));
  }
  function flake(anyY) {
    return { x: Math.random() * W, y: anyY ? Math.random() * H : -6, s: 1 + Math.random() * 2.6,
             v: .25 + Math.random() * .7, w: Math.random() * Math.PI * 2, a: .25 + Math.random() * .55 };
  }
  function tick() {
    ctx.clearRect(0, 0, W, H);
    for (const f of flakes) {
      f.y += f.v; f.w += .012; f.x += Math.sin(f.w) * .35;
      if (f.y > H + 6) Object.assign(f, flake(false));
      ctx.fillStyle = "rgba(236,233,228," + f.a + ")";
      ctx.fillRect(Math.round(f.x), Math.round(f.y), f.s, f.s);
    }
    raf = requestAnimationFrame(tick);
  }
  function setSnow(on) {
    snowOn = on;
    snowBtn.textContent = on ? "SNOW: ON" : "SNOW: OFF";
    snowBtn.setAttribute("aria-pressed", String(on));
    cancelAnimationFrame(raf);
    ctx.clearRect(0, 0, W, H);
    if (on) tick();
  }
  snowBtn.addEventListener("click", () => { store.set("mpc-xmas-snow", snowOn ? "off" : "on"); setSnow(!snowOn); });
  size();
  addEventListener("resize", () => { size(); });
  document.addEventListener("visibilitychange", () => { if (document.hidden) cancelAnimationFrame(raf); else if (snowOn) { cancelAnimationFrame(raf); tick(); } });
  setSnow(snowOn);

  /* ---- Santa hat on the logo ---- */
  const mark = document.querySelector(".brand-mark");
  if (mark) {
    mark.insertAdjacentHTML("beforeend",
      '<svg class="xmas-hat" viewBox="0 0 44 34" aria-hidden="true" focusable="false">' +
      '<defs><linearGradient id="xh-red" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0" stop-color="#ff4d63"/><stop offset=".55" stop-color="#e4002b"/><stop offset="1" stop-color="#9c0020"/></linearGradient></defs>' +
      '<path d="M6 25 C7 14 14 5.5 25 4.2 C32 3.4 37.5 7 39 13 C35.5 10.6 31.6 11.2 30 14.2 C29.2 18 30 22 32.5 25 Z" fill="url(#xh-red)"/>' +
      '<path d="M25 4.2 C32 3.4 37.5 7 39 13 C35.5 10.6 31.6 11.2 30 14.2 C29 10 27.5 6.8 25 4.2 Z" fill="#000" opacity=".22"/>' +
      '<rect x="2.5" y="22" width="33" height="9.5" rx="4.75" fill="#f4f1ec"/>' +
      '<path d="M6 24.5 h26" stroke="#d9d4cc" stroke-width="1.2" stroke-linecap="round" stroke-dasharray="1.5 2.6"/>' +
      '<circle cx="39" cy="14" r="4.8" fill="#fff"/><circle cx="37.6" cy="12.6" r="1.6" fill="#e9e5df"/>' +
      '</svg>');
  }

  /* ---- chaser lights: bulb i glows in step i % 3, so the lit third walks left to right ---- */
  const bar = document.querySelector(".topbar");
  if (bar) {
    const lights = document.createElement("div");
    lights.className = "xmas-lights";
    lights.setAttribute("aria-hidden", "true");
    const cols = ["var(--red)", "var(--amber)", "var(--green)", "var(--blue)"], D = 3;
    let html = "";
    for (let i = 0; i < 170; i++) {
      html += '<i style="--c:' + cols[i % 4] + ';--d:' + D + 's;--delay:' + ((i % 3) * D / 3 - D).toFixed(2) + 's"></i>';
    }
    lights.innerHTML = html;
    bar.appendChild(lights);
  }

  /* ---- 16 pads, one tree ---- */
  const tree = document.createElement("div");
  tree.className = "xmas-tree no-print";
  tree.setAttribute("role", "group");
  tree.setAttribute("aria-label", "Christmas tree made of 16 pads. Tap any pad to play the next note of Jingle Bells.");
  const star = document.createElement("div"); star.className = "star"; tree.appendChild(star);
  const colors = ["var(--red)", "var(--amber)", "var(--green)", "var(--blue)", "var(--violet)", "#fff"];
  const pads = [];
  [1, 3, 5, 7].forEach((len) => {
    const row = document.createElement("div"); row.className = "row";
    for (let i = 0; i < len; i++) {
      const b = document.createElement("button");
      b.type = "button"; b.className = "pad";
      b.setAttribute("aria-label", "Tree pad " + (pads.length + 1));
      b.style.setProperty("--c", colors[(pads.length * 7) % colors.length]);
      row.appendChild(b); pads.push(b);
    }
    tree.appendChild(row);
  });
  const trunk = document.createElement("div"); trunk.className = "trunk"; tree.appendChild(trunk);
  const cap = document.createElement("div"); cap.className = "cap";
  cap.innerHTML = "16 pads, one tree<br><b>tap any pad</b> · it knows the tune";
  tree.appendChild(cap);
  const meta = hero.querySelector(".updated-note") || hero.lastElementChild;
  const h1 = hero.querySelector("h1");

  /* Sit the tree just under the title on the right, with only the star allowed to touch the title.
     If that would cover any text at this width, drop it into the flow under the UPDATED note instead. */
  function lineRects(el) {
    const r = document.createRange(); r.selectNodeContents(el);
    return Array.from(r.getClientRects());
  }
  function overlaps(a, b) { return a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top; }
  function inline() { tree.classList.add("inline"); tree.style.top = ""; meta.after(tree); }
  function placeTree() {
    if (innerWidth <= 1100 || !h1) return inline();
    tree.classList.remove("inline");
    if (tree.parentNode !== hero || tree.nextSibling) hero.appendChild(tree);
    tree.style.top = (h1.offsetTop + h1.offsetHeight - 26) + "px";
    const t = tree.getBoundingClientRect();
    const body = { left: t.left, right: t.right, top: t.top + 30, bottom: t.bottom }; /* everything below the star */
    const text = [h1, hero.querySelector(".lede"), meta].filter(Boolean).flatMap(lineRects)
      .concat(Array.from(hero.querySelectorAll(".meta-row .chip, .xmas-ribbon")).map((e) => e.getBoundingClientRect()));
    if (text.some((r) => overlaps(r, body))) inline();
  }
  hero.appendChild(tree);
  placeTree();
  let placeT = 0;
  addEventListener("resize", () => { clearTimeout(placeT); placeT = setTimeout(placeTree, 120); });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(placeTree);

  /* twinkle */
  function twinkle() { pads.forEach((p) => p.classList.toggle("lit", Math.random() < .55)); }
  twinkle();
  if (!still) setInterval(twinkle, 900);

  /* Jingle Bells, one note per hit, MIDI note numbers (0 = rest skipped) */
  const tune = [64,64,64, 64,64,64, 64,67,60,62,64, 65,65,65,65, 65,64,64,64,64, 64,62,62,64,62,67,
                64,64,64, 64,64,64, 64,67,60,62,64, 65,65,65,65, 65,64,64,64,64, 67,67,65,62,60];
  let step = 0, ac = null;
  function bell(note) {
    if (!ac) { const AC = window.AudioContext || window.webkitAudioContext; if (!AC) return; ac = new AC(); }
    if (ac.state === "suspended") ac.resume();
    const t = ac.currentTime, f = 440 * Math.pow(2, (note + 12 - 69) / 12);
    const out = ac.createGain(); out.gain.setValueAtTime(0.0001, t);
    out.gain.exponentialRampToValueAtTime(0.22, t + 0.005);
    out.gain.exponentialRampToValueAtTime(0.0001, t + 1.2);
    out.connect(ac.destination);
    [[1, 1], [2.76, .35], [5.4, .12]].forEach(([r, g]) => {
      const o = ac.createOscillator(), og = ac.createGain();
      o.type = "sine"; o.frequency.value = f * r; og.gain.value = g;
      o.connect(og); og.connect(out); o.start(t); o.stop(t + 1.25);
    });
  }
  function hit(p) {
    bell(tune[step]); step = (step + 1) % tune.length;
    p.classList.add("hit"); setTimeout(() => p.classList.remove("hit"), 110);
  }
  pads.forEach((p) => p.addEventListener("pointerdown", (e) => { e.preventDefault(); hit(p); }));
  pads.forEach((p) => p.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); hit(p); } }));
})();
