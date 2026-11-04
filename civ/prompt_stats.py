import re
import json
import math
import hashlib
from datetime import datetime, timedelta
from pathlib import Path

TAGS_FILE = Path(r"C:\Users\Stark\Download\myhome\video_rating_app\civ\MyTags_Export.js")
STRIP_DESCRIPTION = True
UNKNOWN_FOLDER = 'بدون مجلد'
GENERIC_KEYS = {'tags', 'items', 'list', 'prompts'}
PRESET_DAYS = {'7d': 7, '30d': 30, '90d': 90, '365d': 365}

WORD_PATTERN = re.compile(r'[^\W_]+')
DESCRIPTION_PATTERN = re.compile(r'\$([^$]*)\$')
BLANK_LINES_PATTERN = re.compile(r'\n\s*\n')
TRAILING_COMMA_PATTERN = re.compile(r',(\s*[}\]])')
TRAILING_JUNK_PATTERN = re.compile(r'[\s,]+$')
SHORT_TAG_WORDS = 4
BOUNDARY_PATTERN = re.compile(r'[\n\r,.;:!?()\[\]{}"“”«»—–|/\\*•·،؛؟…]')
TAGS_CACHE = {'stamp': None, 'data': None}
INDEX_CACHE = {'stamp': None, 'index': None}
MATCH_CACHE = {}


def tokenize(text):
    return WORD_PATTERN.findall(str(text or '').lower())

def analyze(text):
    text = str(text or '').lower()
    words = []
    pieces = ['|']
    last_end = 0
    for match in WORD_PATTERN.finditer(text):
        if words and BOUNDARY_PATTERN.search(text, last_end, match.start()):
            pieces.append('|')
        word = match.group(0)
        words.append(word)
        pieces.append(word)
        last_end = match.end()
    if not words:
        return [], ''
    pieces.append('|')
    return words, ' '.join(pieces)
def split_description(raw):
    descriptions = [part.strip() for part in DESCRIPTION_PATTERN.findall(raw) if part.strip()]
    if not descriptions:
        return raw.strip(), ''
    prompt = DESCRIPTION_PATTERN.sub(' ', raw).strip()
    prompt = TRAILING_JUNK_PATTERN.sub('', prompt)
    return prompt, ' | '.join(descriptions)

def build_variants(prompt):
    texts = [prompt]
    parts = [part for part in BLANK_LINES_PATTERN.split(prompt) if part.strip()]
    if len(parts) > 1:
        texts.extend(parts)
    variants = []
    seen = set()
    for text in texts:
        words = tokenize(text)
        if not words:
            continue
        normalized = ' '.join(words)
        if normalized in seen:
            continue
        seen.add(normalized)
        sequence = r' (?:\| )?'.join(re.escape(word) for word in words)
        if len(words) < SHORT_TAG_WORDS:
            pattern = re.compile(r'\| ' + sequence + r' \|')
        else:
            pattern = re.compile(r'(?<= )' + sequence + r'(?= )')
        variants.append({
            'norm': ' ' + normalized + ' ',
            'tokens': frozenset(words),
            'pattern': pattern
        })
    return variants

def _parse_json_text(text):
    try:
        return json.loads(text)
    except ValueError:
        pass
    return json.loads(TRAILING_COMMA_PATTERN.sub(r'\1', text))


def _json_candidates(source):
    candidates = []
    for opener, closer in (('{', '}'), ('[', ']')):
        start = source.find(opener)
        end = source.rfind(closer)
        if start != -1 and end > start:
            candidates.append((start, source[start:end + 1]))
    candidates.sort(key=lambda item: item[0])
    return [text for _, text in candidates]


def _is_tag_list(value):
    return isinstance(value, list) and any(
        isinstance(item, dict) and isinstance(item.get('tag'), str) for item in value
    )


def _append_tags(items, folder, found):
    for item in items:
        if isinstance(item, dict) and isinstance(item.get('tag'), str):
            found.append((folder, item['tag']))


