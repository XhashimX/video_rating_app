import json
import os

def clean_chat_file(file_path):
    base_name, ext = os.path.splitext(file_path)
    output_path = f"{base_name}_corrected.txt"

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        print("خطأ: لم يتم العثور على الملف. تأكد من صحة المسار.")
        return
    except json.JSONDecodeError:
        print("خطأ: الملف ليس بصيغة JSON صحيحة.")
        return

    messages = []
    if isinstance(data, list):
        messages = data
    elif isinstance(data, dict):
        if "chunkedPrompt" in data and "chunks" in data["chunkedPrompt"]:
            messages = data["chunkedPrompt"]["chunks"]
        elif "messages" in data:
            messages = data["messages"]
        else:
            print("خطأ: لم يتم العثور على الرسائل داخل الملف. قد تكون هيكلة الملف مختلفة.")
            return

    with open(output_path, 'w', encoding='utf-8') as out_f:
        for msg in messages:
            if msg.get('isThought', False) == True:
                continue
            
            role = msg.get('role', '').upper()
            if not role:
                continue
            
            if role == 'MODEL':
                role_header = "### **MODEL**"
            else:
                role_header = "### **USER**"
            
            text = msg.get('text', '')
            
            if not text and 'parts' in msg:
                parts_text = []
                for part in msg['parts']:
                    if not part.get('thought', False):
                        parts_text.append(part.get('text', ''))
                text = "".join(parts_text)
            
            text = text.strip()
            
            if text:
                out_f.write(f"{role_header}\n\n{text}\n\n---\n\n")
                
    print(f"تمت العملية بنجاح! تم حفظ الملف المصحح في:\n{output_path}")

if __name__ == "__main__":
    user_input_path = input("الرجاء إدخال مسار الملف هنا: ").strip()
    
    if user_input_path.startswith('"') and user_input_path.endswith('"'):
        user_input_path = user_input_path[1:-1]
    elif user_input_path.startswith("'") and user_input_path.endswith("'"):
        user_input_path = user_input_path[1:-1]
        
    if os.path.exists(user_input_path):
        clean_chat_file(user_input_path)
    else:
        print("خطأ: المسار الذي أدخلته غير موجود. تأكد من صحة المسار وحاول مجدداً.")
        
    input("اضغط على Enter للخروج...")