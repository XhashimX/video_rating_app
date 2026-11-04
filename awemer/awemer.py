import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from datetime import datetime
from functools import partial
import json
from multiprocessing import freeze_support
import os
import re
import select
import shutil
import sys
import threading
import time
import requests
import utils

logger = utils.logger


class PauseManager:

    def __init__(self):
        self.paused = False
        self.lock = threading.Lock()
        self._stop = False

    def toggle(self):
        with self.lock:
            self.paused = not self.paused
            if self.paused:
                print(
                    "\n⏸️ [تم الإيقاف المؤقت] اضغط حرف 's' مجدداً للاستئناف..."
                )
            else:
                print("\n▶️ [تم الاستئناف] جاري مواصلة العمل...")

    def check(self):
        while self.paused and not self._stop:
            time.sleep(0.3)

    def start_listener(self):
        def loop():
            if os.name == "nt":
                import msvcrt

                while not self._stop:
                    if msvcrt.kbhit():
                        ch = msvcrt.getch()
                        if ch in (b"s", b"S"):
                            self.toggle()
                    time.sleep(0.1)
            else:
                while not self._stop:
                    r, _, _ = select.select([sys.stdin], [], [], 0.2)
                    if r:
                        ch = sys.stdin.read(1)
                        if ch.lower() == "s":
                            self.toggle()

        t = threading.Thread(target=loop, daemon=True)
        t.start()
        return t

    def stop(self):
        self._stop = True


def download_videos(
    index_post,
    skip_existing,
    notify,
    download_photos,
    zip_photos,
    description,
    add_date,
    cookie,
    add_username,
    convert_video,
    delete_original,
    embed_metadata,
    save_metadata,
    keep_corrupt,
    total_videos,
    set_cookie=None,
    start_step=1,
    force_id_name=False,
):
    index, post = index_post
    parsed_post = utils.parse_json(post)
    if not parsed_post:
        return

    if force_id_name:
        filename = str(parsed_post["video_id"])
    else:
        filename = utils.generate_filename(
            parsed_post["video_id"],
            parsed_post["username"],
            parsed_post["timestamp"],
            parsed_post["title"],
            description,
            add_date,
            add_username,
        )

    if parsed_post["is_image_post"]:
        if not os.path.exists(f"{filename}.zip" if zip_photos else filename):
            if download_photos:
                if utils.download_photos(
                    filename,
                    parsed_post["video_id"],
                    parsed_post["image_urls"],
                    parsed_post["music_title"],
                    parsed_post["music_url"],
                    parsed_post["is_aweme"],
                    parsed_post["is_story"],
                    parsed_post["is_story_note"],
                    parsed_post["share_url"],
                    post,
                    cookie,
                    save_metadata,
                    zip_photos,
                ):
                    print(f"[{index}/{total_videos}]")
            else:
                logger.info("SKIPPING PHOTO POST: %s", parsed_post["video_id"])
        return

    video = f"{filename}.mp4"
    sd_video = f"{filename}~sd.mp4" if not force_id_name else video

    if os.path.isfile(video):
        logger.info("Video %s already exists. Skipping.", video)
        return

    if not force_id_name and os.path.isfile(sd_video) and skip_existing:
        logger.info("SD version of %s already exists. Skipping.", filename)
        return

    source_video = None
    if start_step == 1:
        source_video = utils.get_source_encode(parsed_post["video_id"])

    if source_video:
        parsed_post["is_sd"] = source_video["size"] == parsed_post["sd_size"]
        if not parsed_post["is_sd"]:
            parsed_post["video_urls"] = [source_video["play_url"]]
            parsed_post["file_hash"] = None

    if not force_id_name and os.path.isfile(sd_video) and parsed_post["is_sd"]:
        logger.info(
            "Source quality video is not available and SD version of %s already exists. Skipping.",
            filename,
        )
        return

    if start_step == 3 and not parsed_post["is_aweme"]:
        post_info_res = utils.get_post_info(
            parsed_post["video_id"], request_type="aweme", cookie=cookie
        )
        if post_info_res and post_info_res.get("post_info"):
            post, set_cookie = post_info_res.get(
                "post_info"
            ), post_info_res.get("set_cookie")
            parsed_post = utils.parse_json(post)
    elif (
        start_step <= 2
        and not parsed_post["is_aweme"]
        and not set_cookie
        and parsed_post["is_sd"]
    ):
        post_info_res = utils.get_post_info(
            parsed_post["video_id"], request_type="web", cookie=cookie
        )
        if post_info_res and post_info_res.get("post_info"):
            post, set_cookie = post_info_res.get(
                "post_info"
            ), post_info_res.get("set_cookie")
            parsed_post = utils.parse_json(post)

    if not parsed_post:
        return

    if notify:
        show_notification(parsed_post["username"], parsed_post["video_id"])

    if save_metadata:
        utils.dump_metadata(filename, post)

    video_target = (
        sd_video
        if (parsed_post.get("is_sd") and not force_id_name)
        else video
    )

    if (
        utils.download_video(
            video_target,
            parsed_post["video_id"],
            parsed_post["video_urls"],
            parsed_post["file_hash"],
            cookie,
            set_cookie,
            keep_corrupt,
        )
        != 1
    ):
        if not parsed_post.get("is_sd") and not force_id_name:
            if not utils.check_source_encode(video_target, sd_video):
                video_target = sd_video
        if embed_metadata:
            utils.add_metadata(video_target, parsed_post)
        if convert_video:
            utils.convert_to_h264(video_target, delete_original)
        print(f"[{index}/{total_videos}]")


