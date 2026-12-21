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
    month: "2026-12",
    label: "December 2026",
    summary: "Holiday edition: the Sample boots in an emulator, the mods catch up with 1.4, and Knob FX go wild",
    items: [
      { d: "2026-12-20", tag: "tool", t: "QEngine boots the MPC Sample in QEMU", b: "Peyton-C's QEngine, which runs inMusic operating systems inside QEMU, now boots MPC Sample firmware <b>1.3.0</b> to the sample trim screen. Its main branch adds host audio and a virtual panel you drive with text commands like <code>pad 6 120</code>. There's no 1.4 support yet and no factory library, and you supply your own Akai updater. Thanks to Peyton-C for the tip in our issue tracker. <a href=\"hacks.html#scene\">Details on 04</a>.", s: ["qengine", "issue1"] },
      { d: "2026-12-15", tag: "official", t: "Akai publishes mpc-sdk and Plugin Builder SDK 1.2", b: "<b>mpc-sdk</b> is an MIT reference kit for MPC file formats, protocols and launchers. It says it covers the MPC Sample but not which parts. SDK 1.2 adds MPE, desktop GUIs and network discovery, mostly for the big MPCs. On the Sample, Knob FX are still effects only, with 3 knobs plus 3 more on SHIFT.", s: ["mpcsdk", "sdk", "synthtopiaGuides"] },
      { d: "2026-11-30", tag: "official", t: "Remote Screen 1.6.0", b: "The desktop viewer gets a <b>Terminal</b> button that opens SSH, a frame-rate limit and keyboard shortcuts: <kbd class=\"k\">P</kbd> screenshot, <kbd class=\"k\">R</kbd> refresh, <kbd class=\"k\">S</kbd> stats, <kbd class=\"k\">F11</kbd> fullscreen, <kbd class=\"k\">F12</kbd> remote control.", s: ["rs16", "remotescreen"] },
      { d: "2026-12-21", tag: "official", t: "Still firmware 1.4.0.8", b: "No newer firmware or manual revision as of 21 Dec. 1.4 is rolling out gradually, so if the updater doesn't offer it, use Manual Update, which also re-flashes the exact 1.4.0.8 build. MPC 3.11 shipped on 16 Dec for the big MPCs and doesn't mention the Sample. <a href=\"setup.html#firmware\">Firmware on 02</a>.", s: ["fw", "rn14", "synthanatomy14", "synthtopia311"] },
      { d: "2026-12-07", tag: "mod", t: "SampQOL 0.5: one card for 1.3 and 1.4", b: "From 0.5.0 the same SD card runs on 1.3.0.12 and 1.4.0.8, and on 1.4 the MPC asks at boot whether to start it. 0.5.x adds VST2 Knob FX, MIDI Learn and a 48 kHz USB option (beta).", s: ["sampqol", "sampqolLog", "vidQolTut"] },
      { d: "2026-12-19", tag: "mod", t: "The mods catch up with 1.4", b: "Melodee, RHYTHMER 0.5, MPC 600 S v2.3B and Am MOD r33a now have 1.4 builds. SampleBoot 1.0.5 and later fix the black screen on real 1.4 units. New for 1.4: MINIMOD (small fixes, MIT) and GRIDZILLA 1.4, a grid editor and arranger that ships without source. <a href=\"hacks.html#scene\">The rundown on 04</a>.", s: ["melodee", "rhythmer", "mpc600s", "ammod", "sampleboot", "minimod", "gridzilla"] },
      { d: "2026-12-20", tag: "mod", t: "More new operating systems", b: "Console, an 8-track groovebox and tape recorder for 1.3 (GPL-3.0), and SamplOS, a RAM-booted sampler OS whose own README warns it can brick. samplemods.com also lists a pad-driven root terminal and an SD-card package manager.", s: ["consolempc", "samplos", "samplemods"] },
      { d: "2026-12-20", tag: "tool", t: "The Knob FX boom: 152 and counting", b: "samplemods.com now counts <b>297</b> projects, up from 111, and 152 of them are Knob FX. Highlights include 16 free effects from Henry Skillz, GreasyCratez's GenLoss and a Rings-style resonator called Ringlet. Custom Knob FX need firmware 1.4.", s: ["samplemods", "hsfx", "genloss", "ringlet"] },
      { d: "2026-12-20", tag: "tool", t: "New directories to bookmark", b: "CUSTOM MPC catalogs 70 MPC Sample mods, awesome-mpc-sample is a curated list with a 1.4 SD-setup guide and a crash-fix doc (and links here), and the Open MPC catalog collects plugins. <a href=\"sources.html\">All on 05</a>.", s: ["custommpc", "awesome", "openmpcCat"] },
      { d: "2026-12-18", tag: "secret", t: "6 fresh secrets for 1.4", b: "Six parameters per custom effect, a clean copy before Flatten, copying one pad's notes to another sequence, switching a mod off by renaming one folder, screenshots with no SD card, and catching the autorun prompt. <a href=\"deep.html#fresh\">Fresh secrets on 03</a>.", s: ["synthtopiaGuides", "btbu14", "sunwarper14", "awesomeCrash"] },
      { d: "2026-12-17", tag: "press", t: "Year-end lists", b: "Attack named it in its Best Gear of 2026, MusicRadar lists it at #12 in Reverb's 2026 bestsellers, and Noise Harmony puts it first in its holiday gift guide. DJ Mag covered the user-built effects on 9 Dec.", s: ["attackBest", "mrReverb", "noiseharmony", "djmag14"] },
      { d: "2026-12-21", tag: "video", t: "Holiday edition and new featured videos", b: "Snow, string lights and a 16-pad tree on page 01 until 6 January (tap the pads). Four new featured videos, led by loopop's tour of firmware 1.4, the most-watched MPC Sample video of the past month. Want a holiday flip? Tracklib has a list of Christmas instrumentals for sampling. <a href=\"#featured\">Watch</a>.", s: ["vidLoopop14", "tracklibXmas", "microchopXmas"] }
    ]
  },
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

