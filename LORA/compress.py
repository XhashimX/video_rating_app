import os
from pathlib import Path
from PIL import Image

def compress_images_smart(input_folder):
    input_path = Path(input_folder)
    output_path = input_path / "compressed_webp_smaller"
    
    output_path.mkdir(parents=True, exist_ok=True)
    
    supported_extensions = {'.png', '.jpg', '.jpeg', '.bmp', '.tiff'}
    
    for file_path in input_path.iterdir():
        if file_path.is_file() and file_path.suffix.lower() in supported_extensions:
            try:
                img = Image.open(file_path)
                
                if img.mode in ("RGBA", "P"):
                    img = img.convert("RGBA")
                else:
                    img = img.convert("RGB")
                    
                output_file_name = file_path.stem + ".webp"
                output_file_path = output_path / output_file_name
                
                if file_path.suffix.lower() in {'.jpg', '.jpeg'}:
                    img.save(output_file_path, format="WEBP", quality=60, method=6)
                else:
                    img.save(output_file_path, format="WEBP", quality=60, method=6, lossless=False)
                    
            except Exception:
                pass

if __name__ == "__main__":
    folder_path = r"C:\Users\Stark\Download\myhome\video_rating_app\LORA\mine\New folder"
    compress_images_smart(folder_path)