import whisper
import subprocess
import os
import json

WORDS= ["follow me", "slide", "move on", "move to"]

def download_audio(youtube_url):
    print("🎬 Downloading audio with yt-dlp...")
    audio_file = "audio.mp3"
    cmd = ["yt-dlp", "-x", "--audio-format", "mp3", "-o", audio_file, youtube_url]
    subprocess.run(cmd, check=True)
    return audio_file

def transcribe_audio(audio_file, save_path="full_transcription.json"):
    print("🧠 Transcribing with Whisper...")
    model = whisper.load_model("base")
    result = model.transcribe(audio_file, word_timestamps=True)
    
    # Save full transcription
    with open(save_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(f"📄 Full transcription saved to '{save_path}'")
    
    return result

def load_transcription(file_path):
    print(f"📂 Loading transcription from '{file_path}'...")
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)

def find_slide_events(transcription):
    print("🔍 Searching for slide-related events...")
    slide_events = []
    for segment in transcription['segments']:
        text = segment['text'].lower()
        if any(word in text for word in WORDS):
            timestamp = segment['start']
            slide_events.append((timestamp, segment['text']))
    return slide_events

def save_events_to_file(events, filename="slide_events.txt"):
    print(f"💾 Saving {len(events)} event(s) to '{filename}'...")
    with open(filename, "w", encoding="utf-8") as f:
        for timestamp, text in events:
            hours = int(timestamp // 3600)
            mins = int((timestamp % 3600) // 60)
            secs = int(timestamp % 60)
            f.write(f"{hours:02d}:{mins:02d}:{secs:02d} - {text.strip()}\n")

def main():
    use_existing = input("📝 Do you already have a transcription file? (y/n): ").strip().lower()

    try:
        if use_existing == 'y':
            transcription_path = input("📄 Enter the path to your transcription file (.json): ").strip()
            transcription = load_transcription(transcription_path)
        else:
            youtube_url = input("🔗 Enter the YouTube video link: ").strip()
            audio_file = download_audio(youtube_url)
            transcription = transcribe_audio(audio_file)

        events = find_slide_events(transcription)
        save_events_to_file(events)
        print("✅ Done! Check 'slide_events.txt' for timestamps.")

    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        if os.path.exists("audio.mp3"):
            os.remove("audio.mp3")
            print("🧹 Cleaned up temporary audio file.")
    while True:
        os.system('PowerShell -Command "Add-Type –AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak(\'alarm alarm your code has finished alarm\');"')

if __name__ == "__main__":
    main()