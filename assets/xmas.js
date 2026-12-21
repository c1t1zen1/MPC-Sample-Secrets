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
  innerWidth > 1100 ? hero.appendChild(tree) : meta.after(tree);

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
