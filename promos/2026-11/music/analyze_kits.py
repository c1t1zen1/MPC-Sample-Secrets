import sys, json, numpy as np, soundfile as sf
from pathlib import Path
root = Path(sys.argv[1]); kits = sys.argv[2].split(',')
out = {}
for kit in kits:
    for cat in ["Kick","Snare","HiHat","OpenHat","Cymbal","Perc","Tom","Chops"]:
        for f in sorted((root/cat).glob(f"{kit}_{cat}_*.wav")):
            x, sr = sf.read(f, always_2d=True); m = x.mean(1)
            n = len(m); dur = n/sr
            pk = float(np.abs(m).max()+1e-9)
            spec = np.abs(np.fft.rfft(m[:min(n, int(sr*0.25))] * np.hanning(min(n, int(sr*0.25)))))
            fr = np.fft.rfftfreq(min(n, int(sr*0.25)), 1/sr)
            cent = float((spec*fr).sum()/(spec.sum()+1e-9))
            low = float(spec[fr<120].sum()/(spec.sum()+1e-9))
            # attack: time to 90% of peak
            att = float(np.argmax(np.abs(m) > 0.9*pk)/sr)
            rms = float(np.sqrt((m**2).mean()))
            out.setdefault(kit, {}).setdefault(cat, []).append(dict(f=f.name, sr=sr, ch=x.shape[1], dur=round(dur,3), cent=int(cent), low=round(low,2), att=round(att*1000,1), pk=round(pk,2), rms=round(rms,3)))
json.dump(out, open(sys.argv[3], 'w'), indent=1)
for kit, cats in out.items():
    print("==", kit)
    for cat, L in cats.items():
        print(f"  {cat:8s} n={len(L):2d} sr={L[0]['sr']} dur[{min(l['dur'] for l in L):.2f}-{max(l['dur'] for l in L):.2f}] cent[{min(l['cent'] for l in L)}-{max(l['cent'] for l in L)}]")