def show_notification(username, video_id):
    message = f"{username} uploaded a new video: {video_id}"
    if os.name == "nt":
        os.system(f"msg.exe * /TIME:1 {message}")
    else:
        os.system(f'notify-send "{message}"')


def validate_date(date_string, date_format="%Y-%m-%d"):
    try:
        datetime.strptime(date_string, date_format)
        return True
    except ValueError:
        return False


def scrape(
    user,
    download_dir,
    amount_time,
    description,
    info,
    add_date,
    skip_existing,
    notify,
    max_downloads,
    amount_videos,
    download_photos,
    zip_photos,
    stories,
    cookie,
    add_username,
    as_user,
    convert_video,
    delete_original,
    embed_metadata,
    save_metadata,
    keep_corrupt,
    likes,
    reposts,
    request_base,
):
    base_directory = os.getcwd()

    user_info = utils.get_user_info(user, cookie)
    if not user_info:
        print()
        return

    username = user_info.get("uniqueId")
    user_id = user_info.get("id")
    sec_uid = user_info.get("secUid")
    avatar_url = user_info.get("avatarLarger")
    private_account = user_info.get("privateAccount")

    if info:
        logger.info("USER ID: %s", user_id)
        logger.info("SEC UID: %s", sec_uid)
        logger.info("CURRENT USERNAME: %s", username)
        return

    logger.info("DOWNLOADING: %s (uid:%s)", username, user_id)

    if as_user:
        download_dir = os.path.join(os.getcwd(), username)

    download_dir = download_dir or os.path.join(os.getcwd(), user)
    os.makedirs(download_dir, exist_ok=True)
    os.chdir(download_dir)

    if not os.path.exists("user_info.json"):
        utils.save_user_info(user_info)

    if avatar_url:
        utils.get_avatar(avatar_url)

    if private_account:
        logger.info("Profile is private")

    if stories:
        try:
            story_ids = utils.get_video_ids(
                sec_uid,
                user_id,
                amount_time,
                amount_videos=None,
                request_type="aweme_stories",
                cookie=cookie,
            )
            total_stories = len(story_ids)

            if total_stories < 1:
                logger.info("NO STORIES FOUND")
            else:
                logger.info("FOUND %s STORIES", total_stories)
                os.makedirs("Stories", exist_ok=True)
                os.chdir("Stories")

                partial_download = partial(
                    download_videos,
                    skip_existing=skip_existing,
                    notify=notify,
                    download_photos=download_photos,
                    zip_photos=zip_photos,
                    description=description,
                    add_date=add_date,
                    cookie=cookie,
                    add_username=add_username,
                    convert_video=convert_video,
                    delete_original=delete_original,
                    embed_metadata=embed_metadata,
                    save_metadata=save_metadata,
                    keep_corrupt=keep_corrupt,
                    total_videos=total_stories,
                )

                with ProcessPoolExecutor(
                    max_workers=max_downloads
                ) as executor:
                    executor.map(partial_download, enumerate(story_ids, 1))
        except Exception:
            logger.exception("ERROR DOWNLOADING STORIES: %s.", username)
        finally:
            os.chdir(download_dir)

    request_type = f"{request_base}_posts"

    if likes:
        os.makedirs("Likes", exist_ok=True)
        os.chdir("Likes")
        request_type = f"{request_base}_likes"

    if reposts:
        os.makedirs("Reposts", exist_ok=True)
        os.chdir("Reposts")
        request_type = "web_reposts"

    try:
        video_ids = utils.get_video_ids(
            sec_uid,
            user_id,
            amount_time,
            amount_videos,
            request_type,
            cookie,
        )
        total_videos = len(video_ids)

        if total_videos < 1:
            logger.info("NO VIDEO IDS FOUND FOR: %s\n", username)
            return

        logger.info("DOWNLOADING %s VIDEOS", total_videos)

        partial_download = partial(
            download_videos,
            skip_existing=skip_existing,
            notify=notify,
            download_photos=download_photos,
            zip_photos=zip_photos,
            description=description,
            add_date=add_date,
            cookie=cookie,
            add_username=add_username,
            convert_video=convert_video,
            delete_original=delete_original,
            embed_metadata=embed_metadata,
            save_metadata=save_metadata,
            keep_corrupt=keep_corrupt,
            total_videos=total_videos,
        )

        with ProcessPoolExecutor(max_workers=max_downloads) as executor:
            executor.map(partial_download, enumerate(video_ids, 1))

        logger.info("FINISHED DOWNLOADING: %s\n", username)
    except Exception:
        logger.exception("ERROR DOWNLOADING: %s.", username)
    finally:
        os.chdir(base_directory)
    return


