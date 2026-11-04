import json
import os
import cv2
import face_recognition
import numpy as np
import glob

# --- CONFIGURATION ---
JSON_FILE_PATH = r"C:\Users\Stark\Download\myhome\video_rating_app\utilities\elo_videos_A1000 elo tik.json"
VIDEOS_DIR = r"C:\Users\Stark\Download\myhome\video_rating_app\NS\TikTok\ELO TIK\A1000 elo tik"
BASE_OUTPUT_DIR = r"C:\Users\Stark\Download\myhome\video_rating_app\LORA\tik"
# ---------------------

def get_sharpness(image):
    if image is None: return 0
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return cv2.Laplacian(gray, cv2.CV_64F).var()

def get_image_difference(img1, img2):
    return np.mean((img1.astype(np.float32) - img2.astype(np.float32)) ** 2)

def filter_diverse_frames(candidate_frames, existing_paths, needed_count):
    existing_imgs_gray = []
    for p in existing_paths:
        img = cv2.imread(p)
        if img is not None:
            gray = cv2.cvtColor(cv2.resize(img, (64, 64)), cv2.COLOR_BGR2GRAY)
            existing_imgs_gray.append(gray)

    if not existing_imgs_gray:
        return [item['frame'] for item in candidate_frames[:needed_count]]

    diversity_scores = []
    for cand in candidate_frames:
        cand_gray = cv2.cvtColor(cv2.resize(cand['frame'], (64, 64)), cv2.COLOR_BGR2GRAY)
        min_dist = min([get_image_difference(cand_gray, ex) for ex in existing_imgs_gray])
        diversity_scores.append({'dist': min_dist, 'frame': cand['frame'], 'sharpness': cand['sharpness']})

    diversity_scores.sort(key=lambda x: x['dist'], reverse=True)
    return [item['frame'] for item in diversity_scores[:needed_count]]

def get_existing_images_for_video(output_dir, file_size):
    pattern = os.path.join(output_dir, f"{file_size}-*.jpg")
    return glob.glob(pattern)

def save_selected_frames(frames_to_save, output_dir, file_size, starting_index):
    saved_count = 0
    for i, frame in enumerate(frames_to_save):
        current_index = starting_index + i
        output_path = os.path.join(output_dir, f"{file_size}-{current_index}.jpg")
        cv2.imwrite(output_path, frame)
        print(f"  - ✅ Saved image -> {os.path.basename(output_path)}")
        saved_count += 1
    return saved_count

# --- MODE 1: Thorough (Slow but Accurate) ---
def take_thorough_screenshots(video_path, output_dir, file_size, target_count, sharpness_threshold, frame_skip, resize_factor):
    existing_paths = get_existing_images_for_video(output_dir, file_size)
    existing_count = len(existing_paths)
    
    if existing_count >= target_count:
        print(f"  - ⏭️ SKIP: Found {existing_count} images for this video (Target was {target_count}). Moving to next.")
        return 0
        
    needed_count = target_count - existing_count
    print(f"  - Need {needed_count} more images (Found {existing_count} existing). Scanning...")

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"  - ERROR: Could not open video file: {video_path}. Skipping.")
        return 0

    frame_index = 0
    skip_counter = 0
    frames_with_faces = 0
    max_sharpness_found = 0.0
    
    candidate_frames = []

    while True:
        ret, frame = cap.read()
        if not ret: break
        frame_index += 1
        
        if skip_counter > 0:
            skip_counter -= 1
            continue
        
        small_frame = cv2.resize(frame, (0, 0), fx=resize_factor, fy=resize_factor)
        rgb_small_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
        face_locations = face_recognition.face_locations(rgb_small_frame, model="hog")

        if face_locations:
            frames_with_faces += 1
            sharpness = get_sharpness(frame)
            if sharpness > max_sharpness_found:
                max_sharpness_found = sharpness
            
            if sharpness > sharpness_threshold:
                candidate_frames.append({'frame': frame, 'sharpness': sharpness})
                skip_counter = frame_skip
    
    cap.release()

    candidate_frames.sort(key=lambda x: x['sharpness'], reverse=True)
    top_candidates = candidate_frames[:target_count]

    print("    " + "-" * 10 + " THOROUGH MODE DEBUG REPORT " + "-" * 10)
    print(f"    - Total frames checked: {frame_index}")
    print(f"    - Frames with faces: {frames_with_faces}")
    print(f"    - Passed sharpness threshold: {len(candidate_frames)}")
    print("    " + "-" * 42)

    if not top_candidates:
        print(f"  - ℹ️ INFO: No frames passed the sharpness threshold of {sharpness_threshold}.")
        return 0

    frames_to_save = filter_diverse_frames(top_candidates, existing_paths, needed_count)
    return save_selected_frames(frames_to_save, output_dir, file_size, existing_count + 1)

# --- MODE 2: Fast Sampler (Quick but Less Comprehensive) ---
def take_fast_sample_screenshots(video_path, output_dir, file_size, target_count, num_samples):
    existing_paths = get_existing_images_for_video(output_dir, file_size)
    existing_count = len(existing_paths)
    
    if existing_count >= target_count:
        print(f"  - ⏭️ SKIP: Found {existing_count} images for this video (Target was {target_count}). Moving to next.")
        return 0
        
    needed_count = target_count - existing_count
    print(f"  - Need {needed_count} more images (Found {existing_count} existing). Sampling...")

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"  - ERROR: Could not open video file: {video_path}. Skipping.")
        return 0

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total_frames < num_samples:
        num_samples = total_frames
        
    candidate_frames = [] 

    for i in range(num_samples):
        frame_index = int(total_frames * (i / num_samples))
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
        ret, frame = cap.read()
        if not ret: continue

        small_frame = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
        rgb_small_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
        face_locations = face_recognition.face_locations(rgb_small_frame, model="hog")
        
        if face_locations:
            sharpness = get_sharpness(frame)
            candidate_frames.append({'frame': frame, 'sharpness': sharpness})

    cap.release()

    print("    " + "-" * 10 + " FAST SAMPLER DEBUG REPORT " + "-" * 10)
    print(f"    - Total samples taken: {num_samples}")
    print(f"    - Samples containing a face: {len(candidate_frames)}")
    print("    " + "-" * 45)

    if not candidate_frames:
        return 0
        
    candidate_frames.sort(key=lambda x: x['sharpness'], reverse=True)
    top_candidates = candidate_frames[:target_count]
    
    frames_to_save = filter_diverse_frames(top_candidates, existing_paths, needed_count)
    return save_selected_frames(frames_to_save, output_dir, file_size, existing_count + 1)