/* Featured videos. id = YouTube video ID. First entry is shown large. Nine fills the grid (one big, eight small).
   Older views are rounded, read 2026-11-29 from search-result cards; the December picks have no count yet. */
MPC.VIDEOS = [
  { id: "sA9RmpaC8bc", t: "v1.4 is here: Four Free Ways to Upgrade Akai's MPC Sample", ch: "loopop", date: "Nov 2026", views: "~71K views", why: "New: the most-watched MPC Sample video of the past month, a tour of 1.4, Knob FX and the first mods." },
  { id: "v4fTNV03Bqk", t: "I Tested The MPC Sample 1.4 Firmware So You Don't Have To", ch: "Ave Mcree", date: "Late 2026", views: "", why: "New: a hands-on run through everything firmware 1.4 added." },
  { id: "z-iufwscSiQ", t: "Melodee for the MPC Sample: 16 tracks, plug-ins and a looper", ch: "Keremimo", date: "Nov 2026", views: "", why: "New: the replacement OS from its own developer, with multisample kits and a 4-track looper." },
  { id: "OGM6jHJPWvw", t: "MPC Sample Beat, LIVE Guitar + Bass (Full Process)", ch: "Globe makes beats", date: "2026", views: "", why: "New: live guitar and bass recorded into the box, then the whole beat built around them." },
  { id: "ln9xuQHXTCk", t: "MPC Sample – The $400 Sampling Beast", ch: "Accurate Beats", date: "Spring 2026", views: "~134K views", why: "Chop, sequence, perform: the sampler showing off." },
  { id: "ozKnZerntXU", t: "MPC Sample | Deep Hypnotic Techno", ch: "Mutlu Karaköse", date: "Spring 2026", views: "~39K views", why: "No talking, just a hypnotic techno set. It's not only for boom-bap." },
  { id: "eXUSWeXOpGA", t: "MPC Sample with Dibia$e", ch: "Akai Professional", date: "Apr 2026", views: "~186K views", why: "A lo-fi heavyweight flips samples into a beat in five minutes." },
  { id: "CMX21Grvuuc", t: "Demo and Overview with DIBIA$E", ch: "Guitar Center", date: "Mar 2026", views: "~208K views", why: "The biggest third-party video: beats built live, start to finish." },
  { id: "eC2vNChCAJM", t: "MPC Sample | Where Beats are Born", ch: "Akai Professional", date: "Mar 2026", views: "~294K views", why: "Akai's launch film. The machine at its most cinematic." }
];

/* Short-form and social picks (linked, not embedded). */
MPC.SOCIAL = [
  { u: "https://www.youtube.com/shorts/lo1llF9cDUk", ic: "▶", t: "Sofa sessions with the MPC Sample (gnarly.music)", why: "A YouTube Short: a couch, a Sample and a groove." },
  { u: "https://www.youtube.com/watch?v=o71y_569CtE", ic: "▶", t: "Akai's own MPC Sample 1.4 walkthrough", why: "Everything new in 1.4, straight from the source." },
  { u: "https://www.youtube.com/shorts/uk3Pm1YAULA", ic: "▶", t: "MPC Sample + KO Sidekick mobile rig (soundsbysev)", why: "A YouTube Short: the pocket setup in action." },
  { u: "https://www.youtube.com/watch?v=ciIvPg8RahM", ic: "▶", t: "I bought the MPC Sample. Was it worth it? (L.Dre)", why: "Sampling straight from a phone over USB-C, then cooking." },
  { u: "https://www.youtube.com/watch?v=B4d2TZZd8nM", ic: "▶", t: "I made a full EP on the MPC Sample (L.Dre)", why: "Start to finish, on one little box." },
  { u: "https://www.youtube.com/watch?v=u5pQmagpv-I", ic: "▶", t: "Sweetwater: 1-minute beat challenge (Beats by Jblack)", why: "Sixty seconds, one beat." },
  { u: "https://www.instagram.com/p/DV1HNORjmzw/", ic: "IG", t: "Akai Pro on Instagram: the original teaser", why: "Where it all started, March 2026." },
  { u: "https://www.tracklib.com/blog/best-christmas-instrumental-music-for-sampling", ic: "♪", t: "Holiday flips: Christmas instrumentals for sampling (Tracklib)", why: "Something festive to chop this week." }
];