def check_tikwm_upgrade(video_id, old_size_bytes):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
        "Referer": "https://www.tikwm.com/",
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "X-Requested-With": "XMLHttpRequest",
    }

    full_tiktok_url = f"https://www.tiktok.com/@a/video/{video_id}"
    direct_api = f"https://www.tikwm.com/api/?url={full_tiktok_url}&hd=1"

    try:
        resp = requests.get(direct_api, headers=headers, timeout=12)
        if resp.status_code == 200:
            try:
                res_data = resp.json()
                if res_data.get("code") == 0 and res_data.get("data"):
                    media = res_data["data"]
                    hd_size = media.get("hd_size") or 0
                    std_size = media.get("size") or 0
                    best_size = hd_size if hd_size > std_size else std_size
                    play_url = media.get("hdplay") or media.get("play")

                    if best_size > old_size_bytes and play_url:
                        return {"new_size": best_size, "play_url": play_url}
                    return None
            except ValueError:
                pass
    except Exception:
        pass

    submit_url = "https://www.tikwm.com/api/video/task/submit"
    result_url = "https://www.tikwm.com/api/video/task/result?task_id="

    try:
        response = requests.post(
            submit_url,
            data={"url": full_tiktok_url, "web": 1},
            headers=headers,
            timeout=12,
        )
        if response.status_code != 200:
            return None

        try:
            data = response.json()
        except ValueError:
            return None

        if data.get("code") != 0 or not data.get("data"):
            return None

        task_id = data["data"].get("task_id")
        if not task_id:
            return None

        for _ in range(8):
            time.sleep(1)
            poll_resp = requests.get(
                result_url + str(task_id), headers=headers, timeout=10
            )
            if poll_resp.status_code != 200:
                continue

            try:
                res = poll_resp.json()
            except ValueError:
                continue

            if res.get("code") == 0 and res.get("data"):
                status = res["data"].get("status")
                if status == 2:
                    detail = res["data"].get("detail") or {}
                    new_size = detail.get("size", 0)
                    play_url = detail.get("play_url")
                    if new_size > old_size_bytes and play_url:
                        return {"new_size": new_size, "play_url": play_url}
                    return None
                elif status == 3:
                    return None
    except Exception as e:
        logger.error(f"API Error for ID {video_id}: {e}")

    return None


