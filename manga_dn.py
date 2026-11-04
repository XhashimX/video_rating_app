import os
import io
import re
import requests
import threading
import fitz
import easyocr
import zipfile
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageDraw, ImageFont
import arabic_reshaper
from bidi.algorithm import get_display
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE_DIR = r"C:\Users\Stark\Download\myhome\video_rating_app\manga_pages"
DEFAULT_MANGA_ID = "E0iKp"

if not os.path.exists(BASE_DIR):
    os.makedirs(BASE_DIR)

def log_message(text_widget, message):
    def update():
        text_widget.insert(tk.END, message + "\n")
        text_widget.see(tk.END)
    text_widget.after(0, update)

def wrap_text(text, font, max_width, draw):
    words = text.split()
    lines = []
    current_line = ""
    for word in words:
        test_line = f"{current_line} {word}".strip()
        reshaped_test = arabic_reshaper.reshape(test_line)
        bidi_test = get_display(reshaped_test)
        bbox = draw.textbbox((0, 0), bidi_test, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
            current_line = word
    if current_line:
        lines.append(current_line)
    return lines

class MangaApp:
    def __init__(self, root):
        self.root = root
        self.root.title("RaterManga Studio v4.2 - Ultimate Edition")
        self.root.geometry("900x800")
        
        self.shared_reader = None
        
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        self.tab_download = ttk.Frame(self.notebook)
        self.tab_ocr = ttk.Frame(self.notebook)
        self.tab_replace = ttk.Frame(self.notebook)
        self.tab_convert = ttk.Frame(self.notebook)
        
        self.notebook.add(self.tab_download, text="1. Smart Download")
        self.notebook.add(self.tab_ocr, text="2. Fast OCR")
        self.notebook.add(self.tab_replace, text="3. Replace & Translate")
        self.notebook.add(self.tab_convert, text="4. Format Converter")
        
        self.setup_download_tab()
        self.setup_ocr_tab()
        self.setup_replace_tab()
        self.setup_convert_tab()
        
        log_frame = ttk.LabelFrame(root, text="Output Console")
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        self.log_area = tk.Text(log_frame, height=12, state=tk.NORMAL, bg="black", fg="lime", font=("Consolas", 10))
        self.log_area.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.refresh_pdf_lists()
        log_message(self.log_area, f"System Ready. Base Directory: {BASE_DIR}")

    def refresh_pdf_lists(self):
        valid_files = [f for f in os.listdir(BASE_DIR) if f.lower().endswith(('.pdf', '.cbz'))]
        
        self.ocr_listbox.delete(0, tk.END)
        for f in valid_files:
            self.ocr_listbox.insert(tk.END, f)
            
        self.replace_combo['values'] = valid_files
        if valid_files:
            self.replace_combo.set(valid_files[0])
            
        self.convert_combo['values'] = valid_files
        if valid_files:
            self.convert_combo.set(valid_files[0])
            
        log_message(self.log_area, "Directory synced (PDF and CBZ files detected).")

    # ==========================
    # 1. DOWNLOAD TAB
    # ==========================
    def setup_download_tab(self):
        ttk.Label(self.tab_download, text="Manga ID:").grid(row=0, column=0, padx=10, pady=10, sticky="w")
        self.manga_id_entry = ttk.Entry(self.tab_download, width=20)
        self.manga_id_entry.insert(0, DEFAULT_MANGA_ID)
        self.manga_id_entry.grid(row=0, column=1, sticky="w", padx=10, pady=10)
        
        ttk.Label(self.tab_download, text="Start Number (Optional):").grid(row=0, column=2, padx=10, pady=10, sticky="e")
        self.start_num_entry = ttk.Entry(self.tab_download, width=15)
        self.start_num_entry.grid(row=0, column=3, sticky="w", padx=10, pady=10)
        
        ttk.Label(self.tab_download, text="Custom Name (Optional):").grid(row=1, column=0, padx=10, pady=10, sticky="w")
        self.custom_name_entry = ttk.Entry(self.tab_download, width=20)
        self.custom_name_entry.grid(row=1, column=1, sticky="w", padx=10, pady=10)
        
        comp_frame = ttk.Frame(self.tab_download)
        comp_frame.grid(row=1, column=2, columnspan=2, sticky="w", padx=10, pady=10)
        
        self.compress_var = tk.BooleanVar(value=False)
        self.compress_check = ttk.Checkbutton(comp_frame, text="Compress PDF", variable=self.compress_var, command=self.toggle_quality_state)
        self.compress_check.pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Label(comp_frame, text="Quality (1-100):").pack(side=tk.LEFT)
        self.quality_entry = ttk.Entry(comp_frame, width=8)
        self.quality_entry.insert(0, "90")
        self.quality_entry.pack(side=tk.LEFT, padx=5)
        self.quality_entry.config(state="disabled")
        
        ttk.Label(self.tab_download, text="Paste Links or Codes (Separated by lines, spaces, or commas):").grid(row=2, column=0, columnspan=4, padx=10, pady=(10,0), sticky="w")
        
        self.chapters_text = tk.Text(self.tab_download, height=8, width=80)
        self.chapters_text.grid(row=3, column=0, columnspan=4, padx=10, pady=5)
        
        self.btn_download = ttk.Button(self.tab_download, text="Start Parallel Download", command=self.start_download)
        self.btn_download.grid(row=4, column=0, columnspan=4, pady=15)

    def toggle_quality_state(self):
        if self.compress_var.get():
            self.quality_entry.config(state="normal")
        else:
            self.quality_entry.config(state="disabled")

    def parse_input_codes(self, raw_text, manga_id):
        items = re.split(r'[,\s\n]+', raw_text)
        codes = []
        for item in items:
            item = item.strip()
            if not item: continue
            if f"read/{manga_id}/" in item:
                parts = item.split(f"read/{manga_id}/")[1]
                clean_code = parts.split('#')[0].split('/')[0]
                codes.append(clean_code)
            else:
                codes.append(item)
        return codes

    def start_download(self):
        manga_id = self.manga_id_entry.get().strip()
        raw_input = self.chapters_text.get("1.0", tk.END).strip()
        start_num_str = self.start_num_entry.get().strip()
        custom_name = self.custom_name_entry.get().strip()
        compress_enabled = self.compress_var.get()
        quality_val = self.quality_entry.get().strip()
        
        if not manga_id or not raw_input:
            messagebox.showwarning("Input Error", "Manga ID and Chapter input are required.")
            return
            
        codes = self.parse_input_codes(raw_input, manga_id)
        if not codes:
            messagebox.showwarning("Input Error", "No valid codes found.")
            return
            
        threading.Thread(target=self.download_manager, args=(manga_id, codes, start_num_str, custom_name, compress_enabled, quality_val), daemon=True).start()

    def download_manager(self, manga_id, codes, start_num_str, custom_name, compress_enabled, quality_val):
        log_message(self.log_area, f"Starting parallel download for {len(codes)} chapters...")
        
        start_val = int(start_num_str) if start_num_str.isdigit() else None
        try:
            q_val = int(quality_val)
            if not (1 <= q_val <= 100): q_val = 90
        except ValueError:
            q_val = 90
            
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = []
            for i, code in enumerate(codes):
                prefix_parts = []
                if start_val is not None: prefix_parts.append(str(start_val + i))
                if custom_name: prefix_parts.append(custom_name)
                    
                prefix = "_".join(prefix_parts) + "_" if prefix_parts else ""
                futures.append(executor.submit(self.download_single_chapter, manga_id, code, prefix, compress_enabled, q_val))
                
            for future in as_completed(futures):
                log_message(self.log_area, future.result())
                
        self.root.after(0, self.refresh_pdf_lists)

    def download_single_chapter(self, manga_id, chapter_id, prefix, compress_enabled, quality_val):
        images = []
        page = 0
        while True:
            url = f"https://atsu.moe/static/pages/{manga_id}/{chapter_id}/{page}.webp"
            try:
                r = requests.get(url, timeout=10)
                if r.status_code == 200:
                    img = Image.open(io.BytesIO(r.content))
                    if img.mode in ("RGBA", "P"): img = img.convert("RGB")
                    images.append(img)
                    page += 1
                else: 
                    break
            except Exception: 
                break
                
        if images:
            file_name = f"{prefix}{chapter_id}.pdf"
            out_path = os.path.join(BASE_DIR, file_name)
            save_kwargs = {"save_all": True, "append_images": images[1:]}
            if compress_enabled:
                save_kwargs["quality"] = quality_val
                save_kwargs["optimize"] = True
                
            images[0].save(out_path, **save_kwargs)
            for img in images: img.close()
            return f"Finished Download: {file_name} ({page} pages)"
        return f"Failed Download: {chapter_id} (No pages found)"

    def get_cbz_images(self, cbz_path):
        valid_exts = ('.png', '.jpg', '.jpeg', '.webp', '.bmp')
        imgs_data = []
        with zipfile.ZipFile(cbz_path, 'r') as z:
            names = [n for n in z.namelist() if n.lower().endswith(valid_exts)]
            names.sort(key=lambda var:[int(x) if x.isdigit() else x for x in re.split(r'(\d+)', var)])
            for name in names:
                imgs_data.append({"name": name, "bytes": z.read(name)})
        return imgs_data

    # ==========================
    # 2. OCR TAB
    # ==========================
    def setup_ocr_tab(self):
        ttk.Label(self.tab_ocr, text="Select File(s) (PDF or CBZ):").grid(row=0, column=0, columnspan=2, padx=10, pady=10, sticky="w")
        btn_refresh = ttk.Button(self.tab_ocr, text="Refresh List", command=self.refresh_pdf_lists)
        btn_refresh.grid(row=0, column=2, padx=10, pady=10, sticky="e")
        
        list_frame = ttk.Frame(self.tab_ocr)
        list_frame.grid(row=1, column=0, columnspan=3, padx=10, pady=5, sticky="nsew")
        
        self.ocr_listbox = tk.Listbox(list_frame, selectmode=tk.EXTENDED, height=12, exportselection=False, font=("Courier New", 10))
        self.ocr_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.ocr_listbox.bind('<<ListboxSelect>>', self.on_listbox_select)
        
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.ocr_listbox.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.ocr_listbox.config(yscrollcommand=scrollbar.set)
        
        start_page_frame = ttk.Frame(self.tab_ocr)
        start_page_frame.grid(row=2, column=0, columnspan=3, padx=10, pady=5, sticky="w")
        
        self.start_page_var = tk.BooleanVar(value=False)
        self.start_page_check = ttk.Checkbutton(start_page_frame, text="Ignore pages before:", variable=self.start_page_var, command=self.toggle_start_page_state)
        self.start_page_check.pack(side=tk.LEFT, padx=(0, 5))
        self.start_page_check.config(state="disabled")
        
        self.start_page_entry = ttk.Entry(start_page_frame, width=8)
        self.start_page_entry.insert(0, "1")
        self.start_page_entry.pack(side=tk.LEFT, padx=5)
        self.start_page_entry.config(state="disabled")
        
        self.info_lbl = ttk.Label(start_page_frame, text="(Select single file to customize start page)")
        self.info_lbl.pack(side=tk.LEFT, padx=10)
        
        ocr_comp_frame = ttk.Frame(self.tab_ocr)
        ocr_comp_frame.grid(row=3, column=0, columnspan=3, padx=10, pady=5, sticky="w")
        
        self.ocr_compress_var = tk.BooleanVar(value=False)
        self.ocr_compress_check = ttk.Checkbutton(ocr_comp_frame, text="Compress before OCR (Lossy):", variable=self.ocr_compress_var, command=self.toggle_ocr_compress_state)
        self.ocr_compress_check.pack(side=tk.LEFT, padx=(0, 5))
        
        ttk.Label(ocr_comp_frame, text="Quality (1-100):").pack(side=tk.LEFT)
        self.ocr_quality_entry = ttk.Entry(ocr_comp_frame, width=8)
        self.ocr_quality_entry.insert(0, "40")
        self.ocr_quality_entry.pack(side=tk.LEFT, padx=5)
        self.ocr_quality_entry.config(state="disabled")
        
        self.btn_ocr = ttk.Button(self.tab_ocr, text="Run Parallel OCR on Selected", command=self.start_ocr)
        self.btn_ocr.grid(row=4, column=0, columnspan=3, pady=15)
        
        self.tab_ocr.rowconfigure(1, weight=1)
        self.tab_ocr.columnconfigure(1, weight=1)

    def on_listbox_select(self, event):
        selected = self.ocr_listbox.curselection()
        if len(selected) == 1:
            self.start_page_check.config(state="normal")
            if self.start_page_var.get():
                self.start_page_entry.config(state="normal")
        else:
            self.start_page_var.set(False)
            self.start_page_check.config(state="disabled")
            self.start_page_entry.config(state="disabled")

    def toggle_start_page_state(self):
        selected = self.ocr_listbox.curselection()
        if self.start_page_var.get() and len(selected) == 1:
            self.start_page_entry.config(state="normal")
        else:
            self.start_page_entry.config(state="disabled")

    def toggle_ocr_compress_state(self):
        if self.ocr_compress_var.get():
            self.ocr_quality_entry.config(state="normal")
        else:
            self.ocr_quality_entry.config(state="disabled")

    def start_ocr(self):
        selected_indices = self.ocr_listbox.curselection()
        if not selected_indices:
            messagebox.showwarning("Selection Error", "Please select at least one file.")
            return
            
        selected_files = [self.ocr_listbox.get(i) for i in selected_indices]
        start_idx = 0
        if len(selected_files) == 1 and self.start_page_var.get():
            try:
                start_page_num = int(self.start_page_entry.get())
                start_idx = max(0, start_page_num - 1)
            except ValueError:
                start_idx = 0
                
        ocr_compress_enabled = self.ocr_compress_var.get()
        try:
            ocr_quality = int(self.ocr_quality_entry.get().strip())
            if not (1 <= ocr_quality <= 100): ocr_quality = 40
        except ValueError:
            ocr_quality = 40
            
        threading.Thread(target=self.ocr_batch_manager, args=(selected_files, start_idx, ocr_compress_enabled, ocr_quality), daemon=True).start()

    def group_text_boxes(self, ocr_results, distance_threshold=70):
        parsed_boxes = []
        for box, text, prob in ocr_results:
            x_coords = [pt[0] for pt in box]
            y_coords = [pt[1] for pt in box]
            parsed_boxes.append({"x1": int(min(x_coords)), "y1": int(min(y_coords)), "x2": int(max(x_coords)), "y2": int(max(y_coords)), "text": text})

        clusters = []
        for box in parsed_boxes:
            added = False
            for cluster in clusters:
                cx1, cy1, cx2, cy2 = cluster["box"]
                dx = max(0, max(cx1, box["x1"]) - min(cx2, box["x2"]))
                dy = max(0, max(cy1, box["y1"]) - min(cy2, box["y2"]))
                if dx < distance_threshold and dy < distance_threshold:
                    cluster["box"] = (min(cx1, box["x1"]), min(cy1, box["y1"]), max(cx2, box["x2"]), max(cy2, box["y2"]))
                    cluster["texts"].append((box["y1"], box["text"]))
                    added = True
                    break
            if not added:
                clusters.append({"box": (box["x1"], box["y1"], box["x2"], box["y2"]), "texts": [(box["y1"], box["text"])]})

        final_lines = []
        for c in clusters:
            sorted_texts = [t[1] for t in sorted(c["texts"], key=lambda x: x[0])]
            final_lines.append((c["box"][0], c["box"][1], c["box"][2], c["box"][3], " ".join(sorted_texts)))
        return final_lines

    def ocr_page_task(self, page_data, page_num, ocr_compress_enabled, ocr_quality):
        if self.shared_reader is None:
            self.shared_reader = easyocr.Reader(['en', 'ja'])
            
        factor_x, factor_y = 1.0, 1.0
        processed_data = page_data
        
        if ocr_compress_enabled:
            try:
                img = Image.open(io.BytesIO(page_data))
                orig_w, orig_h = img.size
                max_dim = 1200
                if orig_w > max_dim or orig_h > max_dim:
                    img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
                new_w, new_h = img.size
                factor_x, factor_y = orig_w / new_w, orig_h / new_h
                out_io = io.BytesIO()
                img.convert("RGB").save(out_io, format="JPEG", quality=ocr_quality)
                processed_data = out_io.getvalue()
                img.close()
            except Exception: pass
                
        results = self.shared_reader.readtext(processed_data)
        scaled_results = []
        if ocr_compress_enabled and (factor_x != 1.0 or factor_y != 1.0):
            for box, text, prob in results:
                scaled_results.append(([[pt[0] * factor_x, pt[1] * factor_y] for pt in box], text, prob))
        else:
            scaled_results = results
            
        grouped_results = self.group_text_boxes(scaled_results, distance_threshold=70)
        return page_num, [f"{page_num + 1} | {x1},{y1},{x2},{y2} | {text}" for x1, y1, x2, y2, text in grouped_results]

    def ocr_batch_manager(self, file_names, start_idx, ocr_compress_enabled, ocr_quality):
        total_files = len(file_names)
        log_message(self.log_area, f"Batch OCR started for {total_files} files.")
        for idx, file_name in enumerate(file_names):
            log_message(self.log_area, f"\n[{idx+1}/{total_files}] Processing file: {file_name}")
            current_start = start_idx if total_files == 1 else 0
            self.ocr_parallel_logic(os.path.join(BASE_DIR, file_name), current_start, ocr_compress_enabled, ocr_quality)
        log_message(self.log_area, "\n✓ All selected files have been processed!")

    def ocr_parallel_logic(self, file_path, start_idx=0, ocr_compress_enabled=False, ocr_quality=40):
        file_name = os.path.basename(file_path)
        base_name = os.path.splitext(file_name)[0]
        txt_path = os.path.join(BASE_DIR, f"{base_name}_ocr.txt")
        
        pages_to_process = []
        total_pages = 0
        if file_name.lower().endswith('.pdf'):
            doc = fitz.open(file_path)
            total_pages = len(doc)
            for i in range(start_idx, total_pages):
                pages_to_process.append((doc.load_page(i).get_pixmap().tobytes("png"), i))
        elif file_name.lower().endswith('.cbz'):
            cbz_imgs = self.get_cbz_images(file_path)
            total_pages = len(cbz_imgs)
            for i in range(start_idx, total_pages):
                pages_to_process.append((cbz_imgs[i]["bytes"], i))
                
        if not pages_to_process:
            return
            
        all_results = [None] * total_pages
        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = [executor.submit(self.ocr_page_task, data, i, ocr_compress_enabled, ocr_quality) for data, i in pages_to_process]
            for future in as_completed(futures):
                p_num, lines = future.result()
                all_results[p_num] = lines
                log_message(self.log_area, f"  - {file_name}: Page {p_num + 1} processed")

        with open(txt_path, "w", encoding="utf-8") as f:
            for i, lines in enumerate(all_results):
                if lines is not None:
                    f.write(f"\n--- Page {i+1} ---\n")
                    for line in lines:
                        f.write(line + "\n")
                        log_message(self.log_area, f"  {line}")
        log_message(self.log_area, f"✓ Finished OCR for {file_name}. Saved to TXT.")

    # ==========================
    # 3. REPLACE TAB (Fix included)
    # ==========================
    def setup_replace_tab(self):
        ttk.Label(self.tab_replace, text="Select PDF or CBZ:").grid(row=0, column=0, padx=10, pady=10, sticky="w")
        self.replace_combo = ttk.Combobox(self.tab_replace, width=50, state="readonly")
        self.replace_combo.grid(row=0, column=1, padx=10, pady=10)
        
        ttk.Label(self.tab_replace, text="Rules (Page | X1,Y1,X2,Y2 | Text):").grid(row=1, column=0, columnspan=3, padx=10, pady=(10,0), sticky="w")
        self.rules_text = tk.Text(self.tab_replace, height=12, width=80, font=("Courier New", 10))
        self.rules_text.grid(row=2, column=0, columnspan=3, padx=10, pady=5)
        
        options_frame = ttk.Frame(self.tab_replace)
        options_frame.grid(row=3, column=0, columnspan=3, padx=10, pady=5, sticky="w")
        
        self.side_by_side_var = tk.BooleanVar(value=False)
        self.side_by_side_check = ttk.Checkbutton(options_frame, text="Side-by-Side (Ar+En)", variable=self.side_by_side_var)
        self.side_by_side_check.pack(side=tk.LEFT, padx=(0, 15))

        self.only_translated_var = tk.BooleanVar(value=True)
        self.only_translated_check = ttk.Checkbutton(options_frame, text="Export Only Translated Pages", variable=self.only_translated_var)
        self.only_translated_check.pack(side=tk.LEFT, padx=(0, 15))

        ttk.Label(options_frame, text="Font Size:").pack(side=tk.LEFT)
        self.font_size_entry = ttk.Entry(options_frame, width=5)
        self.font_size_entry.insert(0, "25")
        self.font_size_entry.pack(side=tk.LEFT, padx=(5, 15))

        self.font_bold_var = tk.BooleanVar(value=False)
        self.font_bold_check = ttk.Checkbutton(options_frame, text="Bold", variable=self.font_bold_var)
        self.font_bold_check.pack(side=tk.LEFT)
        
        self.btn_replace = ttk.Button(self.tab_replace, text="Apply Translation", command=self.start_replace)
        self.btn_replace.grid(row=4, column=0, columnspan=3, pady=10)

    def start_replace(self):
        file_name = self.replace_combo.get()
        rules = self.rules_text.get("1.0", tk.END).strip()
        if not file_name or not rules: return
        
        file_path = os.path.join(BASE_DIR, file_name)
        only_translated = self.only_translated_var.get()
        font_size = self.font_size_entry.get().strip()
        is_bold = self.font_bold_var.get()
        is_sbs = self.side_by_side_var.get()
        
        threading.Thread(target=self.replace_logic, args=(file_path, rules, only_translated, font_size, is_bold, is_sbs), daemon=True).start()

    def replace_logic(self, file_path, rules_text, only_translated=True, font_size_str="25", is_bold=False, is_sbs=False):
        try:
            log_message(self.log_area, "Applying Translations...")
            inst = {}
            for line in rules_text.split('\n'):
                try:
                    parts = line.split('|')
                    p_idx = int(parts[0].strip()) - 1
                    box = [int(c.strip()) for c in parts[1].split(',')]
                    txt = parts[2].strip()
                    if p_idx not in inst: inst[p_idx] = []
                    inst[p_idx].append({"box": box, "text": txt})
                except: continue
            
            try: f_size = int(font_size_str)
            except ValueError: f_size = 25
                
            font_name = "arialbd.ttf" if is_bold else "arial.ttf"
            try: font = ImageFont.truetype(font_name, f_size)
            except: 
                try: font = ImageFont.truetype("arial.ttf", f_size)
                except: font = ImageFont.load_default()
            
            file_name = os.path.basename(file_path)
            base_name = os.path.splitext(file_name)[0]
            is_pdf = file_name.lower().endswith('.pdf')
            
            if is_pdf:
                doc = fitz.open(file_path)
                total_pages = len(doc)
                out_name = os.path.join(BASE_DIR, f"{base_name}_{'compare' if is_sbs else 'translated'}.pdf")
                out_doc = fitz.open() # مستند فارغ للنتيجة
            else:
                cbz_imgs = self.get_cbz_images(file_path)
                total_pages = len(cbz_imgs)
                out_name = os.path.join(BASE_DIR, f"{base_name}_{'compare' if is_sbs else 'translated'}.cbz")
                z_out = zipfile.ZipFile(out_name, 'w', zipfile.ZIP_DEFLATED)
                
            pages_processed_count = 0
            
            for i in range(total_pages):
                if only_translated and i not in inst:
                    continue
                    
                if is_pdf: raw_bytes = doc.load_page(i).get_pixmap().tobytes("png")
                else: raw_bytes = cbz_imgs[i]["bytes"]
                    
                img_orig = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
                img_trans = img_orig.copy()
                
                if i in inst:
                    draw = ImageDraw.Draw(img_trans)
                    for item in inst[i]:
                        b = item["box"]
                        draw.rectangle([b[0], b[1], b[2], b[3]], fill="white")
                        wrapped = wrap_text(item["text"], font, (b[2]-b[0])-10, draw)
                        h = f_size + 5 
                        sy = b[1] + ((b[3]-b[1]) - (len(wrapped)*h)) // 2
                        for idx, l in enumerate(wrapped):
                            bt = get_display(arabic_reshaper.reshape(l))
                            tw = draw.textbbox((0,0), bt, font=font)[2]
                            draw.text((b[0]+((b[2]-b[0])-tw)//2, sy+(idx*h)), bt, font=font, fill="black")
                    log_message(self.log_area, f"Page {i+1} Translated.")
                
                if is_sbs:
                    stitched = Image.new("RGB", (img_trans.width + img_orig.width, max(img_trans.height, img_orig.height)), "black")
                    stitched.paste(img_trans, (0, 0))
                    stitched.paste(img_orig, (img_trans.width, 0))
                    final_img = stitched
                else:
                    final_img = img_trans

                # الحفظ المباشر صفحة بصفحة لمنع امتلاء الذاكرة
                img_io = io.BytesIO()
                final_img.save(img_io, format="JPEG", quality=90)
                img_io.seek(0)
                
                if is_pdf:
                    page = out_doc.new_page(width=final_img.width, height=final_img.height)
                    page.insert_image(page.rect, stream=img_io.read())
                else:
                    z_out.writestr(f"page_{pages_processed_count+1:03d}.jpg", img_io.read())
                    
                # تحرير المساحة من الرام
                if is_sbs: stitched.close()
                img_trans.close()
                img_orig.close()
                pages_processed_count += 1

            if pages_processed_count == 0:
                log_message(self.log_area, "No pages matched the translation rules. Process aborted.")
                if not is_pdf: z_out.close()
                else: out_doc.close()
                return
                
            # حفظ الملف النهائي
            if is_pdf:
                out_doc.save(out_name)
                out_doc.close()
            else:
                z_out.close()
                
            log_message(self.log_area, f"✓ Final Document Saved: {os.path.basename(out_name)}")

        except Exception as e:
            log_message(self.log_area, f"ERROR processing translations: {str(e)}")

    # ==========================
    # 4. FORMAT CONVERTER TAB
    # ==========================
    def setup_convert_tab(self):
        ttk.Label(self.tab_convert, text="Select PDF or CBZ:").grid(row=0, column=0, padx=10, pady=10, sticky="w")
        self.convert_combo = ttk.Combobox(self.tab_convert, width=50, state="readonly")
        self.convert_combo.grid(row=0, column=1, padx=10, pady=10)
        
        info_text = "This tool converts PDF to CBZ, or CBZ to PDF without losing any original image quality (Lossless Extraction)."
        info_lbl = ttk.Label(self.tab_convert, text=info_text)
        info_lbl.grid(row=1, column=0, columnspan=2, padx=10, pady=(0,15), sticky="w")
        
        self.btn_convert = ttk.Button(self.tab_convert, text="Start Lossless Conversion", command=self.start_convert)
        self.btn_convert.grid(row=2, column=0, columnspan=2, pady=5)

    def start_convert(self):
        file_name = self.convert_combo.get()
        if not file_name: 
            messagebox.showwarning("Input Error", "Please select a file to convert.")
            return
        file_path = os.path.join(BASE_DIR, file_name)
        threading.Thread(target=self.convert_logic, args=(file_path,), daemon=True).start()

    def convert_logic(self, file_path):
        file_name = os.path.basename(file_path)
        base_name = os.path.splitext(file_name)[0]
        ext = file_name.lower().split('.')[-1]

        try:
            if ext == "pdf":
                out_name = os.path.join(BASE_DIR, f"{base_name}_converted.cbz")
                log_message(self.log_area, f"Converting PDF to CBZ losslessly: {file_name}")
                
                doc = fitz.open(file_path)
                with zipfile.ZipFile(out_name, 'w', zipfile.ZIP_STORED) as z_out:
                    for i in range(len(doc)):
                        page = doc[i]
                        images = page.get_images()
                        # استخراج الصورة الخام دون التأثير على جودتها
                        if images:
                            xref = images[0][0]
                            base_image = doc.extract_image(xref)
                            img_bytes = base_image["image"]
                            img_ext = base_image["ext"]
                            z_out.writestr(f"page_{i+1:03d}.{img_ext}", img_bytes)
                        else:
                            # في حال كانت الصفحة خالية من الصور، التقط الشاشة لها
                            pix = page.get_pixmap(dpi=300)
                            z_out.writestr(f"page_{i+1:03d}.png", pix.tobytes("png"))
                doc.close()
                
            elif ext == "cbz":
                out_name = os.path.join(BASE_DIR, f"{base_name}_converted.pdf")
                log_message(self.log_area, f"Converting CBZ to PDF losslessly: {file_name}")
                
                cbz_imgs = self.get_cbz_images(file_path)
                doc = fitz.open()
                
                for idx, img_data in enumerate(cbz_imgs):
                    img_bytes = img_data["bytes"]
                    # معرفة أبعاد الصورة دون التلاعب بالبيانات الداخلية لها
                    try:
                        with Image.open(io.BytesIO(img_bytes)) as pil_img:
                            w, h = pil_img.size
                    except Exception:
                        pix = fitz.Pixmap(img_bytes)
                        w, h = pix.width, pix.height
                        
                    # إنشاء صفحة في الـ PDF وحقن بيانات الصورة الأصلية داخلها
                    page = doc.new_page(width=w, height=h)
                    page.insert_image(page.rect, stream=img_bytes)
                    
                doc.save(out_name)
                doc.close()

            log_message(self.log_area, f"✓ Conversion Complete: {os.path.basename(out_name)}")
            self.root.after(0, self.refresh_pdf_lists)

        except Exception as e:
            log_message(self.log_area, f"ERROR during conversion: {str(e)}")

if __name__ == "__main__":
    root = tk.Tk()
    app = MangaApp(root)
    root.mainloop()