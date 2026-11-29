import json, sys, numpy as np, soundfile as sf
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from scipy import signal
import pyloudnorm as pyln
D = sys.argv[1]
x, sr = sf.read(f"{D}/music_bed.wav"); m = x.mean(1)
E = json.load(open(f"{D}/events.json"))
meter = pyln.Meter(sr)
print("integrated LUFS", round(meter.integrated_loudness(x),2), "peak dBFS", round(20*np.log10(np.abs(x).max()),2))
for s in E["sections"]:
    seg = x[int(s["t0"]*sr):int(s["t1"]*sr)]
    rms = 20*np.log10(np.sqrt((seg**2).mean())+1e-9)
    S = np.abs(np.fft.rfft(seg.mean(1))); f = np.fft.rfftfreq(len(seg), 1/sr)
    bands = [(20,120),(120,500),(500,2000),(2000,6000),(6000,16000)]
    bp = [10*np.log10((S[(f>=a)&(f<b)]**2).sum()/(S**2).sum()+1e-12) for a,b in bands]
    print(f"{s['id']} {s['name']:12s} rms {rms:6.1f} dBFS  bands(sub,low,mid,pres,air) {[round(v,1) for v in bp]}")
# onset sync check: spectral flux onsets vs pad events that make sound
hop=256
f_, t_, Z = signal.stft(m, sr, nperseg=1024, noverlap=1024-hop)
flux = np.maximum(0, np.diff(np.abs(Z), axis=1)).sum(0)
flux = (flux - flux.mean())/flux.std()
peaks, _ = signal.find_peaks(flux, height=1.5, distance=int(0.06*sr/hop))
ot = t_[1:][peaks]
pads = [e for e in E["events"] if e["kind"]=="pad" and e.get("vel",0)>=0.5 and e["sound"] not in ("mute","unmute")]
errs=[]
for e in pads:
    d = ot - e["t"]; i = np.argmin(np.abs(d)); errs.append(d[i])
errs=np.array(errs)
print(f"onset match for {len(pads)} loud pad events: median |err| {np.median(np.abs(errs))*1000:.1f} ms, within 25ms: {(np.abs(errs)<0.025).mean()*100:.0f}%")
fig, ax = plt.subplots(2,1, figsize=(22,8), sharex=True)
ax[0].plot(np.arange(len(m))/sr, m, lw=0.3, color="#333")
for s in E["sections"]:
    for a in ax: a.axvline(s["t0"], color="r", lw=0.8)
    ax[0].text(s["t0"]+0.05, 0.9, s["name"], color="r", fontsize=8, transform=ax[0].get_xaxis_transform())
for e in E["events"]:
    if e["kind"]=="pad":
        ax[0].plot(e["t"], -1.05 + 0.06*(e["pad"]-1)/15*10/10, "|", color="tab:orange" if e["who"]=="seq" else "tab:blue", ms=6)
f2, t2, Z2 = signal.spectrogram(m, sr, nperseg=2048, noverlap=1536)
ax[1].pcolormesh(t2, f2, 10*np.log10(Z2+1e-12), shading="auto", cmap="magma", vmin=-110, vmax=-30)
ax[1].set_yscale("symlog", linthresh=200); ax[1].set_ylim(30, 16000)
plt.tight_layout(); plt.savefig(f"{D}/diag.png", dpi=70)
print("samples used:", json.dumps(E["samples_used"])[:900])