def _collect_tags(node, folder, found):
    if _is_tag_list(node):
        _append_tags(node, folder, found)
        return
    if isinstance(node, dict):
        for key, value in node.items():
            if key in GENERIC_KEYS:
                own_name = node.get('name')
                name = own_name if isinstance(own_name, str) and own_name else folder
            else:
                name = str(key)
            if _is_tag_list(value):
                _append_tags(value, name, found)
            else:
                _collect_tags(value, name, found)
    elif isinstance(node, list):
        for item in node:
            _collect_tags(item, folder, found)


def _read_tags_file():
    source = TAGS_FILE.read_text(encoding='utf-8-sig')
    for candidate in _json_candidates(source):
        try:
            data = _parse_json_text(candidate)
        except ValueError:
            continue
        found = []
        _collect_tags(data, UNKNOWN_FOLDER, found)
        if found:
            return found
    return None


def _make_tags(found):
    tags = []
    seen = set()
    for folder, raw_tag in found:
        prompt, description = split_description(raw_tag)
        variants = build_variants(prompt)
        if not variants:
            continue
        key = (folder, variants[0]['norm'])
        if key in seen:
            continue
        seen.add(key)
        tag_id = hashlib.sha1((folder + '\x00' + variants[0]['norm']).encode('utf-8')).hexdigest()[:12]
        tags.append({
            'id': tag_id,
            'folder': folder,
            'text': prompt if STRIP_DESCRIPTION else raw_tag.strip(),
            'desc': description,
            'variants': variants,
            'order': len(tags)
        })
    return tags


def load_tags():
    try:
        modified = TAGS_FILE.stat().st_mtime
    except OSError:
        return {'stamp': None, 'tags': [], 'error': f'ملف البرومبتات غير موجود في: {TAGS_FILE}'}

    if TAGS_CACHE['stamp'] == modified and TAGS_CACHE['data'] is not None:
        return TAGS_CACHE['data']

    try:
        found = _read_tags_file()
    except (OSError, UnicodeDecodeError) as error:
        data = {'stamp': modified, 'tags': [], 'error': f'تعذرت قراءة الملف: {error}'}
    else:
        if found is None:
            data = {'stamp': modified, 'tags': [], 'error': 'لم أجد أي برومبتات في الملف. تأكد من بنيته.'}
        else:
            data = {'stamp': modified, 'tags': _make_tags(found), 'error': None}

    TAGS_CACHE['stamp'] = modified
    TAGS_CACHE['data'] = data
    return data

def build_image_index(images):
    entries = []
    postings = {}
    seen = set()
    sources = set()
    for image in images:
        path = image.get('relative_path')
        if not path or path in seen:
            continue
        seen.add(path)
        words, marked = analyze(image.get('prompt_data'))
        if not words:
            continue
        position = len(entries)
        token_set = frozenset(words)
        entries.append({'image': image, 'marked': marked, 'tokens': token_set})
        if image.get('source_group'):
            sources.add(image['source_group'])
        for word in token_set:
            postings.setdefault(word, []).append(position)
    return {'entries': entries, 'postings': postings, 'sources': sorted(sources)}
def get_index(stamp, load_images):
    if INDEX_CACHE['index'] is None or INDEX_CACHE['stamp'] != stamp:
        INDEX_CACHE['index'] = build_image_index(load_images())
        INDEX_CACHE['stamp'] = stamp
    return INDEX_CACHE['index']

def match_variant(variant, index, mode, threshold):
    words = variant['tokens']
    count = len(words)
    if not count:
        return set()

    if mode == 'tolerant':
        needed = max(1, math.ceil(threshold * count - 1e-9))
    else:
        needed = count

    spare = count - needed + 1
    postings = index['postings']
    rarest = sorted(words, key=lambda word: len(postings.get(word, ())))[:spare]

    candidates = set()
    for word in rarest:
        candidates.update(postings.get(word, ()))

    entries = index['entries']
    pattern = variant['pattern']
    found = set()
    for position in candidates:
        entry = entries[position]
        shared = len(words & entry['tokens'])
        if mode == 'tolerant':
            if shared >= needed:
                found.add(position)
        elif shared == count and pattern.search(entry['marked']):
            found.add(position)
    return found

