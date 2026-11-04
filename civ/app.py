from collections import defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import os
import prompt_stats
from pathlib import Path
import random
import re
import subprocess
import threading
import traceback
from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

try:
    from PIL import Image, ImageOps
except ImportError:
    Image = None
    ImageOps = None

app = Flask(__name__)

BASE_DIR = Path("C:/Users/Stark").resolve()

DIB_FOLDER_PATH = Path(
    r"C:\Users\Stark\Download\myhome\video_rating_app\NS\TikTok\ELO TIK\Dib"
)
LAB_FOLDER_PATH = Path(
    r"C:\Users\Stark\Download\myhome\video_rating_app\NS\TikTok\ELO TIK\lab"
)
FLOW_FOLDER_PATH = Path(
    r"C:\Users\Stark\Download\myhome\video_rating_app\NS\TikTok\ELO TIK\Flow"
)
SPECIAL_FOLDERS = {
    "Dib": DIB_FOLDER_PATH,
    "Lab": LAB_FOLDER_PATH,
    "Flow": FLOW_FOLDER_PATH,
}

SCRIPT_DIR = Path(__file__).parent
MAIN_CACHE_FILE = SCRIPT_DIR / "image_cache.json"
SUBFOLDER_CACHE_FILE = SCRIPT_DIR / "subfolder_cache.json"
FAVORITES_FILE = SCRIPT_DIR / "favorites.json"
NOTES_FILE = SCRIPT_DIR / "notes.txt"
THUMB_DIR = SCRIPT_DIR / "thumb_cache"

THUMB_SIZE = 640
DEFAULT_PER_PAGE = 75
MAX_PER_PAGE = 1000
VALID_SCOPES = ('main', 'all', 'folder', 'favorites', 'prompts')

DATE_PATTERN = re.compile(
    r"^(\d{4})[:\-](\d{2})[:\-](\d{2})[ T](\d{2}):(\d{2}):(\d{2})(\.\d+)?\s*(Z|[+-]\d{2}(?::?\d{2})?)?"
)

JSON_CACHE = {}


def parse_timestamp(raw_value):
    try:
        val_str = str(raw_value or "").strip()
        if not val_str:
            return 0.0
        match = DATE_PATTERN.match(val_str)
        if not match:
            return 0.0
        year, month, day, hour, minute, second = (
            int(match.group(i)) for i in range(1, 7)
        )
        micro = min(int(round(float(match.group(7) or 0) * 1000000)), 999999)
        zone = match.group(8)
        offset = timedelta(0)
        if zone and zone != "Z":
            sign = -1 if zone[0] == "-" else 1
            digits = zone[1:].replace(":", "")
            zone_hours = int(digits[:2]) if len(digits) >= 2 else 0
            zone_minutes = int(digits[2:4]) if len(digits) > 2 else 0
            offset = sign * timedelta(hours=zone_hours, minutes=zone_minutes)
        moment = datetime(
            year,
            month,
            day,
            hour,
            minute,
            second,
            micro,
            tzinfo=timezone(offset),
        )
        return moment.timestamp()
    except Exception:
        return 0.0


def image_timestamp(image):
    if not isinstance(image, dict):
        return 0.0
    if image.get("source_group") == "Flow" and image.get("created_at"):
        flow_stamp = parse_timestamp(image.get("created_at"))
        if flow_stamp:
            return flow_stamp
    return parse_timestamp(image.get("mod_time"))


def prepare_image(image):
    if not isinstance(image, dict):
        return
    parts = [
        image.get("prompt_data") or "",
        image.get("model_name") or "",
        image.get("name") or "",
        image.get("relative_path") or "",
    ]
    image["_hay"] = "\x00".join(str(part) for part in parts).lower()
    try:
        image["_ts"] = float(image_timestamp(image) or 0.0)
    except Exception:
        image["_ts"] = 0.0


def prepare_cached_data(data):
    if isinstance(data, list):
        for item in data:
            prepare_image(item)
    elif isinstance(data, dict):
        for value in data.values():
            if isinstance(value, list):
                for item in value:
                    prepare_image(item)


def load_json_cached(file_path, default):
    path_key = str(file_path)
    try:
        modified = os.path.getmtime(file_path)
    except OSError:
        return default
    cached = JSON_CACHE.get(path_key)
    if cached and cached[0] == modified:
        return cached[1]
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        return default
    prepare_cached_data(data)
    JSON_CACHE[path_key] = (modified, data)
    return data


