import time, numpy as np, soundfile as sf, mlx.core as mx
from mlx_audio.tts.utils import load_model
t=time.time()
m = load_model("mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-bf16")
print("load cv", time.time()-t, "sr", m.sample_rate, "speakers", m.get_supported_speakers() if hasattr(m,'get_supported_speakers') else None)
for spk in ["Ryan","Aiden","Vivian","Serena"]:
    t=time.time()
    r = list(m.generate_custom_voice(text="And Ah-kye just opened the door.", speaker=spk, language="English",
        instruct="Energetic, warm, confident hype narrator with crisp diction."))
    a = np.concatenate([np.array(x.audio) for x in r])
    sf.write(f"raw/smoke_cv_{spk}.wav", a, m.sample_rate)
    print(spk, len(a)/m.sample_rate, "s", "gen", round(time.time()-t,2))
