# MPC Sample Secrets

[![Site check](https://github.com/c1t1zen1/MPC-Sample-Secrets/actions/workflows/site-check.yml/badge.svg)](https://github.com/c1t1zen1/MPC-Sample-Secrets/actions/workflows/site-check.yml) [![Live site](https://img.shields.io/website?url=https%3A%2F%2Fc1t1zen1.github.io%2FMPC-Sample-Secrets%2F&label=live%20site)](https://c1t1zen1.github.io/MPC-Sample-Secrets/) [![License: CC BY 4.0](https://img.shields.io/badge/License-CC%20BY%204.0-lightgrey.svg)](LICENSE)

**The MPC Sample Secret Guidebook Bible** is an unofficial, community-sourced living record of the Akai MPC Sample (model AC50). It covers every control, every shortcut, the settings people forget, and the hacking scene that has grown around the box.

**Live site: https://c1t1zen1.github.io/MPC-Sample-Secrets/**

## Pages

| # | Page | What's inside |
|---|---|---|
| 01 | [Cheat Sheet](https://c1t1zen1.github.io/MPC-Sample-Secrets/) | Featured beat-making videos you can play in place, then an interactive top-panel map with leader lines to every control. Hover any control for a pop-up over the machine, or click to pin it. A SHIFT layer toggle (or hold your keyboard Shift) shows each control's second function. Also: rear-panel I/O, four flow-state recipes (sample → beat → performance → export), quick hits, SHIFT + pad grid. Prints as a one-page sheet. Ends with the monthly **What's new** log. |
| 02 | [System Config](https://c1t1zen1.github.io/MPC-Sample-Secrets/setup.html) | Power and battery, firmware and the hidden update-mode boot combo, the five jobs of the USB-C port, the full MIDI config table (TRS Type A), a Sync Out PPQN calculator, sample and project transfer, the MPC 3.8 round trip, input config, knob takeover, resets. |
| 03 | [Secret Manual](https://c1t1zen1.github.io/MPC-Sample-Secrets/deep.html) | Features the quick-start skips, a searchable codex of 128 button combos, a "fresh secrets" board, Sample-mode parameter map, all 16 Pad FX and 28 Knob FX, Flex Beat and the Color compressor, limits and workarounds, recipes, a manual-revision diff and spec conflicts. |
| 04 | [The Underground](https://c1t1zen1.github.io/MPC-Sample-Secrets/hacks.html) | The official door (fw 1.4 Dev Enhancements, Akai's Plugin Builder SDK and GitHub org), the November 2026 mod wave (custom OSes, SampleBoot, DOOM, trackers), internals (RK3566, AK4558, ST7796S, panel MCU), firmware signing, root SSH over USB, the test-app path, RAM-only custom firmware, the control-surface protocol, a pad-colour SysEx builder and a Web MIDI pad tester. |
| 05 | [The Network](https://c1t1zen1.github.io/MPC-Sample-Secrets/sources.html) | Official docs, forums, 36 GitHub projects, press, videos, web tools, and the MPC//SAMPLE.WEB browser-replica teaser with playable prototype pads. |

Press <kbd>/</kbd> or <kbd>⌘K</kbd> on any page to search every combo and section.

## Sources and evidence

Every claim links to its source, and badges show how well it's verified:

- **official**: Akai user guides (v1.0 through v1.4.0 RevA), release notes, FAQ and support articles
- **verified**: tested on hardware by the community (e.g. [mpc-sample-lab](https://github.com/gospodindilly-ops/mpc-sample-lab), [mpc-sample-kit](https://github.com/micknoise/mpc-sample-kit), [mpc-sample-root-ssh](https://github.com/orrpunk-art/mpc-sample-root-ssh))
- **community**: reported in forums or reviews, not lab-tested
- **experimental**: inference, or risky
- **conflict**: official sources disagree

Last sync: 2026-12-21 · firmware 1.4.0 (build 1.4.0.8) · manual v1.4.0 (RevA). Updated monthly.

## Run it locally

It's plain HTML, CSS and JavaScript with no build step. Open `index.html`, or serve the folder so Web MIDI works:

```bash
python3 -m http.server 8000
```

Then visit http://localhost:8000.

## Update it

- Sources, the shortcut codex, FX tables and the search index all live in `assets/data.js` (`MPC.SRC`, `MPC.SHORTCUTS`, `MPC.PADFX`, `MPC.KNOBFX`, `MPC.PAGES`).
- The panel diagram and its pop-ups are in `assets/panel.js`. Shared behaviour (search, keycaps, copy buttons) is in `assets/mpc.js`, and the whole look is in `assets/mpc.css`.
- Bump `MPC.SYNC` in `data.js` when you re-check sources.
- The monthly log and the featured videos live in `assets/news.js` (`MPC.NEWS`, `MPC.VIDEOS`, `MPC.SOCIAL`).

### The monthly update

Once a month, re-check Akai's release notes, manuals and support articles, MPC-Forums, samplemods.com and GitHub, then:

1. Add new sources to `MPC.SRC` in `assets/data.js`.
2. Add a month at the **top** of `MPC.NEWS` in `assets/news.js`: `{ month: "YYYY-MM", label, summary, items: [{ d, tag, t, b, s }] }`. Tags: `official`, `mod`, `secret`, `press`, `tool`, `video`. The newest month renders open on the front page; older months fold away.
3. Fold the big changes into the pages themselves (firmware table on 02, timeline and codex on 03, Underground on 04, Network on 05).
4. Bump `MPC.SYNC` (`date`, `fw`, `build`, `manual`, `next`). The front-page **UPDATED** note, hero kicker and footers all read from it.
5. Swap `MPC.VIDEOS` if something better has been posted; check each video really shows the MPC Sample and still plays.

## Disclaimer

Unofficial and not affiliated with, endorsed by or sponsored by inMusic Brands, Inc. or Akai Professional. "MPC" and "Akai Professional" are trademarks of inMusic Brands, Inc. The Underground page describes community research on owners' own devices: it can void your warranty, and nothing here ships or links to Akai firmware binaries.

Credits for the reverse-engineering work go to briwil78, vinylstyle and puckcv (MPC-Forums), gospodindilly-ops, jrold, garrettjwilke, micknoise and tarikcampos.

## License

The guide's original text, diagrams and code are licensed [CC BY 4.0](LICENSE). Share and adapt them freely, with credit. *Akai*, *MPC* and *MPC Sample* are trademarks of inMusic Brands. This is an unofficial fan project, not affiliated with or endorsed by Akai. Linked sources and third-party projects keep their own licenses.
