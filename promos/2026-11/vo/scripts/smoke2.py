import time, numpy as np, soundfile as sf
from mlx_audio.tts.utils import load_model
def cat(r): return np.concatenate([np.array(x.audio) for x in r])
REF_TEXT = "Welcome back to the lab. Today we're digging into the tiny box with big secrets, and trust me, you're going to love this."
vd = load_model("mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-bf16")
descs = {
 "f_a": "A young American woman in her late twenties. Warm, confident, energetic music-tech host with a smile in her voice. Crisp, clear diction, medium pitch, upbeat pace.",
 "f_b": "An energetic American female narrator for a hip-hop beatmaking video. Bright, punchy, confident and cool, clear studio-quality voice, medium-low pitch.",
 "m_a": "An energetic American male narrator in his thirties for a hip-hop beatmaking video. Warm, confident, cool, crisp diction, medium-low pitch, hype but smooth.",
}
for k,d in descs.items():
    for seed in range(2):
        t=time.time(); a = cat(vd.generate_voice_design(text=REF_TEXT, language="English", instruct=d))
        sf.write(f"raw/vd_{k}_{seed}.wav", a, vd.sample_rate); print("vd",k,seed,round(len(a)/vd.sample_rate,2),"s gen",round(time.time()-t,2))
del vd
ko = load_model("mlx-community/Kokoro-82M-bf16")
for v in ["af_heart","af_bella","am_michael","am_fenrir","am_puck"]:
    a = cat(ko.generate(text="And Ah-kye just opened the door.", voice=v, speed=1.1, lang_code="a"))
    sf.write(f"raw/kokoro_{v}.wav", a, 24000); print("kokoro", v, round(len(a)/24000,2))