def get_images_from_cache(cache_file):
    return load_json_cached(cache_file, [])


def load_favorites_paths():
    favorites_data = get_images_from_cache(FAVORITES_FILE)
    if not isinstance(favorites_data, list):
        return set()
    return {
        fav.get("relative_path")
        for fav in favorites_data
        if isinstance(fav, dict) and fav.get("relative_path")
    }


def get_tiktok_folders():
    folders = []
    for folder_name, folder_path in SPECIAL_FOLDERS.items():
        if folder_path.exists():
            folders.append({"name": folder_name})

    if os.path.exists(SUBFOLDER_CACHE_FILE):
        try:
            with open(SUBFOLDER_CACHE_FILE, "r", encoding="utf-8") as f:
                subfolder_data = json.load(f)
            for folder_name in sorted(subfolder_data.keys()):
                if folder_name not in SPECIAL_FOLDERS:
                    folders.append({"name": folder_name})
        except (OSError, ValueError, AttributeError):
            pass
    return folders


def safe_sort_key(img):
    ts = img.get("_ts")
    try:
        ts_val = float(ts) if ts is not None else 0.0
    except (ValueError, TypeError):
        ts_val = 0.0
    name_val = str(img.get("name") or "")
    return (ts_val, name_val)


def apply_sorting(images, sort_method, seed=None):
    if not images:
        return []

    if sort_method == "oldest":
        return sorted(images, key=safe_sort_key)

    if sort_method == "alpha_asc":
        return sorted(images, key=lambda x: str(x.get("name") or "").lower())

    if sort_method == "alpha_desc":
        return sorted(
            images,
            key=lambda x: str(x.get("name") or "").lower(),
            reverse=True,
        )

    if sort_method == "random":
        shuffled_list = images[:]
        random.Random(seed).shuffle(shuffled_list)
        return shuffled_list

    return sorted(images, key=safe_sort_key, reverse=True)


def images_under_folder(images, folder_path):
    try:
        prefix = str(folder_path.relative_to(BASE_DIR)).replace("\\", "/") + "/"
    except ValueError:
        return []
    return [
        img
        for img in images
        if isinstance(img, dict)
        and str(img.get("relative_path") or "").startswith(prefix)
    ]


def collect_images(scope, folder_name):
    if scope == "favorites":
        favorites = list(get_images_from_cache(FAVORITES_FILE))
        favorites.reverse()
        return favorites

    main_images = get_images_from_cache(MAIN_CACHE_FILE)

    if scope == "all":
        combined = list(main_images)
        subfolder_data = get_images_from_cache(SUBFOLDER_CACHE_FILE)
        if isinstance(subfolder_data, dict):
            for folder_list in subfolder_data.values():
                if isinstance(folder_list, list):
                    combined.extend(folder_list)
        return combined

    if scope == "folder":
        if folder_name in SPECIAL_FOLDERS:
            return images_under_folder(
                main_images, SPECIAL_FOLDERS[folder_name]
            )
        subfolder_data = get_images_from_cache(SUBFOLDER_CACHE_FILE)
        if isinstance(subfolder_data, dict):
            return list(subfolder_data.get(folder_name, []))
        return []

    return list(main_images)


def filter_images(images, query, source_filter):
    if not isinstance(images, list):
        return []

    clean_images = [img for img in images if isinstance(img, dict)]

    if source_filter != "all":
        clean_images = [
            img
            for img in clean_images
            if img.get("source_group") == source_filter
        ]

    terms = [term.strip() for term in query.split(",") if term.strip()]
    if terms:
        clean_images = [
            img
            for img in clean_images
            if all(term in str(img.get("_hay") or "") for term in terms)
        ]
    return clean_images


def serialize_image(image, favorite_paths):
    relative_path = str(image.get("relative_path") or "")
    return {
        "name": str(image.get("name") or ""),
        "relative_path": relative_path,
        "model_name": str(image.get("model_name") or "غير معروف"),
        "prompt_data": str(image.get("prompt_data") or ""),
        "source_group": str(image.get("source_group") or ""),
        "is_favorite": relative_path in favorite_paths,
    }

