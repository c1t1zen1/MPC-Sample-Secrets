import sys, numpy as np, soundfile as sf
NOTES=['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']
for p in sys.argv[1:]:
    x, sr = sf.read(p, always_2d=True); m = x.mean(1)
    dur = len(m)/sr
    seg = m[int(sr*2):int(sr*min(dur-1, 22))]
    S = np.abs(np.fft.rfft(seg*np.hanning(len(seg)))); f = np.fft.rfftfreq(len(seg), 1/sr)
    # chroma
    ch = np.zeros(12); band=(f>50)&(f<2000)
    midi = 69+12*np.log2(f[band]/440); ch_idx = np.round(midi).astype(int)%12
    np.add.at(ch, ch_idx, S[band]**2); ch/=ch.max()
    top = np.argsort(ch)[::-1][:4]
    pk = f[band][np.argmax(S[band])]
    rms = np.sqrt((m**2).mean())
    print(f"{p.split('/')[-1][:48]:48s} dur={dur:5.1f}s rms={rms:.3f} peakHz={pk:7.1f} ({NOTES[int(round(69+12*np.log2(pk/440)))%12]}) chroma top={[NOTES[i]+f'{ch[i]:.2f}' for i in top]}")
