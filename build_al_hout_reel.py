import argparse
import asyncio
import os
import subprocess
import urllib.request
from pathlib import Path

import edge_tts


async def generate_voice(text: str, voice: str, out_audio: str) -> None:
    """توليد تعليق صوتي بالعامية المصرية مجاناً وبلا حدود عبر edge-tts."""
    communicate = edge_tts.Communicate(text=text, voice=voice, rate="+4%")
    await communicate.save(out_audio)


def get_duration(media_path: str) -> float:
    """حساب مدة ملف الصوت أو الفيديو بالثواني باستخدام ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        media_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(result.stdout.strip())


def build_reel(video_url: str, script_text: str, logo_path: str, music_path: str, out_path: str, voice: str) -> None:
    out_file = Path(out_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    raw_video = str(out_file.with_suffix(".raw.mp4"))
    voice_mp3 = str(out_file.with_suffix(".voice.mp3"))

    # 1. تحميل الفيديو الخلفي المجاني من Pexels
    req = urllib.request.Request(video_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req) as resp, open(raw_video, "wb") as f:
        f.write(resp.read())

    # 2. توليد الصوت المصري المجاني
    asyncio.run(generate_voice(script_text, voice, voice_mp3))
    voice_duration = get_duration(voice_mp3) + 0.6

    # 3. تجميع الفيديو 9:16 عبر FFmpeg (خفيف على أجهزة الويندوز الضعيفة)
    has_logo = bool(logo_path and os.path.exists(logo_path))
    has_music = bool(music_path and os.path.exists(music_path))

    inputs = ["-stream_loop", "-1", "-i", raw_video, "-i", voice_mp3]
    filter_parts = [
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,eq=brightness=-0.06:contrast=1.08,setsar=1[bg]"
    ]

    video_map = "[bg]"
    next_idx = 2

    if has_logo:
        inputs.extend(["-i", logo_path])
        filter_parts.append(f"[{next_idx}:v]scale=220:-1[logo]")
        filter_parts.append("[bg][logo]overlay=W-w-40:60[vout]")
        video_map = "[vout]"
        next_idx += 1

    if has_music:
        inputs.extend(["-stream_loop", "-1", "-i", music_path])
        filter_parts.append(f"[{next_idx}:a]volume=0.14[bgm]")
        filter_parts.append("[1:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]")
        audio_map = "[aout]"
    else:
        audio_map = "1:a"

    cmd = [
        "ffmpeg",
        "-y",
        *inputs,
        "-filter_complex",
        ";".join(filter_parts),
        "-map",
        video_map,
        "-map",
        audio_map,
        "-t",
        f"{voice_duration:.2f}",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-movflags",
        "+faststart",
        str(out_file),
    ]

    subprocess.run(cmd, check=True)

    # تنظيف الملفات المؤقتة
    for tmp in (raw_video, voice_mp3):
        if os.path.exists(tmp):
            os.remove(tmp)

    print(f"DONE: {out_file}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AL-HOUT Free AI Reel Builder (edge-tts + FFmpeg)")
    parser.add_argument("--video-url", required=True, help="Direct MP4 URL from Pexels")
    parser.add_argument("--script", required=True, help="Egyptian Arabic voiceover text")
    parser.add_argument("--logo", default="", help="Path to AL-HOUT PNG logo")
    parser.add_argument("--music", default="", help="Path to calm corporate MP3 background music")
    parser.add_argument("--out", required=True, help="Output MP4 file path")
    parser.add_argument("--voice", default="ar-EG-ShakirNeural", help="edge-tts Egyptian Arabic voice")
    args = parser.parse_args()

    build_reel(args.video_url, args.script, args.logo, args.music, args.out, args.voice)