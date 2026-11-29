import numpy as np, soundfile as sf
import sys; sys.path.insert(0, "scripts"); import espeak_fix
from mlx_audio.tts.utils import load_model
def cat(r): return np.concatenate([np.array(x.audio) for x in r])
ko = load_model("mlx-community/Kokoro-82M-bf16")
for v in ["af_heart","af_bella","am_michael","am_fenrir","am_puck"]:
    a = cat(ko.generate(text="And Ah-kye just opened the door.", voice=v, speed=1.1, lang_code="a"))
    sf.write(f"raw/kokoro_{v}.wav", a, 24000); print("kokoro", v, round(len(a)/24000,2))