def compute_matches(tags_data, index, images_stamp, mode, threshold):
    effective = round(threshold, 3) if mode == 'tolerant' else 1.0
    key = (tags_data['stamp'], images_stamp, mode, effective)
    cached = MATCH_CACHE.get(key)
    if cached is not None:
        return cached

    result = {}
    for tag in tags_data['tags']:
        found = set()
        for variant in tag['variants']:
            found |= match_variant(variant, index, mode, threshold)
        result[tag['id']] = found

    if len(MATCH_CACHE) >= 6:
        MATCH_CACHE.pop(next(iter(MATCH_CACHE)))
    MATCH_CACHE[key] = result
    return result


def _parse_day(text):
    try:
        return datetime.strptime(str(text or '').strip(), '%Y-%m-%d')
    except ValueError:
        return None


def parse_time_range(args):
    kind = args.get('range', 'all')
    now = datetime.now()

    if kind == 'today':
        return datetime(now.year, now.month, now.day).timestamp(), None

    if kind in PRESET_DAYS:
        return (now - timedelta(days=PRESET_DAYS[kind])).timestamp(), None

    if kind == 'custom':
        first_day = _parse_day(args.get('from'))
        last_day = _parse_day(args.get('to'))
        start = first_day.timestamp() if first_day else None
        end = (last_day + timedelta(days=1)).timestamp() if last_day else None
        return start, end

    return None, None


def filter_time_range(images, start, end):
    if start is None and end is None:
        return images
    result = []
    for image in images:
        stamp = image.get('_ts', 0.0)
        if start is not None and stamp < start:
            continue
        if end is not None and stamp >= end:
            continue
        result.append(image)
    return result


def build_stats(tags_data, matches, index, start, end, source):
    entries = index['entries']
    allowed_cache = {}

    def is_allowed(position):
        cached = allowed_cache.get(position)
        if cached is None:
            image = entries[position]['image']
            stamp = image.get('_ts', 0.0)
            cached = True
            if source != 'all' and image.get('source_group') != source:
                cached = False
            if cached and start is not None and stamp < start:
                cached = False
            if cached and end is not None and stamp >= end:
                cached = False
            allowed_cache[position] = cached
        return cached

    rows = []
    folders = {}
    all_positions = set()
    used_tags = 0

    for tag in tags_data['tags']:
        positions = [position for position in matches.get(tag['id'], ()) if is_allowed(position)]
        last = max((entries[position]['image'].get('_ts', 0.0) for position in positions), default=0.0)

        folder = folders.setdefault(tag['folder'], {
            'name': tag['folder'],
            'images': set(),
            'tags': 0,
            'last': 0.0,
            'order': len(folders)
        })
        folder['images'].update(positions)
        folder['tags'] += 1
        folder['last'] = max(folder['last'], last)

        all_positions.update(positions)
        if positions:
            used_tags += 1

        rows.append({
            'id': tag['id'],
            'folder': tag['folder'],
            'text': tag['text'],
            'desc': tag['desc'],
            'count': len(positions),
            'last': last,
            'order': tag['order']
        })

    folder_rows = [{
        'name': folder['name'],
        'count': len(folder['images']),
        'tags': folder['tags'],
        'last': folder['last'],
        'order': folder['order']
    } for folder in folders.values()]

    return {
        'error': tags_data['error'],
        'tags': rows,
        'folders': folder_rows,
        'sources': index['sources'],
        'total_images': len(all_positions),
        'used_tags': used_tags,
        'total_tags': len(rows)
    }


def images_for_tags(tag_ids, matches, index):
    positions = set()
    for tag_id in tag_ids:
        positions |= matches.get(tag_id, set())
    entries = index['entries']
    return [entries[position]['image'] for position in sorted(positions)]