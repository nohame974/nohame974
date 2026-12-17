import asyncio, json, subprocess, wave, os
import edge_tts

VOICE = "fr-FR-HenriNeural"
RATE = "+10%"

LINES = [
    dict(id="s1", kw="manipule", text="IKEA te manipule. Et c'est fait exprès."),
    dict(id="s2", kw="2 kilomètres", text="Le parcours moyen dans un IKEA, c'est 2 kilomètres à pied."),
    dict(id="s3", kw="forcé", text="Un seul chemin, forcé. Impossible d'aller droit au rayon qui t'intéresse."),
    dict(id="s4", kw="tout", text="Les flèches te font traverser tout le showroom. Chaque fois."),
    dict(id="s5", kw="projettes", text="D'abord les pièces témoins : tu projettes ta vie dans chaque salon."),
    dict(id="s6", kw="plus longtemps", text="Ensuite le restaurant : tu restes plus longtemps, donc tu achètes plus."),
    dict(id="s7", kw="1 euro", text="Et à la sortie, le hot dog à 1 euro : la récompense qui te fait revenir."),
    dict(id="s8", kw="6 sur 10", text="Résultat : 6 achats sur 10 n'étaient pas prévus."),
    dict(id="s9", kw="IKEA", text="Abonne-toi, et commente IKEA pour la partie 2."),
]

async def synth(line):
    com = edge_tts.Communicate(line["text"], VOICE, rate=RATE, boundary="WordBoundary")
    mp3 = f"audio/{line['id']}.mp3"
    words = []
    with open(mp3, "wb") as f:
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append(dict(text=chunk["text"],
                                  offset=chunk["offset"] / 1e7,
                                  duration=chunk["duration"] / 1e7))
    return words

async def main():
    for line in LINES:
        words = await synth(line)
        line["words"] = words
        print(line["id"], len(words), "words")

asyncio.run(main())

# convert to wav 48k stereo and measure durations
LEAD = 0.55   # silence before first line
GAP = 0.38    # silence between lines
TAIL = 1.2    # end padding

def wav_len(p):
    with wave.open(p) as w:
        return w.getnframes() / w.getframerate()

FFMPEG = "/tmp/ff/ffmpeg-7.0.2-amd64-static/ffmpeg"
subprocess.run(f"{FFMPEG} -y -loglevel error", shell=True, check=False)
timeline = []
t = LEAD
for line in LINES:
    wav = f"audio/{line['id']}.wav"
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", f"audio/{line['id']}.mp3",
                    "-ar", "48000", "-ac", "2", wav], check=True)
    d = wav_len(wav)
    timeline.append(dict(id=line["id"], text=line["text"], kw=line["kw"],
                         start=round(t, 3), dur=round(d, 3), words=line["words"]))
    t += d + GAP
total = t - GAP + TAIL
for s in timeline:
    s["end"] = round(s["start"] + s["dur"], 3)
json.dump(dict(total=round(total, 3), fps=30, scenes=timeline), open("timeline.json", "w"), ensure_ascii=False, indent=1)

# build master audio track
import numpy as np
master = np.zeros((int(total * 48000), 2), dtype=np.float32)
for s in timeline:
    with wave.open(f"audio/{s['id']}.wav") as w:
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, 2).astype(np.float32) / 32768
    i0 = int(s["start"] * 48000)
    master[i0:i0 + len(data)] += data
peak = np.abs(master).max()
if peak > 0.98:
    master *= 0.98 / peak
pcm = (master * 32767).astype(np.int16)
with wave.open("audio/master.wav", "w") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000)
    w.writeframes(pcm.tobytes())
print("TOTAL", round(total, 2), "s")
for s in timeline:
    print(s["id"], s["start"], "->", s["end"], "|", s["text"][:50])
