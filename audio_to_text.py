import speech_recognition as sr
import keyboard
import threading
import winsound
import pyperclip
import re
import time

# --- Configuration ---
HOTKEY_ARABIC = 'ctrl+shift+z'
HOTKEY_ENGLISH = 'ctrl+shift+x'
SUBMIT_HOTKEY = 'ctrl+shift+q'

# --- Main Script ---
recognizer = sr.Recognizer()
is_recording = False
current_language = 'ar-EG'
frames = []
frames_lock = threading.Lock()
recording_thread = None

# متغيرات لالتقاط إعدادات المايكروفون تلقائياً
mic_sample_rate = None
mic_sample_width = None

# الأصوات
def play_start_sound(): winsound.Beep(1000, 200)
def play_stop_sound(): winsound.Beep(700, 200)
def play_submit_sound(): winsound.Beep(1300, 150)
def play_success_sound(): winsound.Beep(1800, 100)

def fix_arabic_text(text):
    exceptions = ["الله", "له", "عليه", "إليه", "عنه", "منه", "به", "هذه", "فواكه", "مياه", "وجوه", "تجاه", "شبه", "أنه", "لأنه", "كأنه"]
    def replace_haa(match):
        word = match.group(0)
        if word in exceptions or word.endswith('ته'):
            return word
        return word[:-1] + 'ة'
    return re.sub(r'\b\w*ه\b', replace_haa, text)

def apply_voice_commands(text, lang_code):
    if lang_code.startswith('ar'):
        replacements = {
            r'\b(?:نقطتين|نقطتان)\b': ':',
            r'\bسطر\s+جديد\b': '\r\n',
            r'\bسطر\b': '\r\n',
            r'\b(?:فاصله|فاصلة)\b': '،',
            r'\b(?:شخطة|شحطة|شرطة)\b': '-',
            r'\b(?:علامة|علامه)\s+استفهام\b': '؟'
        }
    else:
        replacements = {
            r'\bcolon\b': ':',
            r'\bnew\s+line\b': '\r\n',
            r'\bcomma\b': ',',
            r'\bdash\b': '-',
            r'\bquestion\s+mark\b': '?'
        }
    for pattern, symbol in replacements.items():
        text = re.sub(pattern, symbol, text)
    text = re.sub(r'\s+:', ':', text)
    text = re.sub(r'\s+،', '،', text)
    text = re.sub(r'\s+,', ',', text)
    text = re.sub(r'\s+؟', '؟', text)
    text = re.sub(r'\s+\?', '?', text)
    text = re.sub(r'[ \t]+\r\n', '\r\n', text)
    text = re.sub(r'\r\n[ \t]+', '\r\n', text)
    return text.strip(' \t')

def process_audio_frames(frames_to_process, lang_code):
    if not frames_to_process or mic_sample_rate is None:
        return
    
    print("[-] Processing...")
    # هنا نستخدم الإعدادات التلقائية للمايكروفون الخاص بك
    audio_data = sr.AudioData(b"".join(frames_to_process), mic_sample_rate, mic_sample_width)
    
    try:
        text = recognizer.recognize_google(audio_data, language=lang_code)
        
        if lang_code.startswith('ar'):
            text = fix_arabic_text(text)
            
        text = apply_voice_commands(text, lang_code)
        
        if not text.endswith('\r\n'):
            text += ' '
            
        pyperclip.copy(text)
        time.sleep(0.05) 
        keyboard.press_and_release('ctrl+v')
        
        play_success_sound()
        print(f"[+] Success: {text.strip()}")

    except sr.UnknownValueError:
        print("[!] Segment could not be understood (Maybe silence or noise?).")
    except sr.RequestError as e:
        print(f"[!] Network API error: {e}")

def continuous_recorder():
    global frames, mic_sample_rate, mic_sample_width
    with sr.Microphone() as source:
        # التقاط الإعدادات الصحيحة للمايكروفون الخاص بك
        mic_sample_rate = source.SAMPLE_RATE
        mic_sample_width = source.SAMPLE_WIDTH
        
        recognizer.adjust_for_ambient_noise(source, duration=0.2)
        while is_recording:
            try:
                buffer = source.stream.read(source.CHUNK)
                with frames_lock:
                    frames.append(buffer)
            except Exception as e:
                print(f"Error reading audio stream: {e}")
                break

def submit_and_continue():
    if not is_recording:
        return
    
    with frames_lock:
        if not frames:
            return
        frames_to_submit = frames[:]
        frames.clear()
    
    play_submit_sound()
    threading.Thread(target=process_audio_frames, args=(frames_to_submit, current_language)).start()

def toggle_recording_session(lang_code):
    global is_recording, current_language, frames, recording_thread
    if not is_recording:
        is_recording = True
        current_language = lang_code
        frames.clear()
        play_start_sound()
        recording_thread = threading.Thread(target=continuous_recorder)
        recording_thread.start()
        print(f"\n[+] Recording started.")
    else:
        is_recording = False
        play_stop_sound()
        submit_and_continue()
        print("[-] Recording stopped.")

keyboard.add_hotkey(HOTKEY_ARABIC, lambda: toggle_recording_session('ar-EG'))
keyboard.add_hotkey(HOTKEY_ENGLISH, lambda: toggle_recording_session('en-US'))
keyboard.add_hotkey(SUBMIT_HOTKEY, submit_and_continue)

print("="*50)
print("Script is running (Fixed Mic Audio Quality & Success Sound).")
print(f"Start: {HOTKEY_ARABIC} / {HOTKEY_ENGLISH}")
print(f"Submit: {SUBMIT_HOTKEY}")
print("="*50)

keyboard.wait()