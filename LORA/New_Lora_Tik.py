from PIL import Image

# مسارات الصور
image1_path = r"C:\Users\Stark\Pictures\Screenshots\ddd.png"
image2_path = r"C:\Users\Stark\Pictures\Screenshots\dd.png"
output_pdf_path = r"C:\Users\Stark\Pictures\Screenshots\output.pdf"

# فتح الصور وتحويلها إلى صيغة RGB (مطلوب للـ PDF)
img1 = Image.open(image1_path).convert('RGB')
img2 = Image.open(image2_path).convert('RGB')

# حفظ الصور في ملف PDF واحد
img1.save(output_pdf_path, save_all=True, append_images=[img2])