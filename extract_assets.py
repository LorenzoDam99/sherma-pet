"""
Estrae frame (con chroma key) e audio da sprite.mp4.
Eseguire una volta sola prima di avviare sherma_pet.py
"""
import os
import numpy as np
from PIL import Image
from moviepy import VideoFileClip

TARGET_HEIGHT = 220   # altezza in pixel del pet sullo schermo
CHROMA_TOL   = 60    # tolleranza rimozione verde (0-255, aumenta se restano bordi verdi)


def remove_green(frame_rgb: np.ndarray) -> Image.Image:
    img  = Image.fromarray(frame_rgb).convert("RGBA")
    data = np.array(img, dtype=np.int32)

    r, g, b = data[:,:,0], data[:,:,1], data[:,:,2]

    # Pixel "verdi": il canale G supera nettamente R e B
    mask = (g > CHROMA_TOL) & (g - r > 30) & (g - b > 30)

    data[mask, 3] = 0          # rendi trasparente
    data[mask, 0] = 0
    data[mask, 1] = 0
    data[mask, 2] = 0

    return Image.fromarray(data.astype(np.uint8))


def find_crop_box(img: Image.Image, padding=10):
    """Riquadro del personaggio (ignora sfondo trasparente)."""
    alpha = np.array(img)[:, :, 3]
    rows  = np.any(alpha > 20, axis=1)
    cols  = np.any(alpha > 20, axis=0)
    if not rows.any():
        return None
    r0, r1 = int(np.where(rows)[0][0]),  int(np.where(rows)[0][-1])
    c0, c1 = int(np.where(cols)[0][0]),  int(np.where(cols)[0][-1])
    w, h   = img.size
    r0 = max(0, r0 - padding)
    r1 = min(h, r1 + padding)
    c0 = max(0, c0 - padding)
    c1 = min(w, c1 + padding)
    return (c0, r0, c1, r1)


def scale_to_height(img: Image.Image, height: int) -> Image.Image:
    w, h  = img.size
    ratio = height / h
    return img.resize((int(w * ratio), height), Image.LANCZOS)


def extract_assets():
    os.makedirs("assets/frames", exist_ok=True)

    print("Caricamento video...")
    clip = VideoFileClip("sprite.mp4")

    # ── Audio ──────────────────────────────────────────────────────────────
    print("Estrazione audio...")
    clip.audio.write_audiofile("assets/audio.wav", logger=None)
    print("  -> assets/audio.wav")

    # ── Frame ──────────────────────────────────────────────────────────────
    fps        = clip.fps           # 30
    total_est  = int(clip.duration * fps)
    crop_box   = None               # determinato dal primo frame valido

    print(f"Estrazione {total_est} frame circa (chroma key)...")
    saved = 0
    for i, raw in enumerate(clip.iter_frames(fps=fps, dtype="uint8")):
        img = remove_green(raw)

        # Calcola il crop dalla prima immagine con contenuto visibile
        if crop_box is None:
            box = find_crop_box(img)
            if box is not None:
                crop_box = box
                print(f"  Riquadro personaggio rilevato: {crop_box}")

        if crop_box:
            img = img.crop(crop_box)

        img = scale_to_height(img, TARGET_HEIGHT)
        img.save(f"assets/frames/{i:04d}.png")
        saved += 1

        if i % 30 == 0:
            pct = int(100 * i / max(total_est, 1))
            print(f"  {pct}% — frame {i}/{total_est}")

    clip.close()
    print(f"\nDone! {saved} frame salvati in assets/frames/")
    print("Ora puoi avviare sherma_pet.py")


if __name__ == "__main__":
    extract_assets()
