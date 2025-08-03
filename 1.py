import os
import re
import subprocess
import numpy as np
from moviepy.editor import VideoFileClip, CompositeVideoClip, ImageClip
from PIL import Image, ImageDraw, ImageFont
import whisper
import textwrap
import json

FONT_PATH = "C:/Windows/Fonts/impact.ttf"
FONT_SIZE = 80
MAX_LINES = 2
PADDING = 35
WORDS_PER_LINE = 5
os.makedirs("output", exist_ok=True)
os.makedirs("transcripts", exist_ok=True)

START_WORDS = ["slide", "follow","question","issue", "here is", "what","so","explain","one","two","three","four","five","six","seven","eight","nine","ten","eleven","twelve"]
CENTER_WORDS = ["philosophy", "book", "paper", "main", "idea","thesis","argument","key","point"]
WHISPER_MODEL = whisper.load_model("base")

def extract_subclip_custom(input_path, start_time, end_time, output_path):
    cmd = [
        "ffmpeg", "-y",
        "-i", input_path,
        "-ss", str(start_time),
        "-to", str(end_time),
        "-c:v", "libx264",
        "-c:a", "aac",
        "-preset", "ultrafast",
        output_path
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def transcribe_audio(video_path):
    return WHISPER_MODEL.transcribe(video_path, fp16=False, word_timestamps=True)

def write_transcript(segments, path):
    with open(path, "w", encoding="utf-8") as f:
        for seg in segments:
            f.write(f"[{seg['start']:.2f}–{seg['end']:.2f}] {seg['text'].strip()}\n")

def load_corrected_words_from_txt(txt_path):
    corrected_text = []
    with open(txt_path, "r", encoding="utf-8") as f:
        for line in f:
            if ']' in line:
                text = line.split(']', 1)[1].strip()
                corrected_text.extend(text.split())
    return corrected_text

def build_segments_from_words(corrected_words, original_words):
    segments = []
    i = 0
    total_words = min(len(corrected_words), len(original_words))

    while i < total_words:
        chunk_words = corrected_words[i:i + WORDS_PER_LINE]
        orig_chunk = original_words[i:i + len(chunk_words)]

        if not orig_chunk:
            break

        segment = {
            "start": orig_chunk[0]['start'],
            "end": orig_chunk[-1]['end'],
            "text": " ".join(chunk_words)
        }
        segments.append(segment)
        i += len(chunk_words)

    return segments

def update_json_text_from_txt(txt_path, json_path):
    corrected_words = load_corrected_words_from_txt(txt_path)

    with open(json_path, "r", encoding="utf-8") as f:
        whisper_segments = json.load(f)

    all_words = [w for seg in whisper_segments if 'words' in seg for w in seg['words']]
    new_segments = build_segments_from_words(corrected_words, all_words)

    # Normalize timestamps to start at 0.0
    if new_segments:
        first_start = new_segments[0]['start']
    else:
        first_start = 0.0

    for seg in new_segments:
        seg['start'] = round(seg['start'] - first_start, 3)
        seg['end'] = round(seg['end'] - first_start, 3)
        duration = seg['end'] - seg['start']
       # if duration < 1.0:
       #     print(f"[Info] Very short segment: {duration:.2f}s — '{seg.get('text', '')[:30]}'")

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(new_segments, f, ensure_ascii=False, indent=2)


def generate_typing_subtitles(subtitles, video_size):
    clips = []
    W, H = video_size

    for segment in subtitles:
        text = segment['text'].strip()
        font_size = FONT_SIZE
        font = ImageFont.truetype(FONT_PATH, font_size)

        while True:
            wrapped = textwrap.wrap(text, width=40)
            if len(wrapped) <= MAX_LINES:
                max_width = max(font.getbbox(line)[2] for line in wrapped)
                if max_width + 2 * PADDING < W:
                    break
            font_size -= 2
            font = ImageFont.truetype(FONT_PATH, font_size)
            if font_size < 50:
                break

        text_height = sum([font.getbbox(line)[3] for line in wrapped]) + (len(wrapped)-1)*10
        img = Image.new("RGBA", (W, text_height + 2 * PADDING), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.rectangle(((0, 0), (W, img.height)), fill=(0, 0, 0, 160))

        y = PADDING
        for line in wrapped:
            bbox = font.getbbox(line)
            text_w = bbox[2]
            draw.text(((W - text_w) / 2, y), line, font=font, fill="white")
            y += bbox[3] + 10

        img_clip = (
            ImageClip(np.array(img))
            .set_duration(segment['end'] - segment['start'])
            .set_start(segment['start'])
            .set_position(("center", H // 2 - 130))
        )
        clips.append(img_clip)
    return clips

def find_segments_by_keywords(segments, START_WORDS, CENTER_WORDS, clip_duration=60, max_duration=180, min_duration=15, video_duration=None):
    selected_clips = []
    words_lower_start = set(w.lower() for w in START_WORDS)
    words_lower_center = set(w.lower() for w in CENTER_WORDS)

    if not video_duration:
        video_duration = segments[-1]['end']  # fallback

    for seg in segments:
        text_lower = seg['text'].lower()
        words_in_seg = set(text_lower.split())

        start = end = None

        if words_lower_start.intersection(words_in_seg):
            start = seg['start']
            end = min(start + clip_duration, video_duration)

        elif words_lower_center.intersection(words_in_seg):
            center = (seg['start'] + seg['end']) / 2
            start = max(center - clip_duration / 2, 0)
            end = min(start + clip_duration, video_duration)

        if start is not None and end is not None and end - start >= min_duration:
            # Include segments that overlap with the time window
            matching = [s for s in segments if s['end'] > start and s['start'] < end]
            if matching and not any(s < end and start < e for (s, e) in selected_clips):
                selected_clips.append((start, end))

    return sorted(selected_clips, key=lambda x: x[0])





def overlay_subtitles(video_path, output_path, subtitles):
    with VideoFileClip(video_path, audio=True) as clip:
        subtitle_clips = generate_typing_subtitles(subtitles, clip.size)
        final = CompositeVideoClip([clip] + subtitle_clips)
        final.write_videofile(
            output_path,
            codec='libx264',
            audio_codec='aac',
            audio=True,
            temp_audiofile='temp-audio.m4a',
            remove_temp=True,
            verbose=False,
            logger=None
        )
        final.close()


def generate_title(transcript_lines):
    all_text = " ".join(line.split("]", 1)[1].strip() for line in transcript_lines if "]" in line)
    sentence_endings = re.compile(r'(?<=[.!?]) +')
    sentences = sentence_endings.split(all_text)
    for sent in sentences:
        clean = re.sub(r'[^a-zA-Z0-9\s]', '', sent).strip()
        if 3 <= len(clean.split()) <= 8:
            return clean.capitalize()
    return "Interesting Topic"

def filter_segments(segments, start, end):
    filtered = []
    for seg in segments:
        if (
            seg['end'] > start and
            seg['start'] < end and
            seg['end'] > seg['start'] and
            seg['text'].strip()
        ):
            filtered.append(seg)
    return filtered

def is_overlapping(new_start, new_end, used_times):
    return any(s < new_end and new_start < e for (s, e) in used_times)


def phase_1(video_path, num_clips, full_segments=None, START_WORDS=None, CENTER_WORDS=None):
    print("🧠 Generating shorts from given transcription..." if full_segments else "🧐 Transcribing...")
    clip = VideoFileClip(video_path)
    duration = int(clip.duration)
    step = (duration // num_clips) or 40
    min_dur, max_dur = 40, 180
    used_times = set()
    selected_times = []

    count = 0

    # First try keyword-based selection
    if START_WORDS or CENTER_WORDS:
        keyword_times = find_segments_by_keywords(
            full_segments, START_WORDS or [], CENTER_WORDS or [], clip_duration=120, max_duration=180
        )
        for (start, end) in keyword_times:
            if count >= num_clips:
                break
            selected_times.append((start, end))
            used_times.add((start, end))
            count += 1

    # Fill the rest automatically if needed
    while count < num_clips:
        i = count * step
        start = i
        end = min(start + max_dur, duration)
        if end - start < min_dur:
            break
        if is_overlapping(start, end, used_times):
            count += 1
            continue
        selected_times.append((start, end))
        used_times.add((start, end))
        count += 1

    for idx, (start, end) in enumerate(selected_times, 1):
        temp_clip = f"output/temp_{idx}.mp4"
        extract_subclip_custom(video_path, start, end, temp_clip)

        if full_segments:
            segments = filter_segments(full_segments, start, end)
            short_segments = [
                {**seg, "start": max(seg["start"] - start, 0), "end": min(seg["end"] - start, end - start)}
                for seg in segments if seg["end"] > seg["start"]
            ]
        else:
            result = transcribe_audio(temp_clip)
            segments = result["segments"]
            short_segments = filter_segments(segments, 0, end - start)

        write_transcript(short_segments, f"transcripts/short_{idx}.txt")
        with open(f"transcripts/short_{idx}.json", "w", encoding="utf-8") as jf:
            json.dump(short_segments, jf, ensure_ascii=False, indent=2)

        # print(f"[Debug] Saved clip {idx} with {len(short_segments)} segments")

    print(f"✅ Total of {len(selected_times)} shorts created.")
    return len(selected_times)



def phase_2(num_clips, full_link):
    print("🎮 Rendering videos...")
    with open("output/descriptions.txt", "w", encoding="utf-8") as fdesc:
        for i in range(1, num_clips + 1):
            tfile = f"transcripts/short_{i}.txt"
            jfile = f"transcripts/short_{i}.json"

            lines = open(tfile, "r", encoding="utf-8").readlines()

            update_json_text_from_txt(tfile, jfile)
            with open(jfile, "r", encoding="utf-8") as jf:
                segments = json.load(jf)

            overlay_subtitles(f"output/temp_{i}.mp4", f"output/short_{i}.mp4", segments)

            title = generate_title(lines)
            with open(f"output/short_{i}_title.txt", "w", encoding="utf-8") as ftitle:
                ftitle.write(title)

            fdesc.write(f"🎮 {title}\n🔗 Watch full episode here: {full_link}\n#philosophy_of_science #philosophy #philosophy_wednesdays \n\n")
            print(f"✅ short_{i}.mp4 created with title: {title}")

            if not os.path.exists(tfile) or not os.path.exists(jfile):
                print(f"⚠️ Skipping short_{i} due to missing transcript.")
                continue

def main():
 # === Step 1: Ask if user wants to stop at Phase 1 ===
    
    video_path = input("📹 Enter the path to your video file: ").strip()
    full_link = input("🔗 Enter the full YouTube video link: ").strip()
    stop_after_phase_1 = input(
        "⏸️ Do you want to stop after Phase 1 to review the transcription before rendering? (y/n): "
    ).strip().lower() == 'y'
    # === Step 2: Ask how many shorts to generate ===
    while True:
        try:
            num_clips = int(input("🎬 How many shorts do you want to generate?: ").strip())
            break
        except ValueError:
            print("⚠️ Please enter a valid number.")

    # === Step 3: Ask if user already has a transcription ===
    has_transcription = input(
        "📄 Do you already have a transcription of the video? (y/n): "
    ).strip().lower() == 'y'
   

    if has_transcription:
        txt_path = input("📂 Enter the path to your existing .txt transcript: ").strip()
        json_path = input("📂 Enter the path to your existing .json transcript: ").strip()

        if not (os.path.exists(txt_path) and os.path.exists(json_path)):
            print("❌ One or both transcription files do not exist. Please check the paths.")
            return

        with open(json_path, "r", encoding="utf-8") as jf:
            segments = json.load(jf)
        print("✅ Loaded existing transcription.")

    else:
        
        if not os.path.exists(video_path):
            print("❌ Video file not found. Please check the path.")
            return

        print("🧠 Transcribing full video... this may take a while.")
        result = transcribe_audio(video_path)
        segments = result["segments"]

        os.makedirs("transcripts", exist_ok=True)
        txt_path = "transcripts/full_video.txt"
        json_path = "transcripts/full_video.json"

        write_transcript(segments, txt_path)
        with open(json_path, "w", encoding="utf-8") as jf:
            json.dump(segments, jf, ensure_ascii=False, indent=2)
        print(f"✅ Transcription saved to {txt_path} and {json_path}")

    # === Optional Pause for Review ===
    if stop_after_phase_1:
        input("📝 Review the transcription, then press ENTER to continue to Phase 2...")
  
    generated = phase_1(
        video_path=video_path,
        num_clips=num_clips,
        full_segments=segments,
        START_WORDS=START_WORDS,
        CENTER_WORDS=CENTER_WORDS
    )

    # === Step 5: Proceed to Phase 2 ===
    phase_2(generated, full_link)


if __name__ == "__main__":
    main()