def build_gallery_config(scope, folder_name='', title='', allow_sort=True, show_back=False, extra=None):
    return {
        'scope': scope,
        'folder': folder_name,
        'title': title,
        'allow_sort': allow_sort,
        'show_back': show_back,
        'query': request.args.get('q', '').strip(),
        'source': request.args.get('source_filter', 'all'),
        'sort': request.args.get('sort_by', 'newest'),
        'page': max(1, request.args.get('page', 1, type=int)),
        'per_page': request.args.get('per_page', 0, type=int),
        'extra': extra or {}
    }
def build_thumbnail(full_path):
    stat = full_path.stat()
    key = f"{full_path}|{stat.st_mtime_ns}|{stat.st_size}"
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()
    thumb_path = THUMB_DIR / f"{digest}.jpg"
    if thumb_path.exists():
        return thumb_path

    THUMB_DIR.mkdir(exist_ok=True)
    temp_path = THUMB_DIR / f"{digest}.{threading.get_ident()}.tmp"
    with Image.open(full_path) as source:
        source.draft("RGB", (THUMB_SIZE * 2, THUMB_SIZE * 2))
        prepared = ImageOps.exif_transpose(source)
        prepared.thumbnail((THUMB_SIZE, THUMB_SIZE))
        if prepared.mode != "RGB":
            prepared = prepared.convert("RGB")
        prepared.save(temp_path, "JPEG", quality=82)
    os.replace(temp_path, thumb_path)
    return thumb_path


def format_flow_date(raw_date):
    text = str(raw_date or "").strip()
    if "." not in text:
        return text
    head, tail = text.split(".", 1)
    offset = tail.lstrip("0123456789")
    if offset:
        return f"{head} (UTC{offset})"
    return head


