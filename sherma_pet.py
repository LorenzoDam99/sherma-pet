"""
Sherma Desktop Pet – Hollow Knight: Silksong
Idle con Sherma.webp, ogni tot cammina e canta.
Click destro → menu audio / esci.
Click sinistro → trascina.
"""
import os
import random
import tkinter as tk
from PIL import Image, ImageTk
import pygame.mixer as mixer

# ── Costanti ────────────────────────────────────────────────────────────────
ASSETS_DIR   = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
FRAMES_DIR   = os.path.join(ASSETS_DIR, "frames")
AUDIO_FILE   = os.path.join(ASSETS_DIR, "audio.wav")
IDLE_FILE    = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Sherma.webp")

IDLE_HEIGHT  = 220       # altezza pet in pixel
WALK_SPEED   = 2         # px per tick
ANIM_MS      = 50        # ms tra frame (~20 fps)
IDLE_MIN_MS  = 20_000
IDLE_MAX_MS  = 50_000
TASKBAR_PX   = 48
FRAME_SKIP   = 2         # carica 1 frame ogni N (riduce memoria)

CHROMA_WIN   = "#ff00ff"          # magenta puro – più affidabile su Windows
CHROMA_RGB   = (255, 0, 255)
VOLUME       = 0.5                # volume audio 0.0 – 1.0

import numpy as np

def scale_to_height(img: Image.Image, h: int) -> Image.Image:
    w0, h0 = img.size
    return img.resize((int(w0 * h / h0), h), Image.LANCZOS)


def composite(img: Image.Image, size: tuple) -> Image.Image:
    """Componi img RGBA su sfondo CHROMA_RGB; forza pixel esatti per la trasparenza finestra."""
    data = np.array(img.convert("RGBA"))
    alpha = data[:, :, 3]

    # Crea output RGB riempito col colore chroma
    out = np.full((size[1], size[0], 3), CHROMA_RGB, dtype=np.uint8)

    # Offset di centraggio
    ox = (size[0] - img.width)  // 2
    oy = (size[1] - img.height) // 2
    ox, oy = max(0, ox), max(0, oy)

    # Incolla solo i pixel opachi (alpha >= 128)
    mask = alpha >= 128
    rows, cols = np.where(mask)
    dr, dc = rows + oy, cols + ox
    valid = (dr < size[1]) & (dc < size[0])
    out[dr[valid], dc[valid]] = data[rows[valid], cols[valid], :3]

    return Image.fromarray(out, "RGB")