# --- MAIN SCRIPT ---
def main():
    print("Step 1: Loading JSON data...")
    try:
        with open(JSON_FILE_PATH, 'r', encoding='utf-8') as f:
            video_data = json.load(f)
        print("JSON data loaded successfully.")
    except Exception as e:
        print(f"FATAL ERROR: Could not load or parse JSON file. Details: {e}")
        return

    print("\nStep 2: Choose Workflow:")
    print("  1. Process videos for a specific user name")
    print("  2. Process the TOP 'N' highest-rated videos globally")
    workflow_choice = input("Enter workflow number (1 or 2): ")

    user_videos = []
    
    if workflow_choice == '1':
        all_names = sorted(list(set(details['name'] for details in video_data.values() if details.get('name'))))
        if not all_names:
            print("FATAL ERROR: No names found in the JSON file.")
            return
        print("\nAvailable names found:")
        for name in all_names: print(f"- {name}")
        
        chosen_name = input("\nEnter the name you want to process: ")
        if chosen_name not in all_names:
            print(f"FATAL ERROR: Name '{chosen_name}' not found.")
            return
            
        user_videos = [details for details in video_data.values() if details.get('name') == chosen_name]
        user_videos.sort(key=lambda x: x.get('rating', 0), reverse=True)
        print(f"\nFound {len(user_videos)} videos for '{chosen_name}'.")

    elif workflow_choice == '2':
        try:
            top_n = int(input("\nHow many of the highest-rated videos globally do you want to process? (e.g., 30): "))
        except ValueError:
            print("FATAL ERROR: Invalid integer.")
            return
            
        all_videos = list(video_data.values())
        all_videos.sort(key=lambda x: x.get('rating', 0), reverse=True)
        user_videos = all_videos[:top_n]
        print(f"\nSelected the top {len(user_videos)} videos globally.")

    else:
        print("FATAL ERROR: Invalid workflow choice.")
        return

    print("\nStep 3: Choose extraction mode:")
    print("  1. Thorough Mode (Slow, checks all frames, highly accurate)")
    print("  2. Fast Sampler Mode (Fast, takes samples, good for quick previews)")
    mode_choice = input("Enter mode number (1 or 2): ")

    if mode_choice == '1':
        print("\nConfiguring Thorough Mode...")
        try:
            target_input = int(input("  - Target number of images per video (e.g., 7): "))
            sharpness_input = float(input("  - Enter sharpness threshold (e.g., 40.0): "))
            skip_input = int(input("  - Enter frames to skip after a good shot (e.g., 24): "))
            resize_input = float(input("  - Enter resize factor for speed (0.5=fast, 0.75=accurate): "))
        except ValueError as e:
            print(f"FATAL ERROR: Invalid number. {e}")
            return
    elif mode_choice == '2':
        print("\nConfiguring Fast Sampler Mode...")
        try:
            samples_input = int(input("  - How many samples to take per video? (e.g., 20): "))
            target_input = int(input("  - Target number of images per video (e.g., 7): "))
        except ValueError:
            print("FATAL ERROR: Invalid integer entered.")
            return
    else:
        print("FATAL ERROR: Invalid mode choice.")
        return

    print("\nStep 4: Indexing video files by size... please wait.")
    size_to_path_map = {}
    for filename in os.listdir(VIDEOS_DIR):
        full_path = os.path.join(VIDEOS_DIR, filename)
        if os.path.isfile(full_path):
            try:
                size_to_path_map[os.path.getsize(full_path)] = full_path
            except OSError as e: pass
    print("Indexing complete.\n")

    print(f"--- STARTING BATCH PROCESSING ---")
    total_screenshots_saved = 0
    for i, video_info in enumerate(user_videos):
        vid_name = video_info.get('name', 'Unknown_User')
        vid_rating = video_info.get('rating', 0)
        file_size = video_info.get('file_size')
        
        print(f"\n[{i+1}/{len(user_videos)}] User: {vid_name} | Rating: {vid_rating:.2f}")
        
        if not file_size:
            print(f"  - ⚠️ WARNING: Video entry has no file_size. Skipping.")
            continue

        video_path = size_to_path_map.get(file_size)
        if video_path:
            output_directory = os.path.join(BASE_OUTPUT_DIR, vid_name)
            os.makedirs(output_directory, exist_ok=True)
            
            if mode_choice == '1':
                num_saved = take_thorough_screenshots(video_path, output_directory, file_size, target_input, sharpness_input, skip_input, resize_input)
            else:
                num_saved = take_fast_sample_screenshots(video_path, output_directory, file_size, target_input, samples_input)
            
            total_screenshots_saved += num_saved
        else:
            print(f"  - ⚠️ WARNING: Could not find video with size {file_size} bytes. Skipping.")

    print(f"\n--- BATCH PROCESSING COMPLETE ---")
    print(f"Total new screenshots saved in this session: {total_screenshots_saved}")

if __name__ == "__main__":
    main()