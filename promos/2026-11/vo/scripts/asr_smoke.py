import mlx_whisper, glob
for f in sorted(glob.glob("raw/*.wav")):
    r = mlx_whisper.transcribe(f, path_or_hf_repo="mlx-community/whisper-large-v3-turbo", language="en", word_timestamps=False)
    segs = r["segments"]
    lp = sum(s["avg_logprob"] for s in segs)/max(1,len(segs))
    print(f, "|", r["text"].strip(), "| logprob", round(lp,3))