def direct_colab_download_and_check(
    video_id, old_size_bytes, temp_storage_dir, cookie=None
):
    try:
        source_video = utils.get_source_encode(video_id)
        play_url = None

        if source_video and source_video.get("play_url"):
            play_url = source_video["play_url"]
        else:
            post_info_res = utils.get_post_info(
                video_id, request_type="aweme", cookie=cookie
            )
            if not post_info_res or not post_info_res.get("post_info"):
                post_info_res = utils.get_post_info(
                    video_id, request_type="web", cookie=cookie
                )

            if post_info_res and post_info_res.get("post_info"):
                parsed = utils.parse_json(post_info_res["post_info"])
                if parsed and parsed.get("video_urls"):
                    play_url = parsed["video_urls"][0]

        if not play_url:
            return None

        temp_target = os.path.join(temp_storage_dir, f"{video_id}_temp.mp4")
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
            "Referer": "https://www.tiktok.com/",
        }

        r = requests.get(play_url, headers=headers, stream=True, timeout=20)
        if r.status_code != 200:
            return None

        with open(temp_target, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                f.write(chunk)

        downloaded_size = os.path.getsize(temp_target)

        if downloaded_size > old_size_bytes:
            return {
                "new_size": downloaded_size,
                "play_url": play_url,
                "temp_path": temp_target,
                "pre_downloaded": True,
            }
        else:
            if os.path.exists(temp_target):
                os.remove(temp_target)
            return None
    except Exception as e:
        logger.error(f"Colab direct check error for {video_id}: {e}")
        return None


def update_elo_database(json_path, filename, old_size, new_size):
    if not os.path.exists(json_path):
        logger.error(f"Database JSON not found at: {json_path}")
        return False

    with open(json_path, "r", encoding="utf-8") as f:
        db = json.load(f)

    updated = False
    if filename in db:
        db[filename]["file_size"] = new_size
        updated = True
        logger.info(f"DB Update: Filename match found for {filename}")
    else:
        for key, value in db.items():
            if value.get("file_size") == old_size:
                db[key]["file_size"] = new_size
                updated = True
                logger.info(
                    f"DB Update: Byte-size fingerprint match found (Entry: {key})"
                )
                break

    if updated:
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(db, f, indent=4)
        return True

    logger.warning(
        f"DB Update Failed: No record found for {filename} with size {old_size}"
    )
    return False


def elo_video_updater_mode():
    default_dir = r"C:\Users\Stark\Download\myhome\video_rating_app\NS\TikTok\ELO TIK\A1000 elo tik"
    default_json = r"C:\Users\Stark\Download\myhome\video_rating_app\utilities\elo_videos_A1000 elo tik.json"

    print("\n--- ELO Video Database Updater ---")
    target_dir = (
        input(f"Directory containing videos [Press Enter for default]:\n> ")
        .strip()
        .strip('"')
        .strip("'")
    )
    if not target_dir:
        target_dir = default_dir

    if not os.path.isdir(target_dir):
        print(f"Error: Directory does not exist: {target_dir}")
        return

    json_path = (
        input(f"Path to elo_videos.json [Press Enter for default]:\n> ")
        .strip()
        .strip('"')
        .strip("'")
    )
    if not json_path:
        json_path = default_json

    if not os.path.exists(json_path):
        print(f"Error: JSON file does not exist: {json_path}")
        return

    try:
        with open(json_path, "r", encoding="utf-8") as f:
            db = json.load(f)
    except Exception as e:
        print(f"Error loading JSON file: {e}")
        return

    colab_choice = (
        input(
            "Are you inside Google Colab (Direct Download & Compare)? (y/N): "
        )
        .strip()
        .lower()
    )
    is_colab_mode = colab_choice == "y"

    workers_input = input(
        "Enter parallel threads count for scanning [Default: 5]: "
    ).strip()
    max_workers = int(workers_input) if workers_input.isdigit() else 5

    ignore_choice = input("Ignore videos > 10MB? (Y/n): ").strip().lower()
    ignore_10mb = False if ignore_choice == "n" else True

    search_scope = input(
        "Search scope (e.g., 'top 100', '1100-1200', or name 'maanarkamel'):\n> "
    ).strip()

    files_to_check = []
    for f in os.listdir(target_dir):
        if not f.lower().endswith(".mp4"):
            continue

        rating_match = re.search(r"^(\d+)_", f)
        id_match = re.search(r"\d{15,20}", f)

        if rating_match and id_match:
            filepath = os.path.join(target_dir, f)
            current_size = os.path.getsize(filepath)

            video_creator_name = ""
            if f in db:
                video_creator_name = db[f].get("name", "")
            else:
                for val in db.values():
                    if val.get("file_size") == current_size:
                        video_creator_name = val.get("name", "")
                        break

            files_to_check.append(
                {
                    "filename": f,
                    "filepath": filepath,
                    "rating": int(rating_match.group(1)),
                    "video_id": id_match.group(0),
                    "size": current_size,
                    "name": video_creator_name,
                }
            )

    files_to_check.sort(key=lambda x: x["rating"], reverse=True)

    scope_lower = search_scope.lower()
    if scope_lower.startswith("top "):
        try:
            limit = int(scope_lower.replace("top ", ""))
            files_to_check = files_to_check[:limit]
        except ValueError:
            pass
    elif "-" in scope_lower and all(
        part.strip().isdigit() for part in scope_lower.split("-", 1)
    ):
        try:
            low, high = map(int, scope_lower.split("-", 1))
            files_to_check = [
                x for x in files_to_check if low <= x["rating"] <= high
            ]
        except ValueError:
            pass
    elif search_scope:
        target_name = scope_lower.removeprefix("name:").strip()
        files_to_check = [
            x for x in files_to_check if x["name"].lower() == target_name
        ]

    if ignore_10mb:
        files_to_check = [x for x in files_to_check if x["size"] < 10485760]

    if not files_to_check:
        print("No videos matched your criteria.")
        return

    temp_storage_dir = os.path.join(target_dir, "temp_colab_upgrades")
    if is_colab_mode:
        os.makedirs(temp_storage_dir, exist_ok=True)

    pause_mgr = PauseManager()
    pause_mgr.start_listener()

    print(
        f"\nScanning {len(files_to_check)} videos using {max_workers} threads..."
    )
    print("💡 Tip: Press 's' at any time to PAUSE / RESUME scanning.")

    queue = []
    print_lock = threading.Lock()
    processed_count = 0
    total_items = len(files_to_check)

    def scan_single_video(item_data):
        nonlocal processed_count
        pause_mgr.check()

        video_id = item_data["video_id"]
        current_size = item_data["size"]

        if is_colab_mode:
            upgrade = direct_colab_download_and_check(
                video_id, current_size, temp_storage_dir
            )
        else:
            upgrade = check_tikwm_upgrade(video_id, current_size)

        with print_lock:
            processed_count += 1
            print(
                f"[{processed_count}/{total_items}] ID: {video_id} | Size: {current_size//1024}KB",
                end="\r",
            )
            if upgrade:
                item_data.update(upgrade)
                queue.append(item_data)

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [
            executor.submit(scan_single_video, item) for item in files_to_check
        ]
        for f in as_completed(futures):
            pause_mgr.check()

    if not queue:
        print("\n\nNo upgrades found (All files are already best quality).")
        if is_colab_mode and os.path.exists(temp_storage_dir):
            shutil.rmtree(temp_storage_dir, ignore_errors=True)
        pause_mgr.stop()
        return

    print(f"\n\nFound {len(queue)} upgrades available.")

    report_file = os.path.join(target_dir, "upgrade_report.txt")
    with open(report_file, "w", encoding="utf-8") as rf:
        rf.write("ELO VIDEO UPGRADE REPORT\n" + "=" * 30 + "\n")
        for q in queue:
            rf.write(
                f"File: {q['filename']}\nNew Size: {q['new_size']}\nURL: {q.get('play_url', 'Colab Temp')}\n\n"
            )

    print(f"Report saved to: {report_file}")

    ans = input("Apply upgrades and replace files? (y/N): ").strip().lower()
    if ans != "y":
        if is_colab_mode and os.path.exists(temp_storage_dir):
            shutil.rmtree(temp_storage_dir, ignore_errors=True)
        pause_mgr.stop()
        return

    old_folder = os.path.join(target_dir, "old")
    os.makedirs(old_folder, exist_ok=True)

    print("\nStarting upgrade process. Press 's' to pause/resume anytime.")

    for item in queue:
        pause_mgr.check()
        print(f"Upgrading: {item['filename']}...")

        if item.get("pre_downloaded") and os.path.exists(
            item.get("temp_path", "")
        ):
            shutil.move(
                item["filepath"], os.path.join(old_folder, item["filename"])
            )
            shutil.move(item["temp_path"], item["filepath"])
            update_elo_database(
                json_path, item["filename"], item["size"], item["new_size"]
            )
        else:
            temp_path = item["filepath"] + ".tmp"
            try:
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
                }
                r = requests.get(
                    item["play_url"], headers=headers, stream=True, timeout=25
                )
                with open(temp_path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1024 * 1024):
                        pause_mgr.check()
                        f.write(chunk)

                shutil.move(
                    item["filepath"],
                    os.path.join(old_folder, item["filename"]),
                )
                shutil.move(temp_path, item["filepath"])

                update_elo_database(
                    json_path, item["filename"], item["size"], item["new_size"]
                )
            except Exception as e:
                print(f"Error upgrading {item['filename']}: {e}")
                if os.path.exists(temp_path):
                    os.remove(temp_path)

    if is_colab_mode and os.path.exists(temp_storage_dir):
        shutil.rmtree(temp_storage_dir, ignore_errors=True)

    pause_mgr.stop()
    print("\nProcess finished.")