class ShermaPet:

    def __init__(self):
        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.wm_attributes("-transparentcolor", CHROMA_WIN)
        self.root.configure(bg=CHROMA_WIN)

        self.sw = self.root.winfo_screenwidth()
        self.sh = self.root.winfo_screenheight()

        print("Caricamento asset...")
        self._load_assets()
        print(f"Pronti: {len(self.ph_walk)} frame walk, idle OK")

        # Canvas unico per tutta la vita dell'app
        self.canvas = tk.Canvas(
            self.root,
            width=self.pw, height=self.ph,
            bg=CHROMA_WIN, highlightthickness=0
        )
        self.canvas.pack()

        # Crea l'oggetto immagine una volta sola e aggiornalo con itemconfig
        self._img_item = self.canvas.create_image(0, 0, anchor="nw", image=self.ph_idle)

        # Stato
        self.audio_on  = True
        self.walking   = False
        self.direction = 1
        self.frame_idx = 0

        self.x = (self.sw - self.pw) // 2
        self.y = self.sh - self.ph - TASKBAR_PX
        self._set_pos(self.x, self.y)

        # Audio
        try:
            mixer.init(frequency=44100, size=-16, channels=2, buffer=2048)
            mixer.music.load(AUDIO_FILE)
            mixer.music.set_volume(VOLUME)
            self.audio_ok = True
            print("Audio OK")
        except Exception as e:
            print(f"Audio non disponibile: {e}")
            self.audio_ok = False

        # Menu
        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label="Audio: ON", command=self._toggle_audio)
        self.menu.add_separator()
        self.menu.add_command(label="Chiudi", command=self._quit)
        self.canvas.bind("<Button-3>", self._show_menu)

        # Drag
        self.canvas.bind("<Button-1>",  self._drag_start)
        self.canvas.bind("<B1-Motion>", self._drag_motion)

        self._schedule_walk()
        self.root.mainloop()

    # ── Caricamento ──────────────────────────────────────────────────────────

    def _load_assets(self):
        # Leggi dimensioni dai frame walk
        files = sorted(f for f in os.listdir(FRAMES_DIR) if f.endswith(".png"))
        if not files:
            raise RuntimeError("Nessun frame in assets/frames/ – eseguire extract_assets.py")

        sample = Image.open(os.path.join(FRAMES_DIR, files[0]))
        self.pw, self.ph = sample.size   # larghezza e altezza finestra

        # Idle centrata nella finestra
        idle_raw    = Image.open(IDLE_FILE).convert("RGBA")
        idle_scaled = scale_to_height(idle_raw, self.ph)
        self.ph_idle = ImageTk.PhotoImage(composite(idle_scaled, (self.pw, self.ph)))

        # Walk frames pre-convertiti (ogni FRAME_SKIP frame)
        self.ph_walk         = []
        self.ph_walk_flipped = []

        selected = files[::FRAME_SKIP]
        for fname in selected:
            img  = Image.open(os.path.join(FRAMES_DIR, fname)).convert("RGBA")
            comp = composite(img, (self.pw, self.ph))
            self.ph_walk.append(ImageTk.PhotoImage(comp))

            comp_f = composite(img.transpose(Image.FLIP_LEFT_RIGHT), (self.pw, self.ph))
            self.ph_walk_flipped.append(ImageTk.PhotoImage(comp_f))

    # ── Disegno ──────────────────────────────────────────────────────────────

    def _show(self, photo: ImageTk.PhotoImage):
        self.canvas.itemconfig(self._img_item, image=photo)

    def _set_pos(self, x: int, y: int):
        self.root.geometry(f"{self.pw}x{self.ph}+{x}+{y}")

    # ── Walk ─────────────────────────────────────────────────────────────────

    def _schedule_walk(self):
        delay = random.randint(IDLE_MIN_MS, IDLE_MAX_MS)
        self.root.after(delay, self._start_walk)

    def _start_walk(self):
        self.walking   = True
        self.frame_idx = 0
        self.direction = 1 if self.x < self.sw // 2 else -1

        if self.audio_on and self.audio_ok:
            mixer.music.play()

        self._animate()

    def _animate(self):
        if not self.walking:
            return

        pool = self.ph_walk if self.direction == 1 else self.ph_walk_flipped
        self._show(pool[self.frame_idx % len(pool)])
        self.frame_idx += 1

        self.x += self.direction * WALK_SPEED
        self._set_pos(self.x, self.y)

        # Fermati quando l'audio finisce (o al bordo come sicurezza)
        audio_done = self.audio_ok and not mixer.music.get_busy()
        at_edge    = self.x <= 0 or self.x >= self.sw - self.pw
        if audio_done or at_edge:
            self._stop_walk()
            return

        self.root.after(ANIM_MS, self._animate)

    def _stop_walk(self):
        self.walking = False
        if self.audio_ok:
            mixer.music.stop()
        self._show(self.ph_idle)
        self._schedule_walk()

    # ── Drag ─────────────────────────────────────────────────────────────────

    def _drag_start(self, event):
        self._dx = event.x
        self._dy = event.y

    def _drag_motion(self, event):
        self.x = self.root.winfo_x() + event.x - self._dx
        self.y = self.root.winfo_y() + event.y - self._dy
        self._set_pos(self.x, self.y)

    # ── Menu ─────────────────────────────────────────────────────────────────

    def _toggle_audio(self):
        self.audio_on = not self.audio_on
        self.menu.entryconfig(0, label=f"Audio: {'ON' if self.audio_on else 'OFF'}")
        if not self.audio_on and self.audio_ok:
            mixer.music.stop()

    def _show_menu(self, event):
        self.menu.tk_popup(event.x_root, event.y_root)

    def _quit(self):
        if self.audio_ok:
            mixer.quit()
        self.root.destroy()


if __name__ == "__main__":
    ShermaPet()
