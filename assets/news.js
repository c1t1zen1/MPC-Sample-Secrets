/* MPC SAMPLE // SECRET GUIDEBOOK BIBLE — monthly "what's new" log + featured videos.

   HOW TO ADD A MONTH (the monthly update):
   1. Add a new object at the TOP of MPC.NEWS (newest first). It renders open; older months fold.
        { month: "YYYY-MM", label: "Month YYYY", summary: "one line", items: [ ... ] }
   2. Each item: { d: "YYYY-MM-DD", tag: "official|mod|secret|press|tool|video", t: "headline", b: "one or two sentences (HTML ok)", s: ["srcKey", ...] }
      Source keys live in MPC.SRC in assets/data.js. Add new sources there first.
   3. Bump MPC.SYNC in assets/data.js (date, fw, build, manual, next). The front page "UPDATED" note,
      the hero kicker and every footer read from it.
   4. Fold the month's big changes into the pages themselves (setup.html firmware table, deep.html
      timeline, hacks.html, sources.html) and the codex in data.js, so the log points at real content.
   5. Swap or add MPC.VIDEOS entries if something better has been posted. Check each ID really is
      the MPC Sample and that it still plays. The first video is the big one. */

window.MPC = window.MPC || {};

MPC.NEWS = [
  {
    month: "2026-11",
    label: "November 2026",
    summary: "Firmware 1.4, Akai opens the door, and the mod scene explodes",
    items: [
      { d: "2026-11-24", tag: "official", t: "Firmware 1.4.0 is out", b: "Community-built Knob FX (beta), Developer Mode with SSH, remote screen and audio, screenshots (<b>STOP + ERASE</b>), <b>Flatten Pad</b> (SHIFT + B3), 19 scales for 16 Levels, a Usage Monitor and a pile of fixes, including Flex Beat with external sync. The web updater may not detect it, so use the desktop updater or Manual Upload. <a href=\"setup.html#firmware\">Full notes on 02</a>.", s: ["rn14", "man14", "fader14", "sonic14"] },
      { d: "2026-11-24", tag: "secret", t: "13 fresh secrets and 9 new codex combos", b: "Flatten-and-stack FX, 19 scales, the looper hiding in Sample Record, screenshots, quiet auditioning, Amp Sim as a pad EQ, Time Correct on chosen pads, the full 8-bank USB-MIDI note map and more. <a href=\"deep.html#fresh\">Fresh secrets on 03</a>.", s: ["man14", "ampsim", "notemap8"] },
      { d: "2026-11-12", tag: "official", t: "Akai's MPC Plugin Builder SDK", b: "An MIT-licensed SDK for building MPC plugins by describing them to an AI coding agent. On the MPC Sample it powers custom Knob FX from firmware 1.4. Instruments aren't supported on the Sample yet.", s: ["sdk", "mrsdk", "mpc3101"] },
      { d: "2026-11-04", tag: "official", t: "inMusic posts open-source code on GitHub", b: "The new <b>inmusic-software</b> org published the GPL/LGPL Linux layer for MPC Sample 1.3.0 and the G1/G2 MPCs. The MPC app, engines and a buildable image stay closed. <a href=\"hacks.html#official-dev\">What it means on 04</a>.", s: ["az0x", "inmusicgh"] },
      { d: "2026-11-05", tag: "official", t: "Creator Lab for modders at NAMM 2027", b: "inMusic says \"open to custom coding\" versions of MPC Sample and SampleKey are coming, with a Creator Lab in Anaheim, Jan 28–30, 2027.", s: ["namm27", "cdmnamm", "gadgeteer"] },
      { d: "2026-11-29", tag: "mod", t: "The mod wave: whole new operating systems", b: "SampQOL, Melodee, RHYTHMER, MPC 600 S, Am MOD and MPC Simple, the SampleBoot selector, two DOOM ports and a tracker. samplemods.com counts 111 entries. Many 1.3 mods don't run on 1.4 yet. <a href=\"hacks.html#scene\">The full rundown on 04</a>.", s: ["samplemods", "sampqol", "melodee", "sampleboot"] },
      { d: "2026-11-29", tag: "tool", t: "Run the stock firmware in your browser", b: "virtual-mpc-sample boots the real firmware in QEMU with a clickable panel, now with a 1.4.0.8 profile. It's where most of the new mods were built.", s: ["virtualmpc"] },
      { d: "2026-10-28", tag: "press", t: "SampleKey teased with \"open firmware\"", b: "Akai's keyboard sibling of the MPC Sample showed up on Instagram with synths running on both units. No price, date or key count is official yet.", s: ["synthkey", "mrkey"] },
      { d: "2026-11-29", tag: "video", t: "New: featured videos on the front page", b: "Six of the most-watched MPC Sample performances now play right on page 01. <a href=\"#featured\">Watch</a>.", s: [] }
    ]
  },
  {
    month: "2026-10",
    label: "October 2026",
    summary: "Root over USB, RAM-only custom firmware, boot menus",
    items: [
      { d: "2026-10-26", tag: "mod", t: "Boot menu and UI toolkit", b: "garrettjwilke's boot menu and C UI library make it possible to switch between custom apps.", s: ["boot", "uikit"] },
      { d: "2026-10-22", tag: "mod", t: "First custom Sample Mode, running from RAM", b: "mpc-sample-lab rebuilt Sample Mode from the manual as a ~100 KB binary, with a read-only eMMC backup and a verified panel protocol.", s: ["lab"] },
      { d: "2026-10-19", tag: "mod", t: "Root SSH over USB without flashing", b: "puckcv starts the device's own OpenSSH server through the stock SD autorun mechanism.", s: ["ssh"] }
    ]
  },
  {
    month: "2026-03",
    label: "March – September 2026",
    summary: "Launch, firmware 1.2 and 1.3, MPC 3.8",
    items: [
      { d: "2026-04-30", tag: "official", t: "MPC 3.8 round trip", b: "Big MPCs open MPC Sample projects, export back, and get the Sample's FX.", s: ["synth38"] },
      { d: "2026-04-13", tag: "official", t: "Firmware 1.3.0", b: "Normalize and Knob Takeover.", s: ["rn13"] },
      { d: "2026-03-24", tag: "official", t: "MPC Sample launches at $399", b: "And sells out fast.", s: ["dubspot", "attack"] }
    ]
  }
];

