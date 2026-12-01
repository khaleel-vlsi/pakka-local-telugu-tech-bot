import os, re, glob, json, textwrap
from PIL import Image, ImageDraw, ImageFont
Image.ANTIALIAS = Image.LANCZOS
from moviepy.editor import (
    VideoFileClip, AudioFileClip, ImageClip,
    CompositeVideoClip, CompositeAudioClip, concatenate_videoclips
)

meta = json.load(open("video_meta.json", encoding="utf-8"))
W, H = 720, 1280
script_text = meta["script"]

telugu_fonts = glob.glob("/usr/share/fonts/**/NotoSansTelugu*.ttf", recursive=True)
FONT_PATH = next(iter(telugu_fonts)) if telugu_fonts else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

voice_audio = AudioFileClip("voice.mp3")
target_duration = min(voice_audio.duration, 56.0)
voice_audio = voice_audio.subclip(0, target_duration)
final_audio = CompositeAudioClip([voice_audio.volumex(1.15), AudioFileClip("tech_bgm.wav")])

clip_files = sorted(glob.glob("clip_*.mp4"), key=lambda x: int(re.search(r'(\d+)', x).group(1)))
clips = []
for vf in clip_files:
    rc = VideoFileClip(vf).without_audio()
    rc = rc.subclip(0, min(rc.duration, 4.0))
    rc = rc.resize(height=H).crop(x_center=rc.w / 2, width=W, height=H)
    clips.append(rc)

base_video = concatenate_videoclips(clips, method="compose").subclip(0, target_duration)

# Top Red Hook Header Banner
top_banner = Image.new("RGBA", (W, 105), (215, 25, 25, 235))
bd = ImageDraw.Draw(top_banner)
font_top = ImageFont.truetype(FONT_PATH, 40)
bd.text((W // 2, 52), meta.get("hook_banner", "లేటెస్ట్ టెక్ న్యూస్"), fill=(255, 255, 255, 255), font=font_top, anchor="mm")
top_banner.save("top_banner.png")
top_clip = ImageClip("top_banner.png").set_start(0).set_duration(target_duration).set_position(("center", 80))

def fmt_srt(sec):
    h, m, s = int(sec // 3600), int((sec % 3600) // 60), int(sec % 60)
    ms = int((sec - int(sec)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

raw_phrases = [p.strip() for p in re.split(r'(?<=[.!?।,])\s+', script_text) if p.strip()]
phrases = [" ".join(p.split()[i:i+5]) for p in raw_phrases for i in range(0, len(p.split()), 5)]
total_chars = max(sum(len(p) for p in phrases), 1)

sub_clips = [base_video, top_clip]
font_sub = ImageFont.truetype(FONT_PATH, 38)
cur_s = 0.0

with open("captions.srt", "w", encoding="utf-8") as srt_out:
    for idx, phrase in enumerate(phrases, 1):
        dur = target_duration * (len(phrase) / total_chars)
        end_s = min(cur_s + dur, target_duration)
        if end_s - cur_s < 0.25:
            continue
        srt_out.write(f"{idx}\n{fmt_srt(cur_s)} --> {fmt_srt(end_s)}\n{phrase}\n\n")
        wrapped = "\n".join(textwrap.wrap(phrase, width=22)[:2])
        cap_img = Image.new("RGBA", (W, 160), (0, 0, 0, 215))
        d = ImageDraw.Draw(cap_img)
        d.multiline_text((W // 2, 80), wrapped, fill=(255, 230, 50, 255), font=font_sub, anchor="mm", align="center", stroke_width=2, stroke_fill=(0, 0, 0, 255))
        cap_path = f"sub_{idx}.png"
        cap_img.save(cap_path)
        sub_clips.append(ImageClip(cap_path).set_start(cur_s).set_duration(end_s - cur_s).set_position(("center", 900)))
        cur_s = end_s

print(f"3. Rendering Short with {len(sub_clips) - 2} yellow Telugu subtitle overlays...", flush=True)
final_video = CompositeVideoClip(sub_clips).set_audio(final_audio)
final_video.write_videofile("youtube_ready_short.mp4", fps=24, codec="libx264", audio_codec="aac", logger=None)
print("4. Short rendered cleanly! Handing off to upload.py...", flush=True)
