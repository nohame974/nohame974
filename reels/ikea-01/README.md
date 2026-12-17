# Reel #1 — « Pourquoi IKEA te fait acheter plus »

Vidéo motion design générée par code (format 9:16, 1080×1920, 30 fps, 41,6 s).

## Contenu

- `ikea_reel_v1.mp4` — la vidéo finale
- `cover.jpg` — miniature (frame de l'accroche)
- `tts.py` — génération de la voix off (edge-tts, voix fr-FR-HenriNeural) + timings par mot → `timeline.json` + `audio/master.wav`
- `render.py` — rendu des 1 248 frames (Pillow) puis assemblage ffmpeg
- `timeline.json` — timing des 9 scènes et de chaque mot

## Régénérer

```bash
pip install pillow numpy edge-tts
# ffmpeg statique dans /tmp/ff (ajuster FFMPEG dans tts.py)
python3 tts.py       # voix off + timings
python3 render.py    # frames/
ffmpeg -framerate 30 -i frames/%05d.png -i audio/master.wav \
  -c:v libx264 -pix_fmt yuv420p -crf 20 -c:a aac -b:a 160k out.mp4
```

## À vérifier avant publication

- Statistique « 6 achats sur 10 non prévus » : source à citer en description.