def main():
    if len(sys.argv) == 1:
        print("=== STARK TIKTOK CLI ===")
        print("[1] Standard Batch Downloader (Links/IDs to MP4)")
        print("[2] ELO Video Database Updater (Upgrade quality, update JSON)")
        choice = input("Select operation mode (1/2): ").strip()

        if choice == "2":
            elo_video_updater_mode()
        else:
            interactive_batch_mode()
        return

    parser = argparse.ArgumentParser(
        prog="Awemer", description="Scrape TikTok profiles."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "-u",
        "--user",
        nargs="+",
        help="Username, user id, secID, or text file with usernames/userIDs one per line.",
    )
    group.add_argument(
        "-v",
        "--video",
        default=None,
        help="Video ID or TikTok link to the post to download.",
    )
    parser.add_argument(
        "-d", "--download_dir", default=None, help="Directory to download files to."
    )
    parser.add_argument(
        "-t",
        "--date",
        default=None,
        help="Date until which to download videos in YYYY-MM-DD format. If none specified it will download all videos.",
    )
    parser.add_argument(
        "-s",
        "--description",
        action="store_true",
        default=False,
        help="Add video description to the filename.",
    )
    parser.add_argument(
        "-i",
        "--info",
        action="store_true",
        default=False,
        help="Print userID and secID.",
    )
    parser.add_argument(
        "-ad",
        "--add_date",
        action="store_true",
        default=False,
        help="Add video date at the beginning of the filename.",
    )
    parser.add_argument(
        "-se",
        "--skip_existing",
        action="store_true",
        default=False,
        help="Skip existing sd videos.",
    )
    parser.add_argument(
        "-l",
        "--loop",
        type=int,
        default=None,
        help="Run scraper in loop, wait X seconds between iterations",
    )
    parser.add_argument(
        "-n",
        "--notify",
        action="store_true",
        default=False,
        help="Notify when user has upload a new video.",
    )
    parser.add_argument(
        "-md",
        "--max_downloads",
        type=int,
        default=1,
        help="Maximum amount of simultaneous downloads. Default=1.",
    )
    parser.add_argument(
        "-mv",
        "--max_videos",
        type=int,
        default=None,
        help="Maximum amount of videos to download.",
    )
    parser.add_argument(
        "-dp",
        "--download_photos",
        action="store_true",
        default=False,
        help="Download photo posts.",
    )
    parser.add_argument(
        "-zp",
        "--zip_photos",
        action="store_true",
        default=False,
        help="Download photo posts to a zip file.",
    )
    parser.add_argument(
        "-st",
        "--stories",
        action="store_true",
        default=False,
        help="Download user stories.",
    )
    parser.add_argument(
        "-c", "--cookie", default=None, help="sid_tt/sessionid_ss value."
    )
    parser.add_argument(
        "-au",
        "--add_username",
        action="store_true",
        default=False,
        help="Add username at the beginning of the filename.",
    )
    parser.add_argument(
        "--as_user",
        action="store_true",
        default=False,
        help="Download videos to a folder named as the current username.",
    )
    parser.add_argument(
        "--convert",
        action="store_true",
        default=False,
        help="Convert downloaded HEVC video to h264.",
    )
    parser.add_argument(
        "--delete_orig",
        action="store_true",
        default=False,
        help="Delete original HEVC video when converted to h264.",
    )
    parser.add_argument(
        "-em",
        "--embed_metadata",
        action="store_true",
        default=False,
        help="Embed metadata to the video.",
    )
    parser.add_argument(
        "-sm",
        "--save_metadata",
        action="store_true",
        default=False,
        help="Save metadata to a JSON file.",
    )
    parser.add_argument(
        "-kc",
        "--keep_corrupt",
        action="store_true",
        default=False,
        help="Keep videos even if they fail integrity check.",
    )
    parser.add_argument(
        "--likes",
        action="store_true",
        default=False,
        help="Download user's liked videos.",
    )
    parser.add_argument(
        "--reposts",
        action="store_true",
        default=False,
        help="Download user's reposted videos.",
    )
    parser.add_argument(
        "--api",
        choices=["1", "2"],
        default="1",
        help='Api used to fetch video IDs and details: 1 for "TikTok Web", 2 for "TikTok Mobile". Default=1.',
    )

    args = parser.parse_args()

    if args.stories and not args.cookie:
        parser.error("--stories only works if --cookie (-c) is supplied.")
    if args.api == "2" and args.user and not args.cookie:
        parser.error(
            "--api 2 (TikTok Mobile) only works if --cookie (-c) is supplied."
        )
    if args.date and not validate_date(args.date):
        parser.error("Invalid date format. Use YYYY-MM-DD.")
    if args.delete_orig and not args.convert:
        parser.error("--delete_orig only works if --convert is supplied.")
    if args.as_user and args.download_dir:
        parser.error(
            "argument --download_dir (-d) not allowed with argument --as_user ."
        )
    if args.likes and args.reposts:
        parser.error("argument --likes not allowed with argument --reposts .")
    if args.zip_photos:
        args.download_photos = True

    base_mapping = {"1": "web", "2": "aweme"}

    request_base = base_mapping[args.api]

    cookie = (
        f"sid_tt={args.cookie}; sessionid={args.cookie}; sessionid_ss={args.cookie}"
        if args.cookie
        else None
    )

    def start_scrape():
        if args.user:
            for user in args.user:
                if os.path.isfile(user):
                    args.user.remove(user)
                    with open(user, "r", encoding="utf-8") as profiles:
                        for line in profiles:
                            if line.strip():
                                args.user.append(line.strip())

            for user in args.user:
                scrape(
                    user,
                    args.download_dir,
                    args.date,
                    args.description,
                    args.info,
                    args.add_date,
                    args.skip_existing,
                    args.notify,
                    args.max_downloads,
                    args.max_videos,
                    args.download_photos,
                    args.zip_photos,
                    args.stories,
                    cookie,
                    args.add_username,
                    args.as_user,
                    args.convert,
                    args.delete_orig,
                    args.embed_metadata,
                    args.save_metadata,
                    args.keep_corrupt,
                    args.likes,
                    args.reposts,
                    request_base,
                )

        elif args.video:
            post = utils.get_post_info(args.video, request_base, cookie)
            if post and post.get("post_info"):
                post, set_cookie = post.get("post_info"), post.get("set_cookie")
                username = post.get("author", {}).get("uniqueId") or post.get(
                    "author", {}
                ).get("unique_id")

                download_dir = (
                    username
                    if username and args.as_user
                    else args.download_dir or os.getcwd()
                )

                os.makedirs(download_dir, exist_ok=True)
                os.chdir(download_dir)

                index_post = (1, post)
                download_videos(
                    index_post,
                    args.skip_existing,
                    args.notify,
                    True,
                    args.zip_photos,
                    args.description,
                    args.add_date,
                    cookie,
                    args.add_username,
                    args.convert,
                    args.delete_orig,
                    args.embed_metadata,
                    args.save_metadata,
                    args.keep_corrupt,
                    1,
                    set_cookie,
                )

    if args.loop:
        while True:
            start_scrape()
            time.sleep(args.loop)
    else:
        start_scrape()


