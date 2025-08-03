import os
import json
import numpy as np
from moviepy.editor import VideoFileClip, CompositeVideoClip, ImageClip
from PIL import Image, ImageDraw, ImageFont
import textwrap

# === Settings ===
FONT_PATH = "C:/Windows/Fonts/impact.ttf"  # Adjust if needed
FONT_SIZE = 90
WORDS_PER_LINE = 5
MAX_LINES = 2
PADDING = 30
# ================

def load_corrected_words(txt_path):
    corrected_words = []
    with open(txt_path, "r", encoding="utf-8") as f:
        for line in f:
            if "]" in line:
                text = line.split("]", 1)[1].strip()
                corrected_words.extend(text.split())
    return corrected_words

def update_segment_texts(json_path, corrected_words):
    with open(json_path, "r", encoding="utf-8") as f:
        segments = json.load(f)

    # Flatten all original words (split by space from original texts)
    original_word_count = sum(len(seg["text"].split()) for seg in segments)
    corrected_index = 0

    for seg in segments:
        word_count = len(seg["text"].split())
        if corrected_index + word_count > len(corrected_words):
            break
        corrected_text = " ".join(corrected_words[corrected_index:corrected_index + word_count])
        seg["text"] = corrected_text
        corrected_index += word_count

    return segments

            

    return segments

def build_subtitle_segments(corrected_words, original_words):
    segments = []
    i = 0
    while i < len(corrected_words) and i < len(original_words):
        chunk_words = corrected_words[i:i+WORDS_PER_LINE]
        chunk_original = original_words[i:i+len(chunk_words)]
        if not chunk_original:
            break
        seg = {
            "start": chunk_original[0]['start'],
            "end": chunk_original[-1]['end'],
            "text": " ".join(chunk_words)
        }
        segments.append(seg)
        i += len(chunk_words)
    return segments

def generate_typing_subtitles(subtitles, video_size):
    W, H = video_size
    clips = []
    for seg in subtitles:
        text = seg['text']
        font_size = FONT_SIZE
        font = ImageFont.truetype(FONT_PATH, font_size)
        
        # Fit text to 2 lines max
        while True:
            wrapped = textwrap.wrap(text, width=40)
            if len(wrapped) <= MAX_LINES:
                max_width = max(font.getbbox(line)[2] for line in wrapped)
                if max_width + 2 * PADDING < W:
                    break
            font_size -= 2
            if font_size < 30:
                break
            font = ImageFont.truetype(FONT_PATH, font_size)

        height = sum(font.getbbox(line)[3] for line in wrapped) + (len(wrapped) - 1) * 10
        img = Image.new("RGBA", (W, height + 2 * PADDING), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.rectangle(((0, 0), (W, img.height)), fill=(0, 0, 0, 160))

        y = PADDING
        for line in wrapped:
            w = font.getbbox(line)[2]
            draw.text(((W - w) / 2, y), line, font=font, fill="white")
            y += font.getbbox(line)[3] + 10

        clip = (
            ImageClip(np.array(img))
            .set_start(seg['start'])
            .set_duration(seg['end'] - seg['start'])
            .set_position(("center", H // 2 - 130))
        )
        clips.append(clip)
    return clips

def burn_subtitles(video_path, txt_path, json_path, output_path):
    print("📥 Loading corrected .txt and original .json...")
    corrected_words = load_corrected_words(txt_path)
    updated_segments = update_segment_texts(json_path, corrected_words)

    print("🎬 Loading video...")
    video = VideoFileClip(video_path)

    # Build subtitle segments for rendering (based on updated word list)
   # Each segment becomes a subtitle line
    subtitle_segments = updated_segments  # Already have start, end, and text


    subtitle_clips = generate_typing_subtitles(subtitle_segments, video.size)

    print("🔥 Burning subtitles...")
    final = CompositeVideoClip([video] + subtitle_clips)
    final.write_videofile(output_path, codec="libx264", audio_codec="aac")

    print(f"✅ Subtitled video saved to: {output_path}")

    # Save updated JSON with corrected word texts
    with open(json_path, "w", encoding="utf-8") as jf:
        json.dump(updated_segments, jf, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    video_path = input("📹 Path to .mp4: ").strip()
    txt_path = input("📝 Path to corrected .txt: ").strip()
    json_path = input("🔢 Path to original .json: ").strip()

    output_path = os.path.join(os.path.dirname(video_path), "subtitled_output.mp4")
    burn_subtitles(video_path, txt_path, json_path, output_path)
