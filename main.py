ShortsVision ID
import os
import re
import asyncio
import subprocess
from pathlib import Path

from google import genai
import edge_tts
from PIL import Image, ImageDraw, ImageFont

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

OUT = Path("output")
OUT.mkdir(exist_ok=True)

MODEL = "gemini-3.8-flash"
VOICE = "id-ID-GadisNeural"


def generate_script():
    prompt = """
Buat satu naskah YouTube Shorts bahasa Indonesia.
Tema: fakta unik, sains, sejarah, dan misteri dunia.
Durasi sekitar 35-45 detik.
Awali dengan hook menarik.
Jangan mengarang fakta.
Akhiri dengan pertanyaan singkat.
Hanya keluarkan narasi.
"""
    response = client.models.generate_content(
        model=MODEL,
        contents=prompt
    )
    script = (response.text or "").strip()

    if not script:
        raise RuntimeError("Naskah Gemini kosong.")

    (OUT / "naskah.txt").write_text(script, encoding="utf-8")
    return script


async def generate_voice(script):
    audio = OUT / "narasi.mp3"
    tts = edge_tts.Communicate(script, VOICE)
    await tts.save(str(audio))
    return audio


def get_font(size):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"
    ]

    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)

    return ImageFont.load_default()


def create_card(text, number):
    image = Image.new("RGB", (1080, 1920), (16, 25, 48))
    draw = ImageDraw.Draw(image)

    heading = get_font(48)
    body = get_font(65)

    draw.ellipse((760, 100, 1250, 590), fill=(35, 65, 105))
    draw.ellipse((-250, 1450, 350, 2050), fill=(35, 65, 105))

    draw.text((65, 150), "SHORTSVISION ID",
              font=heading, fill=(255, 205, 80))

    words = text.split()
    lines = []
    current = ""

    for word in words:
        candidate = (current + " " + word).strip()

        if draw.textbbox((0, 0), candidate, font=body)[2] > 940:
            if current:
                lines.append(current)
            current = word
        else:
            current = candidate

    if current:
        lines.append(current)

    y = 850 - len(lines) * 60

    for line in lines:
        draw.text((65, y), line, font=body, fill="white")
        y += 110

    draw.text((65, 1740), f"FAKTA DUNIA | {number}",
              font=heading, fill=(255, 205, 80))

    path = OUT / f"kartu_{number}.png"
    image.save(path)
    return path


def render_video(script, audio):
    sentences = [
        s.strip() for s in re.split(r"(?<=[.!?])\s+", script)
        if s.strip()
    ][:8]

    if not sentences:
        raise RuntimeError("Naskah tidak memiliki kalimat.")

    duration = float(subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(audio)
    ]).decode().strip())

    segment = duration / len(sentences)
    clips = []

    for i, sentence in enumerate(sentences):
        card = create_card(sentence, i + 1)
        clip = OUT / f"scene_{i}.mp4"

        subprocess.run([
            "ffmpeg", "-y",
            "-loop", "1", "-i", str(card),
            "-t", str(segment),
            "-vf", "scale=1080:1920,fps=25,format=yuv420p",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-an", str(clip)
        ], check=True, stdout=subprocess.DEVNULL,
           stderr=subprocess.DEVNULL)

        clips.append(clip)

    listing = OUT / "concat.txt"
    listing.write_text(
        "".join(f"file '{p.resolve()}'\n" for p in clips),
        encoding="utf-8"
    )

    silent = OUT / "silent.mp4"

    subprocess.run([
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(listing),
        "-c", "copy", str(silent)
    ], check=True)

    final = OUT / "ShortsVision_ID.mp4"

    subprocess.run([
        "ffmpeg", "-y",
        "-i", str(silent),
        "-i", str(audio),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "copy",
        "-c:a", "aac",
        "-shortest",
        "-movflags", "+faststart",
        str(final)
    ], check=True)

    print("VIDEO SELESAI:", final)


def main():
    print("1. Membuat naskah...")
    script = generate_script()

    print("2. Membuat narasi...")
    audio = asyncio.run(generate_voice(script))

    print("3. Membuat video...")
    render_video(script, audio)

    print("SELESAI!")


if __name__ == "__main__":
    main()
