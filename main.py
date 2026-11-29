from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
import os, shutil, sqlite3, time, hashlib

HOME = "/storage/emulated/0"
if not os.path.exists(HOME):
    HOME = os.getcwd()
SCAN_FOLDER = os.path.join(HOME, "Download")
QUARANTINE = os.path.join(HOME, "Download", "QUARANTINE")
DB_FILE = os.path.join(HOME, "Download", "antivirus_database.db")
os.makedirs(QUARANTINE, exist_ok=True)

BAD = {b"keylogger":"Keylogger", b"rm -rf":"Deletes files", b"ransom":"Ransomware", b"READ_SMS":"Reads SMS", b"send_sms":"Sends SMS"}

def get_db():
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    cur.execute('CREATE TABLE IF NOT EXISTS affected_apps (id INTEGER PRIMARY KEY, app_name TEXT, reason TEXT, date TEXT, status TEXT)')
    cur.execute('CREATE TABLE IF NOT EXISTS errors (id INTEGER PRIMARY KEY, error_type TEXT, file TEXT, detail TEXT, date TEXT, fixed TEXT)')
    conn.commit()
    return conn, cur

class AntivirusApp(App):
    def build(self):
        main = BoxLayout(orientation='vertical', padding=15, spacing=10)
        self.title_label = Label(text="🛡️ MY ANTIVIRUS\n+ 🩺 DOCTOR", font_size=26, size_hint_y=0.2)
        main.add_widget(self.title_label)

        scroll = ScrollView()
        self.label = Label(text="Welcome!\nPress SCAN to start\n\nYour phone will be checked for:\n- Viruses\n- Broken files\n- Empty files\n- Duplicates", font_size=16, size_hint_y=None, height=400)
        self.label.bind(texture_size=self.label.setter('size'))
        scroll.add_widget(self.label)
        main.add_widget(scroll)

        # Buttons
        btn1 = Button(text="🔍 SCAN VIRUS & QUARANTINE", background_color=(0,0.7,0,1), size_hint_y=0.15)
        btn1.bind(on_press=self.scan)
        main.add_widget(btn1)

        btn2 = Button(text="🩺 DEBUG ERRORS", background_color=(0,0.5,1,1), size_hint_y=0.15)
        btn2.bind(on_press=self.debug)
        main.add_widget(btn2)

        btn3 = Button(text="🔧 FIX ERRORS", background_color=(1,0.6,0,1), size_hint_y=0.15)
        btn3.bind(on_press=self.fix)
        main.add_widget(btn3)

        btn4 = Button(text="📊 SHOW DATABASE", size_hint_y=0.15)
        btn4.bind(on_press=self.show_db)
        main.add_widget(btn4)

        btn5 = Button(text="🗑️ DELETE QUARANTINE FOREVER", background_color=(0.9,0,0,1), size_hint_y=0.15)
        btn5.bind(on_press=self.delete_all)
        main.add_widget(btn5)

        return main

    def scan(self, instance):
        conn, cur = get_db()
        scanned = threats = 0
        for root, dirs, files in os.walk(SCAN_FOLDER):
            if "QUARANTINE" in root: continue
            for name in files:
                scanned += 1
                path = os.path.join(root, name)
                reason = ""
                if name.endswith(".apk"):
                    reason = "APK - suspected app"
                    try:
                        with open(path, "rb") as f:
                            data = f.read(500000)
                            for w, why in BAD.items():
                                if w in data: reason = why
                    except: pass
                else:
                    try:
                        if 0 < os.path.getsize(path) < 1000000:
                            with open(path, "rb") as f:
                                data = f.read()
                                for w, why in BAD.items():
                                    if w in data: reason = why
                    except: pass
                if reason:
                    threats += 1
                    try:
                        shutil.move(path, os.path.join(QUARANTINE, name))
                        status = "QUARANTINED"
                    except Exception as e: status = str(e)
                    cur.execute("INSERT INTO affected_apps VALUES (NULL,?,?,?,?)", (name, reason, time.strftime("%H:%M"), status))
        conn.commit(); conn.close()
        self.label.text = f"✅ SCAN DONE!\n\nScanned: {scanned} files\nThreats: {threats}\n\nBad apps moved to:\nDownload/QUARANTINE"

    def debug(self, instance):
        conn, cur = get_db()
        txt = "🩺 DEBUG REPORT:\n\n"
        errors = 0
        try:
            total, used, free = shutil.disk_usage(HOME)
            free_gb = free // (1024**3)
            txt += f"💾 Free Storage: {free_gb} GB\n"
            if free_gb < 1:
                txt += "⚠️ Storage almost FULL!\n"; errors += 1
                cur.execute("INSERT INTO errors VALUES (NULL,?,?,?, ?,?)", ("STORAGE FULL","Phone",f"{free_gb}GB free", time.strftime("%H:%M"), "NO"))
            else: txt += "✅ Storage OK\n"
        except: txt += "⚠️ Cannot check storage\n"
        seen = {}
        for root, dirs, files in os.walk(SCAN_FOLDER):
            if "QUARANTINE" in root: continue
            for name in files:
                path = os.path.join(root, name)
                try:
                    size = os.path.getsize(path)
                    if size == 0:
                        txt += f"⚠️ Empty file: {name}\n"; errors += 1
                        cur.execute("INSERT INTO errors VALUES (NULL,?,?,?, ?,?)", ("EMPTY FILE", name, "0 bytes", time.strftime("%H:%M"), "NO"))
                    if 0 < size < 5000000:
                        with open(path, "rb") as f:
                            h = hashlib.md5(f.read()).hexdigest()
                            if h in seen:
                                txt += f"⚠️ Duplicate: {name}\n"; errors += 1
                            else: seen[h] = name
                except Exception as e:
                    txt += f"⚠️ Cannot read {name}\n"; errors += 1
        conn.commit(); conn.close()
        txt += f"\nTotal Errors: {errors}"
        if errors == 0: txt += "\n🎉 Phone is HEALTHY!"
        self.label.text = txt

    def fix(self, instance):
        deleted = 0
        for root, dirs, files in os.walk(SCAN_FOLDER):
            if "QUARANTINE" in root: continue
            for name in files:
                path = os.path.join(root, name)
                try:
                    if os.path.getsize(path) == 0:
                        os.remove(path); deleted += 1
                except: pass
        self.label.text = f"🔧 FIX DONE!\n\nDeleted {deleted} empty broken files!\nPhone is cleaner now!"

    def show_db(self, instance):
        if not os.path.exists(DB_FILE):
            self.label.text = "No data yet.\nScan first!"; return
        conn, cur = get_db()
        cur.execute("SELECT app_name, reason FROM affected_apps ORDER BY id DESC LIMIT 10")
        rows = cur.fetchall()
        cur.execute("SELECT error_type, file FROM errors ORDER BY id DESC LIMIT 10")
        errs = cur.fetchall()
        conn.close()
        txt = "📊 AFFECTED APPS:\n"
        if not rows: txt += "Clean! 🎉\n"
        for r in rows: txt += f"- {r[0]}: {r[1]}\n"
        txt += "\n🐛 ERRORS:\n"
        if not errs: txt += "No errors!\n"
        for e in errs: txt += f"- {e[0]}: {e[1]}\n"
        self.label.text = txt

    def delete_all(self, instance):
        for f in os.listdir(QUARANTINE):
            try: os.remove(os.path.join(QUARANTINE, f))
            except: pass
        self.label.text = "🗑️ Quarantine emptied!\nAll viruses deleted forever!"

AntivirusApp().run()