def interactive_batch_mode():
    print("=== TikTok Downloader Interactive Mode ===")
    print("Select Environment:")
    print("[1] Google Colab")
    print("[2] Local Machine")
    env_choice = input("Enter choice (1/2): ").strip()

    if env_choice == "1":
        input_file = "/content/liked_posts.txt"
        download_dir = "/content/tiktok_downloads"
    else:
        input_file = (
            input("Enter the path to your links/text file: ")
            .strip()
            .strip('"')
            .strip("'")
        )
        download_dir = (
            input("Enter the directory to save downloads: ")
            .strip()
            .strip('"')
            .strip("'")
        )

    if not os.path.exists(input_file):
        print(f"Error: Could not find file {input_file}")
        sys.exit(1)

    print("\nSelect Download Method:")
    print("[1] Best Quality (Try TikWM -> Web API -> Mobile API)")
    print("[2] Medium Quality (Web API -> Mobile API)")
    print("[3] Fast/Basic (Mobile API only)")
    method_choice = input("Enter choice (1/2/3): ").strip()

    try:
        start_step = int(method_choice)
        if start_step not in [1, 2, 3]:
            start_step = 1
    except ValueError:
        start_step = 1

    with open(input_file, "r", encoding="utf-8") as f:
        content = f.read()

    raw_ids = set(re.findall(r"\d{18,20}", content))
    video_ids = list(raw_ids)

    if not video_ids:
        print("No valid TikTok IDs found in the file.")
        sys.exit(0)

    print(f"\nFound {len(video_ids)} unique video IDs. Starting download process...")
    os.makedirs(download_dir, exist_ok=True)
    os.chdir(download_dir)

    cookie_input = (
        input("\nEnter your sid_tt cookie (or press Enter to skip): ")
        .strip()
        .strip('"')
        .strip("'")
    )
    cookie = (
        f"sid_tt={cookie_input}; sessionid={cookie_input}; sessionid_ss={cookie_input}"
        if cookie_input
        else None
    )

    for index, vid_id in enumerate(video_ids, 1):
        target_file = f"{vid_id}.mp4"
        if os.path.exists(target_file):
            print(
                f"[{index}/{len(video_ids)}] Video {vid_id} already exists. Skipping."
            )
            continue

        print(f"[{index}/{len(video_ids)}] Fetching data for ID: {vid_id}")

        request_base = "aweme" if start_step == 3 else "web"
        post_res = utils.get_post_info(vid_id, request_base, cookie)

        if not post_res or not post_res.get("post_info"):
            print(f"Failed to get info for {vid_id}")
            continue

        post = post_res.get("post_info")
        set_cookie = post_res.get("set_cookie")
        index_post = (index, post)

        download_videos(
            index_post=index_post,
            skip_existing=True,
            notify=False,
            download_photos=False,
            zip_photos=False,
            description=False,
            add_date=False,
            cookie=cookie,
            add_username=False,
            convert_video=False,
            delete_original=False,
            embed_metadata=False,
            save_metadata=False,
            keep_corrupt=False,
            total_videos=len(video_ids),
            set_cookie=set_cookie,
            start_step=start_step,
            force_id_name=True,
        )


if __name__ == "__main__":
    freeze_support()
    main()