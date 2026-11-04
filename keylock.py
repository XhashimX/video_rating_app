import tkinter as tk
import keyboard

class KeyboardLockerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("مغلق لوحة المفاتيح للتنظيف")
        self.root.geometry("400x220")
        self.root.resizable(False, False)
        self.root.configure(bg="#1a1b1e")
        
        self.is_locked = False
        self.hook_id = None

        self.label = tk.Label(
            root, 
            text="اضغط على الزر أدناه لقفل الكيبورد مؤقتاً\n(الماوس سيبقى يعمل لإلغاء القفل لاحقاً)", 
            font=("Arial", 12), 
            fg="#E0E1E2", 
            bg="#1a1b1e",
            pady=20
        )
        self.label.pack()

        self.btn = tk.Button(
            root, 
            text="🔒 قفل لوحة المفاتيح الآن", 
            font=("Arial", 12, "bold"), 
            bg="#e06c75", 
            fg="white", 
            activebackground="#be5a62",
            activeforeground="white",
            command=self.toggle_lock, 
            padx=15, 
            pady=8,
            bd=0,
            cursor="hand2"
        )
        self.btn.pack()

    def toggle_lock(self):
        if not self.is_locked:
            self.lock_keyboard()
        else:
            self.unlock_keyboard()

    def lock_keyboard(self):
        self.is_locked = True
        self.btn.config(text="🔓 إلغاء القفل (اضغط بالماوس)", bg="#98C379")
        self.label.config(text="⚠️ الكيبورد مقفلة الآن! ⚠️\nيمكنك مسح وتنظيف اللوحة بأمان تام.")
        
        self.hook_id = keyboard.hook(lambda e: None, suppress=True)
        
    def unlock_keyboard(self):
        self.is_locked = False
        if self.hook_id is not None:
            keyboard.unhook(self.hook_id)
            self.hook_id = None
        self.btn.config(text="🔒 قفل لوحة المفاتيح الآن", bg="#e06c75")
        self.label.config(text="تم إلغاء القفل بنجاح.\nلوحة المفاتيح تعمل الآن بشكل طبيعي.")

if __name__ == "__main__":
    root = tk.Tk()
    app = KeyboardLockerApp(root)
    root.mainloop()