/* Featured videos. id = YouTube video ID. First entry is shown large. Views are rounded, read 2026-11-29 from search-result cards. */
MPC.VIDEOS = [
  { id: "eC2vNChCAJM", t: "MPC Sample | Where Beats are Born", ch: "Akai Professional", date: "Mar 2026", views: "~294K views", why: "Akai's launch film. The machine at its most cinematic." },
  { id: "eXUSWeXOpGA", t: "MPC Sample with Dibia$e", ch: "Akai Professional", date: "Apr 2026", views: "~186K views", why: "A lo-fi heavyweight flips samples into a beat in five minutes." },
  { id: "CMX21Grvuuc", t: "Demo and Overview with DIBIA$E", ch: "Guitar Center", date: "Mar 2026", views: "~208K views", why: "The biggest third-party video: beats built live, start to finish." },
  { id: "ln9xuQHXTCk", t: "MPC Sample – The $400 Sampling Beast", ch: "Accurate Beats", date: "Spring 2026", views: "~134K views", why: "Chop, sequence, perform: the sampler showing off." },
  { id: "ciIvPg8RahM", t: "I bought the MPC Sample. Was it worth it?", ch: "L.Dre", date: "Mar 2026", views: "", why: "Sampling straight from a phone over USB-C, then cooking." },
  { id: "ozKnZerntXU", t: "MPC Sample | Deep Hypnotic Techno", ch: "Mutlu Karaköse", date: "Spring 2026", views: "~39K views", why: "No talking, just a hypnotic techno set. It's not only for boom-bap." }
];

/* Short-form and social picks (linked, not embedded). */
MPC.SOCIAL = [
  { u: "https://www.youtube.com/shorts/uk3Pm1YAULA", ic: "▶", t: "MPC Sample + KO Sidekick mobile rig (soundsbysev)", why: "A YouTube Short: the pocket setup in action." },
  { u: "https://www.youtube.com/watch?v=B4d2TZZd8nM", ic: "▶", t: "I made a full EP on the MPC Sample (L.Dre)", why: "Start to finish, on one little box." },
  { u: "https://www.instagram.com/p/DV1HNORjmzw/", ic: "IG", t: "Akai Pro on Instagram: the original teaser", why: "Where it all started, March 2026." },
  { u: "https://www.youtube.com/watch?v=u5pQmagpv-I", ic: "▶", t: "Sweetwater: 1-minute beat challenge (Beats by Jblack)", why: "Sixty seconds, one beat." }
];
