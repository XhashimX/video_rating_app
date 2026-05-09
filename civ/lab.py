import os
import json
import shutil
import subprocess
import re
import questionary
from pathlib import Path

# ==========================================
# CONSTANTS & PATHS
# ==========================================
USER_HOME = str(Path.home())
DEFAULT_DOWNLOADS = os.path.join(USER_HOME, "Downloads")
LAB_FOLDER = r"C:\Users\Stark\Download\myhome\video_rating_app\NS\TikTok\ELO TIK\lab"
JSON_DB_PATH = r"C:\Users\Stark\Download\myhome\video_rating_app\civ\lab_metadata.json"

# ==========================================
# 1. JSON DATABASE PARSER
# ==========================================
def load_metadata_db(json_path):
    print("\n[+] Loading & Parsing JSON Metadata...")
    if not os.path.exists(json_path):
        print(f"[-] ERROR: JSON file not found at {json_path}")
        return {}

    with open(json_path, 'r', encoding='utf-8') as f:
        try:
            data = json.load(f)
        except Exception as e:
            print(f"[-] ERROR parsing JSON: {e}")
            return {}

    db = {}

    def traverse(obj):
        if isinstance(obj, dict):
            title = None
            if 'metadata' in obj and 'displayName' in obj['metadata']:
                title = obj['metadata']['displayName'].replace('.webp', '').replace('.jpg', '').replace('.jpeg', '').replace('.png', '').strip()
            
            prompt = None
            if 'image' in obj and 'generatedImage' in obj['image'] and 'prompt' in obj['image']['generatedImage']:
                prompt = obj['image']['generatedImage']['prompt'].strip()

            if title or prompt:
                id1 = obj.get('name')
                id2 = obj.get('primaryMediaId') if 'metadata' in obj else None
                id3 = obj.get('workflowId')

                ids =[i for i in[id1, id2, id3] if i]
                for uid in ids:
                    short_id = uid.split('-')[0]
                    if short_id not in db:
                        db[short_id] = {'title': None, 'prompt': None}
                    if title: db[short_id]['title'] = title
                    if prompt: db[short_id]['prompt'] = prompt

            for val in obj.values():
                traverse(val)
        elif isinstance(obj, list):
            for item in obj:
                traverse(item)

    traverse(data)
    print(f"[+] Successfully loaded {len(db)} unique image records from JSON.")
    return db

# ==========================================
# 2. IMAGE SCANNERS (FIXED EXTENSIONS)
# ==========================================

# METHOD 1: Scan by Metadata
def scan_by_metadata(directory):
    print("\n[+] Scanning directory using METHOD 1: METADATA")
    print("[~] Extracting ALL metadata (including C2PA) to find 'Google' signature...")
    
    try:
        # أضفنا كل الامتدادات المحتملة لصور جوجل
        result = subprocess.run([
            'exiftool', '-json', '-a', '-struct', 
            '-ext', 'webp', '-ext', 'jpg', '-ext', 'jpeg', '-ext', 'png', 
            directory
        ], capture_output=True, text=True, encoding='utf-8', errors='replace')
    except FileNotFoundError:
        print("[-] ERROR: Exiftool not found! Make sure exiftool.exe is in your PATH.")
        return []

    if not result.stdout.strip(): return[]

    try:
        exif_data = json.loads(result.stdout)
    except Exception as e:
        print(f"[-] Error parsing exiftool output: {e}")
        return[]

    google_images =[]
    google_pattern = re.compile(r'(?:^|[^a-zA-Z])google(?:[^a-zA-Z]|$)', re.IGNORECASE)

    for item in exif_data:
        is_google = False
        for key, value in item.items():
            if key != 'SourceFile' and google_pattern.search(str(value)):
                is_google = True
                break
        if is_google:
            google_images.append(item['SourceFile'])
    return google_images

# METHOD 2: Scan by Dimensions
def scan_by_dimensions(directory):
    print("\n[+] Scanning directory using METHOD 2: DIMENSIONS")
    print("[~] Extracting image dimensions...")

    VALID_DIMS = {
        (896, 1200), (1200, 896),
        (2400, 1792), (1792, 2400),
        (1376, 768), (768, 1376),
        (2752, 1536), (1536, 2752)

    }

    try:
        # أضفنا كل الامتدادات المحتملة
        result = subprocess.run([
            'exiftool', '-json', '-ImageWidth', '-ImageHeight', 
            '-ext', 'webp', '-ext', 'jpg', '-ext', 'jpeg', '-ext', 'png', 
            directory
        ], capture_output=True, text=True, encoding='utf-8', errors='replace')
    except FileNotFoundError:
        print("[-] ERROR: Exiftool not found! Make sure exiftool.exe is in your PATH.")
        return []

    if not result.stdout.strip(): return[]

    try:
        exif_data = json.loads(result.stdout)
    except Exception as e:
        print(f"[-] Error parsing exiftool output: {e}")
        return []
    
    images_by_dim =[]
    for item in exif_data:
        width = item.get('ImageWidth')
        height = item.get('ImageHeight')
        if width and height and (width, height) in VALID_DIMS:
            images_by_dim.append(item['SourceFile'])
            
    return images_by_dim

# ==========================================
# 3. HELPER FUNCTIONS
# ==========================================
def extract_short_id(filename):
    match = re.search(r'([a-fA-F0-9]{8})(?:_|\s|\.|$|-)', filename)
    if match: return match.group(1).lower()
    return None

def sanitize_filename(name):
    return re.sub(r'[\\/*?:"<>|]', "", name).replace('\n', '').strip()