def read_flow_sidecar(image_path):
    sidecar_path = image_path.with_name(image_path.stem + "_metadata.json")
    if not sidecar_path.is_file():
        print(f"ملف Flow metadata غير موجود: {sidecar_path}")
        return None
    try:
        with open(sidecar_path, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return None
        entries = data.get("mediaEntries")
        if not isinstance(entries, list) or not entries:
            return None
        image_id = image_path.stem
        entry = next(
            (item for item in entries if isinstance(item, dict) and str(item.get("mediaId") or "") == image_id),
            next((item for item in entries if isinstance(item, dict)), None),
        )
        if not isinstance(entry, dict):
            return None
        inputs = entry.get("generationInputs") or {}
        prompt = str(inputs.get("prompt") or "").strip() if isinstance(inputs, dict) else ""
        created_at = format_flow_date(entry.get("createdAt"))
        if not prompt and not created_at:
            return None
        return {"FlowPrompt": prompt, "FlowCreatedAt": created_at}
    except (OSError, ValueError, TypeError, AttributeError) as error:
        print(f"تعذر قراءة ملف Flow metadata: {sidecar_path} — {error}")
        return None


@app.route("/models")
def list_models():
    main_images = get_images_from_cache(MAIN_CACHE_FILE)
    subfolder_data = get_images_from_cache(SUBFOLDER_CACHE_FILE)
    all_subfolder_images = []
    if isinstance(subfolder_data, dict):
        for sublist in subfolder_data.values():
            if isinstance(sublist, list):
                all_subfolder_images.extend(sublist)

    all_images = main_images + all_subfolder_images
    models_data = defaultdict(lambda: {"count": 0, "preview_path": None})

    for img in all_images:
        if not isinstance(img, dict):
            continue
        model_name = img.get("model_name") or "غير معروف"
        models_data[model_name]["count"] += 1
        if models_data[model_name]["preview_path"] is None:
            models_data[model_name]["preview_path"] = img.get("relative_path")

    sorted_models = sorted(models_data.items(), key=lambda item: item[0])
    return render_template("models_list.html", models=sorted_models)


@app.route("/folder/<path:folder_name>")
def view_folder(folder_name):
    config = build_gallery_config(
        "folder", folder_name=folder_name, title=folder_name, show_back=True
    )
    return render_template(
        "folder.html",
        folder_name=folder_name,
        gallery_config=config,
        query=config["query"],
        current_source=config["source"],
    )


@app.route("/favorites")
def view_favorites():
    config = build_gallery_config(
        "favorites",
        title="⭐ الصور المميزة بنجمة",
        allow_sort=False,
        show_back=True,
    )
    return render_template(
        "favorites.html",
        gallery_config=config,
        query=config["query"],
        current_source=config["source"],
    )


@app.route("/")
def index():
    config = build_gallery_config("main", title="الكاش الرئيسي")
    return render_template(
        "index.html",
        gallery_config=config,
        tiktok_folders=get_tiktok_folders(),
        query=config["query"],
        current_source=config["source"],
    )


@app.route("/search")
def search():
    query = request.args.get("q", "").strip()
    source_filter = request.args.get("source_filter", "all")

    if not query and source_filter == "all":
        return redirect(url_for("index"))

    config = build_gallery_config("all", title="محتويات المجلد", show_back=True)
    return render_template(
        "search_results.html",
        gallery_config=config,
        query=config["query"],
        current_source=config["source"],
    )

@app.route('/api/images')
def api_images():
    scope = request.args.get('scope', 'main')
    if scope not in VALID_SCOPES:
        scope = 'main'
    folder_name = request.args.get('folder', '')
    query = request.args.get('q', '').strip().lower()
    source_filter = request.args.get('source_filter', 'all')
    sort_by = request.args.get('sort_by', 'newest')
    seed = request.args.get('seed', type=int)
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', DEFAULT_PER_PAGE, type=int)
    per_page = min(max(per_page, 1), MAX_PER_PAGE)

    if scope == 'prompts':
        tag_ids = {tag_id for tag_id in request.args.get('tags', '').split(',') if tag_id}
        tags_data, index, matches, mode, threshold = prompt_context(request.args)
        images = prompt_stats.images_for_tags(tag_ids, matches, index)
    else:
        images = collect_images(scope, folder_name)

    range_start, range_end = prompt_stats.parse_time_range(request.args)
    images = prompt_stats.filter_time_range(images, range_start, range_end)
    images = filter_images(images, query, source_filter)
    if scope != 'favorites':
        images = apply_sorting(images, sort_by, seed)

    total_images = len(images)
    total_pages = math.ceil(total_images / per_page)
    page = min(max(page, 1), total_pages) if total_pages else 1

    start = (page - 1) * per_page
    favorite_paths = load_favorites_paths()
    page_images = [serialize_image(img, favorite_paths) for img in images[start:start + per_page]]

    return jsonify({
        'images': page_images,
        'total': total_images,
        'page': page,
        'total_pages': total_pages,
        'per_page': per_page
    })

@app.route("/toggle_favorite", methods=["POST"])
def toggle_favorite():
    data = request.get_json(silent=True) or {}
    image_to_toggle = {
        "relative_path": data.get("relative_path"),
        "name": data.get("name"),
        "model_name": data.get("model_name", "غير معروف"),
        "prompt_data": data.get("prompt_data", ""),
        "source_group": data.get("source_group", ""),
    }

    if not image_to_toggle["relative_path"]:
        return (
            jsonify({"status": "error", "message": "Missing image path"}),
            400,
        )

    favorites = []
    if os.path.exists(FAVORITES_FILE):
        try:
            with open(FAVORITES_FILE, "r", encoding="utf-8") as f:
                favorites = json.load(f)
        except json.JSONDecodeError:
            favorites = []

    found_index = -1
    for i, fav in enumerate(favorites):
        if fav.get("relative_path") == image_to_toggle["relative_path"]:
            found_index = i
            break

    if found_index != -1:
        favorites.pop(found_index)
        new_status = "unfavorited"
    else:
        favorites.append(image_to_toggle)
        new_status = "favorited"

    with open(FAVORITES_FILE, "w", encoding="utf-8") as f:
        json.dump(favorites, f, ensure_ascii=False, indent=4)

    JSON_CACHE.pop(str(FAVORITES_FILE), None)

    return jsonify({"status": new_status})


@app.route("/notes", methods=["GET", "POST"])
def handle_notes():
    if request.method == "POST":
        with open(NOTES_FILE, "w", encoding="utf-8") as f:
            f.write(request.data.decode("utf-8"))
        return jsonify({"status": "success"})
    else:
        if not os.path.exists(NOTES_FILE):
            return ""
        with open(NOTES_FILE, "r", encoding="utf-8") as f:
            return f.read()


@app.route("/exif/<path:image_path>")
def get_exif_data(image_path):
    if ".." in Path(image_path).parts:
        return jsonify({"MetadataUnavailable": True, "MetadataError": "Invalid image path"}), 400

    full_path = (BASE_DIR / image_path).resolve()
    if not full_path.is_file():
        print(f"ملف الصورة غير موجود عند طلب metadata: {full_path}")
        return jsonify({"MetadataUnavailable": True, "MetadataError": "Image file not found"}), 404

    try:
        flow_root = FLOW_FOLDER_PATH.resolve()
        is_flow_image = full_path == flow_root or flow_root in full_path.parents
    except OSError:
        is_flow_image = False

    if is_flow_image:
        sidecar_data = read_flow_sidecar(full_path)
        if sidecar_data is not None:
            return jsonify(sidecar_data)

    try:
        result = subprocess.run(
            ["exiftool", "-json", str(full_path)],
            capture_output=True,
            text=True,
            check=True,
            encoding="utf-8",
            errors="replace",
        )
        parsed = json.loads(result.stdout) if result.stdout.strip() else []
        metadata = parsed[0] if isinstance(parsed, list) and parsed else parsed
        if isinstance(metadata, dict) and metadata:
            return jsonify(metadata)
        return jsonify({"MetadataUnavailable": True})
    except Exception as e:
        print(f"Error fetching EXIF for {full_path}: {e}")
        return jsonify({"MetadataUnavailable": True, "MetadataError": str(e)})


@app.route("/image/<path:image_path>")
def serve_image(image_path):
    if ".." in Path(image_path).parts:
        return "Image not found", 404
    full_path = BASE_DIR / image_path
    if full_path.exists() and full_path.is_file():
        return send_file(full_path)
    return "Image not found", 404


@app.route("/thumb/<path:image_path>")
def serve_thumbnail(image_path):
    if ".." in Path(image_path).parts:
        return "Image not found", 404
    full_path = BASE_DIR / image_path
    if not full_path.is_file():
        return "Image not found", 404
    if Image is None:
        return send_file(full_path)
    try:
        thumb_path = build_thumbnail(full_path)
    except Exception as e:
        print(f"Thumbnail error for {full_path}: {e}")
        return send_file(full_path)
    response = send_file(thumb_path)
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response

def cache_stamp():
    stamps = []
    for cache_path in (MAIN_CACHE_FILE, SUBFOLDER_CACHE_FILE):
        try:
            stamps.append(os.path.getmtime(cache_path))
        except OSError:
            stamps.append(0)
    return tuple(stamps)


def prompt_context(args):
    mode = 'tolerant' if args.get('mode') == 'tolerant' else 'strict'
    percent = args.get('threshold', 85, type=float)
    threshold = min(1.0, max(0.5, percent / 100.0))
    tags_data = prompt_stats.load_tags()
    stamp = cache_stamp()
    index = prompt_stats.get_index(stamp, lambda: collect_images('all', ''))
    matches = prompt_stats.compute_matches(tags_data, index, stamp, mode, threshold)
    return tags_data, index, matches, mode, threshold


@app.route('/prompts')
def prompts_page():
    return render_template('prompts.html', query='', current_source='all')


@app.route('/api/prompts/stats')
def api_prompt_stats():
    tags_data, index, matches, mode, threshold = prompt_context(request.args)
    range_start, range_end = prompt_stats.parse_time_range(request.args)
    source = request.args.get('source_filter', 'all')
    payload = prompt_stats.build_stats(tags_data, matches, index, range_start, range_end, source)
    return jsonify(payload)


@app.route('/prompt-images')
def prompt_images():
    tag_ids = {tag_id for tag_id in request.args.get('tags', '').split(',') if tag_id}
    tags_data = prompt_stats.load_tags()
    selected_tags = [tag for tag in tags_data['tags'] if tag['id'] in tag_ids]

    extra = {}
    for key in ('tags', 'mode', 'threshold', 'range', 'from', 'to'):
        value = request.args.get(key, '').strip()
        if value:
            extra[key] = value

    mode = 'tolerant' if request.args.get('mode') == 'tolerant' else 'strict'
    percent = int(request.args.get('threshold', 85, type=float))
    mode_label = f'وضع التسامح ({percent}%)' if mode == 'tolerant' else 'مطابقة دقيقة'

    config = build_gallery_config(
        'prompts',
        title=f'صور البرومبتات المحددة ({len(selected_tags)})',
        extra=extra
    )
    return render_template('prompt_images.html',
                           gallery_config=config,
                           query=config['query'],
                           current_source=config['source'],
                           selected_tags=selected_tags,
                           mode_label=mode_label)
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002, debug=True, use_reloader=False)