def is_same_name(name1, name2):
    def clean(n):
        n = re.sub(r'\.(webp|jpg|jpeg|png)$', '', n, flags=re.IGNORECASE)
        return re.sub(r'[\s_]+', '', n).lower()
    return clean(name1) == clean(name2)

def inject_metadata(filepath, prompt):
    try:
        subprocess.run(['exiftool', '-overwrite_original', f'-UserComment={prompt}', filepath],
            capture_output=True, check=True
        )
        return True
    except subprocess.CalledProcessError:
        return False

# ==========================================
# 4. MAIN BATCH CLI
# ==========================================
def main():
    print("="*60)
    print(" 🚀 GOOGLE LABS BATCH MANAGER PRO ")
    print("="*60)

    # --- STEP 1: SELECT SOURCE ---
    source_choice = questionary.select(
        "Select the source directory to scan:",
        choices=[
            "1. Default Downloads Folder",
            "2. Saved Lab Folder",
            "3. Custom Directory"
        ]
    ).ask()

    if source_choice.startswith("1"): src_dir = DEFAULT_DOWNLOADS
    elif source_choice.startswith("2"): src_dir = LAB_FOLDER
    else: src_dir = questionary.text("Enter the full path to your custom directory:").ask()

    if not os.path.exists(src_dir):
        print("[-] Directory does not exist. Exiting."); return

    # --- STEP 2: CHOOSE SCAN METHOD ---
    scan_method_choice = questionary.select(
        "Choose the image detection method:",
        choices=[
            "1. Scan Metadata for 'Google' signature (More Accurate, Slower)",
            "2. Scan by specific Image Dimensions (Faster, Might include other images)"
        ]
    ).ask()

    if scan_method_choice.startswith("1"):
        valid_images = scan_by_metadata(src_dir)
    else:
        valid_images = scan_by_dimensions(src_dir)

    if not valid_images:
        print("\n[-] No Google Labs images found using this method.")
        return
    print(f"\n[★] Found {len(valid_images)} potential Google Labs images!")

    # --- STEP 3: SELECT ACTIONS ---
    actions = questionary.checkbox(
        "Select operations (Use SPACE to select, ENTER to confirm):",
        choices=[
            "Fix File Names (Rename)",
            "Inject Prompts into EXIF (UserComment)",
            "Move / Copy Files to another folder"
        ]
    ).ask()

    if not actions: return

    db = {}
    if "Fix File Names (Rename)" in actions or "Inject Prompts into EXIF (UserComment)" in actions:
        db = load_metadata_db(JSON_DB_PATH)

    dest_dir = src_dir
    move_mode = None
    if "Move / Copy Files to another folder" in actions:
        dest_dir = questionary.text("Enter the DESTINATION directory path:").ask()
        if not os.path.exists(dest_dir):
            os.makedirs(dest_dir, exist_ok=True)
        move_mode = questionary.select("Do you want to MOVE or COPY the files?", choices=["Move", "Copy"]).ask()

    # --- STEP 4: BUILD BATCH PLAN ---
    print("\n" + "="*60)
    print(" 📋 BATCH PLAN PREVIEW (Review before execution) ")
    print("="*60)
    planned_tasks =[]
    for filepath in valid_images:
        filename = os.path.basename(filepath)
        short_id = extract_short_id(filename)
        record = db.get(short_id, {}) if short_id else {}
        task = { 'original_path': filepath, 'filename': filename, 'new_filename': filename, 'prompt_to_inject': None, 'descriptions':[] }
        
        # Determine the correct extension dynamically based on the original file
        ext = Path(filename).suffix
        
        if "Fix File Names (Rename)" in actions and record.get('title'):
            safe_title = sanitize_filename(record['title'])
            proposed_name = f"{safe_title.replace(' ', '_')}_{short_id}{ext}"
            if not is_same_name(filename, proposed_name):
                task['new_filename'] = proposed_name; task['descriptions'].append(f"RENAME: '{filename}' ➔ '{proposed_name}'")
        if "Inject Prompts into EXIF (UserComment)" in actions and record.get('prompt'):
            task['prompt_to_inject'] = record['prompt']; task['descriptions'].append(f"INJECT: '{record['prompt'][:60]}...'")
        if move_mode:
            task['descriptions'].append(f"{move_mode.upper()}: to destination folder")
        
        if task['descriptions']:
            planned_tasks.append(task)
            print(f"\n[Image ID: {short_id or 'UNKNOWN'}] - {filename}")
            for desc in task['descriptions']:
                print(f"   └── {desc}")
                
    if not planned_tasks:
        print("\n[!] No changes needed for any files."); return

    # --- STEP 5: FINAL CONFIRMATION ---
    print("\n" + "="*60)
    confirm = questionary.confirm(f"Ready to execute {len(planned_tasks)} tasks?").ask()
    if not confirm:
        print("\n[-] Operation cancelled by user."); return

    # --- STEP 6: EXECUTE BATCH ---
    print("\n[+] Executing batch... Please wait.")
    success_count = 0
    for task in planned_tasks:
        current_path = task['original_path']
        target_path = os.path.join(dest_dir, task['new_filename'])
        if task['prompt_to_inject']:
            inject_metadata(current_path, task['prompt_to_inject'])
        if move_mode == "Move": shutil.move(current_path, target_path)
        elif move_mode == "Copy": shutil.copy2(current_path, target_path)
        elif current_path != target_path: shutil.move(current_path, target_path)
        success_count += 1
    print("\n" + "="*60)
    print(f" 🎉 BATCH COMPLETED! Successfully processed {success_count} images. ")
    print("="*60)

if __name__ == "__main__":
    main()