import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
import datetime
import os, sys, shutil

def get_db_path():
    """Return a writable DB path. When running as a frozen exe, copy bundled DB to %APPDATA% on first run
    and use that path so the application can write to the database. When running as a script, use the
    DB file next to the script."""
    try:
        # If frozen (PyInstaller onefile/onedir)
        if getattr(sys, 'frozen', False):
            appdata = os.getenv('APPDATA') or os.path.expanduser('~')
            user_dir = os.path.join(appdata, 'InventoryApp')
            os.makedirs(user_dir, exist_ok=True)
            user_db = os.path.join(user_dir, 'inventory_gui.db')
            # Bundled DB location inside the executable bundle
            bundled_db = os.path.join(getattr(sys, '_MEIPASS', os.path.dirname(sys.executable)), 'inventory_gui.db')
            # If user DB does not exist, try to copy the bundled DB (if provided at build time)
            if not os.path.exists(user_db):
                try:
                    if os.path.exists(bundled_db):
                        shutil.copy2(bundled_db, user_db)
                except Exception:
                    # best-effort copy; if it fails we fall back to user_db which will be created by init_db()
                    pass
            return user_db
    except Exception:
        pass
    # default: DB next to script
    return os.path.join(os.path.dirname(__file__), 'inventory_gui.db')

DB_PATH = get_db_path()

# --- 1. ส่วนจัดการฐานข้อมูล (Database) ---
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # สร้างตารางสินค้า
    c.execute('''CREATE TABLE IF NOT EXISTS products
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT NOT NULL,
                  description TEXT,
                  quantity INTEGER DEFAULT 0,
                  total_sales INTEGER DEFAULT 0,
                  display_qty INTEGER DEFAULT 0,
                  unit TEXT,
                  min_stock INTEGER DEFAULT 5,
                  image_url TEXT)''')
    
    # สร้างตารางประวัติ (Transaction)
    c.execute('''CREATE TABLE IF NOT EXISTS transactions
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  product_id INTEGER,
                  type TEXT, 
                  quantity INTEGER,
                  date TIMESTAMP,
                  user TEXT,
                  remark TEXT)''')
                  
    # สร้างตารางซ่อม
    c.execute('''CREATE TABLE IF NOT EXISTS repairs
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  product_name TEXT,
                  serial_number TEXT,
                  issue_desc TEXT,
                  status TEXT, 
                  customer_name TEXT,
                  date_received TIMESTAMP,
                  cost REAL DEFAULT 0.0)''')
    
    # ตรวจสอบและเพิ่มคอลัมน์ใหม่ (กรณีใช้ไฟล์ DB เดิม)
    try:
        c.execute("SELECT total_sales FROM products LIMIT 1")
    except sqlite3.OperationalError:
        c.execute("ALTER TABLE products ADD COLUMN total_sales INTEGER DEFAULT 0")
        
    try:
        c.execute("SELECT display_qty FROM products LIMIT 1")
    except sqlite3.OperationalError:
        c.execute("ALTER TABLE products ADD COLUMN display_qty INTEGER DEFAULT 0")

    conn.commit()
    conn.close()

init_db()

# --- 2. โปรแกรมหลัก ---
class InventoryApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ระบบจัดการสต๊อก (History & User Log)")
        self.geometry("1200x800")
        
        # ตั้งฟอนต์ให้ดูง่าย
        self.option_add("*Font", "Tahoma 10")
        
        self.current_user = None
        self.user_role = None
        
        self.container = tk.Frame(self)
        self.container.pack(fill="both", expand=True)
        
        self.show_login_frame()

    def clear_frame(self):
        for widget in self.container.winfo_children():
            widget.destroy()

    # --- หน้า Login ---
    def show_login_frame(self):
        self.clear_frame()
        frame = tk.Frame(self.container)
        frame.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(frame, text="📦 ระบบสต๊อกสินค้า", font=("Tahoma", 24, "bold")).pack(pady=20)
        
        # ปุ่มจำลอง Login
        tk.Button(frame, text="🔵 เข้าใช้งาน (Admin)", bg="#1565C0", fg="white", font=("Tahoma", 12), width=25,
                  command=lambda: self.login("Admin", "Administrator")).pack(pady=5)
        
        tk.Button(frame, text="⚪ เข้าใช้งาน (พนักงาน 1)", bg="#EEEEEE", fg="#333", font=("Tahoma", 12), width=25,
                  command=lambda: self.login("Staff01", "Staff")).pack(pady=5)

    def login(self, username, role):
        self.current_user = username
        self.user_role = role
        self.show_main_interface()

    def logout(self):
        self.current_user = None
        self.user_role = None
        self.show_login_frame()

    # --- หน้าจอหลัก (Main Tabs) ---
    def show_main_interface(self):
        self.clear_frame()
        
        # Header
        header = tk.Frame(self.container, bg="#2196F3", height=50)
        header.pack(fill="x")
        tk.Label(header, text=f"👤 ผู้ใช้งาน: {self.current_user} ({self.user_role})", bg="#2196F3", fg="white", font=("Tahoma", 11, "bold")).pack(side="left", padx=15, pady=10)
        tk.Button(header, text="ออกจากระบบ", command=self.logout, bg="#D32F2F", fg="white", bd=0).pack(side="right", padx=15, pady=10)

        # สร้าง Tabs
        notebook = ttk.Notebook(self.container)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)
        
        self.tab_dashboard = tk.Frame(notebook)
        self.tab_inventory = tk.Frame(notebook)
        self.tab_inout = tk.Frame(notebook)
        self.tab_history = tk.Frame(notebook) # <--- แท็บใหม่
        self.tab_repair = tk.Frame(notebook)
        
        notebook.add(self.tab_dashboard, text=" 📊 แดชบอร์ด ")
        notebook.add(self.tab_inventory, text=" 📦 ตารางสินค้า ")
        notebook.add(self.tab_inout, text=" 🔄 รับเข้า/จ่ายออก ")
        notebook.add(self.tab_history, text=" 📜 ประวัติการกรอก ")
        notebook.add(self.tab_repair, text=" 🛠️ งานซ่อม ")

        self.create_dashboard_ui()
        self.create_inventory_ui()
        self.create_inout_ui()
        self.create_history_ui()
        self.create_repair_ui()

    # --- Tab 1: Dashboard ---
    def create_dashboard_ui(self):
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        # เก็บค่าพื้นฐาน
        c.execute("SELECT COUNT(*), SUM(quantity), SUM(total_sales), SUM(quantity) + SUM(total_sales) + SUM(display_qty) FROM products")
        total_items, current_stock, total_sales, total_overall = c.fetchone()
        total_items = total_items or 0
        current_stock = current_stock or 0
        total_sales = total_sales or 0
        total_overall = total_overall or 0
        # ยอดเข้า (จากตาราง transactions ที่ type = 'IN')
        c.execute("SELECT SUM(quantity) FROM transactions WHERE type='IN'")
        total_in = c.fetchone()[0] or 0
        # ตัวโชว์ (รวม display_qty)
        c.execute("SELECT SUM(display_qty) FROM products")
        total_display = c.fetchone()[0] or 0
        # จำนวนฝากขาย และ ส่งซ่อม จากตาราง repairs
        c.execute("SELECT COUNT(*) FROM repairs WHERE status=?", ("ฝากขาย",))
        consign_count = c.fetchone()[0] or 0
        c.execute("SELECT COUNT(*) FROM repairs WHERE status=?", ("ส่งซ่อม",))
        sent_repair_count = c.fetchone()[0] or 0
        conn.close()

        frame = tk.Frame(self.tab_dashboard, padx=20, pady=20)
        frame.pack(fill="both", expand=True)
        
        tk.Label(frame, text="ภาพรวม (Overview)", font=("Tahoma", 18, "bold")).pack(anchor="w", pady=(0,20))
        
        stats = tk.Frame(frame)
        stats.pack(fill="x")
        # ให้ตารางขยายได้เท่าๆ กัน
        for i in range(4):
            stats.grid_columnconfigure(i, weight=1)

        def card(parent, title, val, color, r, c):
            f = tk.Frame(parent, bg=color, padx=12, pady=12)
            f.grid(row=r, column=c, padx=8, pady=8, sticky='nsew')
            tk.Label(f, text=title, bg=color, fg="white").pack(anchor="w")
            tk.Label(f, text=str(val), bg=color, fg="white", font=("Tahoma", 18, "bold")).pack(anchor="e")

        # เตรียมข้อมูลตามลำดับที่ต้องการ (2 แถว x 4 คอลัมน์)
        metrics = [
            ("ยอดเข้า", total_in, "#1976D2"),
            ("คงเหลือในคลัง", current_stock, "#0288D1"),
            ("ขายแล้ว", total_sales, "#388E3C"),
            ("ยอดรวมทั้งหมด", total_overall, "#455A64"),
            ("รายการสินค้า", total_items, "#616161"),
            ("ตัวโชว์", total_display, "#7B1FA2"),
            ("ฝากขาย", consign_count, "#F57C00"),
            ("ส่งซ่อม", sent_repair_count, "#D32F2F"),
        ]

        for idx, (title, val, color) in enumerate(metrics):
            r = idx // 4
            ccol = idx % 4
            card(stats, title, val, color, r, ccol)

        tk.Button(frame, text="🔄 รีเฟรชข้อมูล", command=self.show_main_interface).pack(pady=20, fill="x")

    # --- Tab 2: Inventory ---
    def create_inventory_ui(self):
        # ล้างหน้าเก่าก่อนเสมอ
        for w in self.tab_inventory.winfo_children(): w.destroy()
        
        top = tk.Frame(self.tab_inventory, pady=10)
        top.pack(fill="x", padx=10)
        
        tk.Button(top, text="➕ เพิ่มสินค้า", command=self.popup_add, bg="#4CAF50", fg="white").pack(side="left")
        tk.Button(top, text="✏️ แก้ไขสินค้า", command=self.popup_edit_product).pack(side="left", padx=5)
        tk.Button(top, text="✨ แก้ไขตัวโชว์", command=self.popup_edit_display).pack(side="left", padx=5)
        tk.Button(top, text="🔄 รีเฟรช", command=self.create_inventory_ui).pack(side="left", padx=5)

        # เอาคอลัมน์หน่วยออก (ไม่แสดงหน่วย)
        cols = ("id", "name", "desc", "stock", "sales", "display", "total")
        tree = ttk.Treeview(self.tab_inventory, columns=cols, show="headings", height=20)
        
        headers = ["ID", "ชื่อสินค้า", "รายละเอียด", "คงเหลือ", "ยอดขาย", "ตัวโชว์", "รวมทั้งหมด"]
        widths = [40, 150, 150, 80, 80, 80, 100]
        
        for i, col in enumerate(cols):
            tree.heading(col, text=headers[i])
            tree.column(col, width=widths[i], anchor="center" if i > 2 else "w")
            
        tree.pack(fill="both", expand=True, padx=10)
        self.tree_inv = tree
        
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        # เลือกข้อมูลโดยไม่เอา column unit
        c.execute("SELECT id, name, description, quantity, total_sales, display_qty FROM products")
        for row in c.fetchall():
            total = (row[3] or 0) + (row[4] or 0) + (row[5] or 0) # Stock + Sales + Display
            tree.insert("", "end", values=(*row, total))
        conn.close()

    def popup_add(self):
        pop = tk.Toplevel(self); pop.title("เพิ่มสินค้า")
        # เอา field หน่วยออก
        fields = ["ชื่อสินค้า", "รายละเอียด", "สต๊อกเริ่มต้น", "จำนวนตัวโชว์"]
        ents = {}
        for f in fields:
            tk.Label(pop, text=f).pack(anchor='w', padx=10, pady=(8,0))
            e = tk.Entry(pop, width=40); e.pack(padx=10, pady=(0,4), fill='x')
            if f in ["สต๊อกเริ่มต้น", "จำนวนตัวโชว์"]: e.insert(0, "0")
            ents[f] = e
            
        def save():
            try:
                qty = int(ents["สต๊อกเริ่มต้น"].get())
                disp = int(ents["จำนวนตัวโชว์"].get())
            except:
                return messagebox.showerror("Error", "สต๊อกและจำนวนตัวโชว์ต้องเป็นตัวเลข")
            if qty < 0:
                return messagebox.showerror("Error", "สต๊อกต้องไม่เป็นค่าลบ")
            # ปรับให้ตัวโชว์ใส่ได้แค่ 0 หรือ 1
            if disp not in (0, 1):
                return messagebox.showerror("Error", "จำนวนตัวโชว์ต้องใส่ได้แค่ 0 หรือ 1 เท่านั้น")

            conn = sqlite3.connect(DB_PATH); c = conn.cursor()
            # บันทึกโดยไม่ใส่คอลัมน์ unit
            c.execute("INSERT INTO products (name, description, quantity, display_qty, total_sales) VALUES (?,?,?,?,0)",
                      (ents["ชื่อสินค้า"].get(), ents["รายละเอียด"].get(), qty, disp))
            conn.commit(); conn.close(); pop.destroy(); self.create_inventory_ui()
            
        tk.Button(pop, text="บันทึก", command=save, bg="green", fg="white").pack(pady=10)

    def popup_edit_product(self):
        sel = getattr(self, 'tree_inv', None)
        if not sel: return
        selection = self.tree_inv.selection()
        if not selection: return
        pid = self.tree_inv.item(selection[0])['values'][0]
        conn = sqlite3.connect(DB_PATH); c = conn.cursor()
        c.execute("SELECT name, description, quantity, display_qty FROM products WHERE id=?", (pid,))
        row = c.fetchone(); conn.close()
        if not row: return

        pop = tk.Toplevel(self); pop.title("แก้ไขสินค้า")
        fields = [("ชื่อสินค้า", row[0]), ("รายละเอียด", row[1]), ("สต๊อก", str(row[2] or 0)), ("จำนวนตัวโชว์", str(row[3] or 0))]
        ents = {}
        for label, val in fields:
            tk.Label(pop, text=label).pack(anchor='w', padx=10, pady=(8,0))
            e = tk.Entry(pop, width=40); e.pack(padx=10, pady=(0,4), fill='x')
            e.insert(0, val or "")
            ents[label] = e

        def save():
            try:
                q = int(ents["สต๊อก"].get())
                d = int(ents["จำนวนตัวโชว์"].get())
            except:
                return messagebox.showerror("Error", "จำนวนต้องเป็นตัวเลข")
            if q < 0:
                return messagebox.showerror("Error", "สต๊อกต้องไม่เป็นค่าลบ")
            # ปรับให้ตัวโชว์เป็น 0 หรือ 1 เท่านั้น
            if d not in (0, 1):
                return messagebox.showerror("Error", "จำนวนตัวโชว์ต้องเป็น 0 หรือ 1 เท่านั้น")
            conn = sqlite3.connect(DB_PATH); c = conn.cursor()
            c.execute("UPDATE products SET name=?, description=?, quantity=?, display_qty=? WHERE id=?",
                      (ents["ชื่อสินค้า"].get(), ents["รายละเอียด"].get(), q, d, pid))
            conn.commit(); conn.close(); pop.destroy(); self.create_inventory_ui()

        tk.Button(pop, text="บันทึก", command=save, bg="#FF9800", fg="white").pack(pady=10)

    def popup_edit_display(self):
        sel = self.tree_inv.selection()
        if not sel: return
        pid = self.tree_inv.item(sel[0])['values'][0]
        val = simpledialog.askinteger("แก้ไข", "จำนวนตัวโชว์ใหม่ (0 หรือ 1):")
        if val is not None:
            if val not in (0, 1):
                return messagebox.showerror("Error", "จำนวนตัวโชว์ต้องเป็น 0 หรือ 1 เท่านั้น")
            conn = sqlite3.connect(DB_PATH); c = conn.cursor()
            c.execute("UPDATE products SET display_qty=? WHERE id=?", (val, pid))
            conn.commit(); conn.close(); self.create_inventory_ui()

    # --- Tab 3: In/Out (ส่วนที่เคยมีปัญหา) ---
    def create_inout_ui(self):
        # 1. ล้างหน้าจอให้เกลี้ยงก่อนสร้างใหม่ (แก้ปัญหาซ้อนทับ)
        for w in self.tab_inout.winfo_children(): w.destroy()

        frame = tk.Frame(self.tab_inout, padx=20, pady=20)
        frame.pack(fill="both", expand=True)

        tk.Label(frame, text="ทำรายการ รับเข้า / จ่ายออก", font=("Tahoma", 16, "bold")).pack(anchor="w")
        
        form = tk.LabelFrame(frame, text="ข้อมูลรายการ", padx=20, pady=20)
        form.pack(fill="x", pady=10)
        
        # ดึงสินค้าใส่ Dropdown
        conn = sqlite3.connect(DB_PATH); c = conn.cursor()
        c.execute("SELECT id, name, quantity FROM products")
        prods = [f"{p[0]}: {p[1]} (คงเหลือ: {p[2]})" for p in c.fetchall()]
        conn.close()
        
        tk.Label(form, text="เลือกสินค้า:").grid(row=0, column=0, sticky="e", pady=5)
        combo = ttk.Combobox(form, values=prods, width=40, state="readonly")
        combo.grid(row=0, column=1, sticky="w")
        if prods: combo.current(0)
        
        tk.Label(form, text="ประเภท:").grid(row=1, column=0, sticky="e", pady=5)
        v_type = tk.StringVar(value="IN")
        rb_frame = tk.Frame(form)
        rb_frame.grid(row=1, column=1, sticky="w")
        tk.Radiobutton(rb_frame, text="📥 รับเข้า", variable=v_type, value="IN").pack(side="left")
        tk.Radiobutton(rb_frame, text="📤 จ่ายออก", variable=v_type, value="OUT").pack(side="left", padx=8)
        tk.Radiobutton(rb_frame, text="🧾 ฝากขาย", variable=v_type, value="CONSIGN").pack(side="left", padx=8)
        
        tk.Label(form, text="จำนวน:").grid(row=2, column=0, sticky="e", pady=5)
        e_qty = tk.Entry(form); e_qty.grid(row=2, column=1, sticky="w")
        
        tk.Label(form, text="หมายเหตุ:").grid(row=3, column=0, sticky="e", pady=5)
        e_rem = tk.Entry(form, width=40); e_rem.grid(row=3, column=1, sticky="w")
        
        # ปุ่มรีเซ็ตเพื่อเคลียร์ฟอร์มและรีโหลดรายการสินค้า
        def reset_inout():
            conn = sqlite3.connect(DB_PATH); c = conn.cursor()
            c.execute("SELECT id, name, quantity FROM products")
            new_prods = [f"{p[0]}: {p[1]} (คงเหลือ: {p[2]})" for p in c.fetchall()]
            conn.close()
            combo['values'] = new_prods
            if new_prods:
                combo.current(0)
            # เคลียร์ช่องจำนวนและหมายเหตุ
            e_qty.delete(0, 'end')
            e_rem.delete(0, 'end')

        def submit():
            if not combo.get(): return
            try:
                pid = int(combo.get().split(":")[0])
                qty = int(e_qty.get())
                if qty <= 0: raise ValueError
            except:
                return messagebox.showerror("Error", "จำนวนต้องเป็นตัวเลขมากกว่า 0")

            typ = v_type.get()
            conn = sqlite3.connect(DB_PATH); c = conn.cursor()
            c.execute("SELECT quantity, total_sales FROM products WHERE id=?", (pid,))
            row = c.fetchone()
            if not row:
                conn.close()
                return messagebox.showerror("Error", "ไม่พบสินค้านี้")
            cur_qty, cur_sales = row
            
            # ตรวจสอบสต๊อกสำหรับ OUT และ CONSIGN
            if typ in ("OUT", "CONSIGN") and qty > cur_qty:
                conn.close()
                return messagebox.showerror("Error", "สินค้าไม่พอจ่าย!")

            # คำนวณค่าใหม่ตามประเภท
            if typ == "IN":
                new_qty = cur_qty + qty
                new_sales = cur_sales
            elif typ == "OUT":
                new_qty = cur_qty - qty
                new_sales = cur_sales + qty
            elif typ == "CONSIGN":
                # ฝากขาย: ลดสต๊อกแต่ไม่เพิ่มยอดขาย
                new_qty = cur_qty - qty
                new_sales = cur_sales
            else:
                conn.close()
                return messagebox.showerror("Error", "ประเภทไม่ถูกต้อง")

            # อัปเดตสินค้า
            c.execute("UPDATE products SET quantity=?, total_sales=? WHERE id=?", (new_qty, new_sales, pid))
            # บันทึกประวัติ (เก็บ type เป็น 'IN','OUT' หรือ 'CONSIGN')
            c.execute("INSERT INTO transactions (product_id, type, quantity, date, user, remark) VALUES (?,?,?,?,?,?)",
                      (pid, typ, qty, datetime.datetime.now(), self.current_user, e_rem.get()))
            conn.commit(); conn.close()
            
            # แจ้งผลและรีเฟรช
            if typ == "CONSIGN":
                messagebox.showinfo("สำเร็จ", f"บันทึกการฝากขาย ({qty} ชิ้น) เรียบร้อย")
            else:
                messagebox.showinfo("สำเร็จ", "บันทึกเรียบร้อย")

            self.create_inout_ui()
            self.create_history_ui()

        # วางปุ่ม รีเซ็ต และ บันทึก
        tk.Button(form, text="🔁 รีเซ็ต", command=reset_inout).grid(row=4, column=0, pady=20, sticky="e")
        tk.Button(form, text="✅ บันทึกรายการ", command=submit, bg="#1976D2", fg="white", width=20).grid(row=4, column=1, pady=20, sticky="w")

    # --- Tab 4: History (หน้าประวัติ) ---
    def create_history_ui(self):
        for w in self.tab_history.winfo_children(): w.destroy()
        
        frame = tk.Frame(self.tab_history, padx=10, pady=10)
        frame.pack(fill="both", expand=True)
        
        tk.Button(frame, text="🔄 รีเฟรชประวัติ", command=self.create_history_ui).pack(anchor="e", pady=5)
        
        cols = ("date", "user", "type", "prod", "qty", "rem")
        tree = ttk.Treeview(frame, columns=cols, show="headings")
        
        tree.heading("date", text="วัน/เวลา")
        tree.heading("user", text="ผู้ทำรายการ")
        tree.heading("type", text="ประเภท")
        tree.heading("prod", text="สินค้า")
        tree.heading("qty", text="จำนวน")
        tree.heading("rem", text="หมายเหตุ")
        
        tree.column("date", width=120)
        tree.column("type", width=80, anchor="center")
        tree.column("qty", width=80, anchor="center")
        
        tree.pack(fill="both", expand=True)
        
        conn = sqlite3.connect(DB_PATH); c = conn.cursor()
        c.execute("""SELECT t.date, t.user, t.type, p.name, t.quantity, t.remark 
                     FROM transactions t JOIN products p ON t.product_id = p.id 
                     ORDER BY t.date DESC""")
        for row in c.fetchall():
            # แปลงวันที่ให้สวยงาม
            dt = str(row[0])[:16] # เอาแค่วันที่กับเวลา ถึงนาที
            tree.insert("", "end", values=(dt, row[1], row[2], row[3], row[4], row[5]))
        conn.close()

    # --- Tab 5: Repair ---
    def create_repair_ui(self):
        for w in self.tab_repair.winfo_children(): w.destroy()
        
        top = tk.Frame(self.tab_repair, pady=10); top.pack(fill="x", padx=10)
        tk.Button(top, text="📝 เปิดใบงาน", command=self.popup_repair).pack(side="left")
        tk.Button(top, text="🔄 รีเฟรช", command=self.create_repair_ui).pack(side="left", padx=10)
        
        # เพิ่มคอลัมน์ S/N และ อาการ
        tree = ttk.Treeview(self.tab_repair, columns=("id","prod","sn","issue","stat","cust"), show="headings")
        tree.heading("id", text="Job ID"); tree.column("id", width=50)
        tree.heading("prod", text="สินค้า")
        tree.heading("sn", text="S/N")
        tree.heading("issue", text="อาการ")
        tree.heading("stat", text="สถานะ")
        tree.heading("cust", text="ลูกค้า")
        tree.pack(fill="both", expand=True, padx=10)
        tree.bind("<Double-1>", self.update_repair)
        self.tree_rep = tree
        
        conn = sqlite3.connect(DB_PATH); c = conn.cursor()
        # ดึงข้อมูลรวม S/N และอาการ
        c.execute("SELECT id, product_name, serial_number, issue_desc, status, customer_name FROM repairs ORDER BY id DESC")
        for r in c.fetchall(): tree.insert("", "end", values=r)
        conn.close()

    def popup_repair(self):
        pop = tk.Toplevel(self); pop.title("ใบซ่อม")
        # ดึงรายชื่อสินค้ามาจากฐานข้อมูลเป็น combobox
        conn = sqlite3.connect(DB_PATH); c = conn.cursor()
        c.execute("SELECT id, name, quantity FROM products")
        rows = c.fetchall()
        conn.close()
        prod_vals = [f"{r[0]}: {r[1]}" for r in rows]

        tk.Label(pop, text="สินค้า").pack(anchor='w', padx=10, pady=(8,0))
        prod_combo = ttk.Combobox(pop, values=prod_vals, width=40, state='readonly')
        prod_combo.pack(padx=10, pady=(0,4), fill='x')
        if prod_vals: prod_combo.current(0)

        lbl_stock = tk.Label(pop, text="คงเหลือ: -")
        lbl_stock.pack(anchor='w', padx=10)

        def update_stock(event=None):
            if not prod_combo.get():
                lbl_stock.config(text="คงเหลือ: -")
                return
            try:
                pid = int(prod_combo.get().split(":" )[0])
            except:
                lbl_stock.config(text="คงเหลือ: -")
                return
            conn = sqlite3.connect(DB_PATH); c = conn.cursor()
            c.execute("SELECT quantity FROM products WHERE id=?", (pid,))
            r = c.fetchone(); conn.close()
            qty = r[0] if r else 0
            lbl_stock.config(text=f"คงเหลือ: {qty}")

        prod_combo.bind('<<ComboboxSelected>>', update_stock)
        update_stock()

        lbls = ["S/N", "อาการ", "ลูกค้า"]
        ents = {}
        for l in lbls:
            tk.Label(pop, text=l).pack(anchor='w', padx=10, pady=(8,0))
            e=tk.Entry(pop, width=40); e.pack(padx=10, pady=(0,4), fill='x'); ents[l]=e

        def save():
            prod_name = prod_combo.get()
            if prod_name:
                # ดึงชื่อสินค้าจากค่า combobox
                try:
                    name = prod_name.split(":",1)[1].strip()
                except:
                    name = prod_name
            else:
                name = ""
            conn=sqlite3.connect(DB_PATH); c=conn.cursor()
            c.execute("INSERT INTO repairs (product_name, serial_number, issue_desc, status, customer_name, date_received) VALUES (?,?,?,?,?,?)",
                      (name, ents["S/N"].get(), ents["อาการ"].get(), "รอดำเนินการ", ents["ลูกค้า"].get(), datetime.datetime.now()))
            conn.commit(); conn.close(); pop.destroy(); self.create_repair_ui()

        tk.Button(pop, text="บันทึก", command=save, bg='green', fg='white').pack(pady=10)

    def update_repair(self, event):
        sel = self.tree_rep.selection()
        if not sel: return
        iid = self.tree_rep.item(sel[0])['values'][0]
        # ดึงข้อมูลปัจจุบัน (รวม S/N และอาการ และลูกค้า)
        conn = sqlite3.connect(DB_PATH); c = conn.cursor()
        c.execute("SELECT product_name, serial_number, issue_desc, status, customer_name FROM repairs WHERE id=?", (iid,))
        r = c.fetchone(); conn.close()
        if not r: return
        prod_name, cur_sn, cur_issue, cur_status, cur_cust = r

        # สร้าง popup แก้ไขข้อมูลงานซ่อม
        pop = tk.Toplevel(self); pop.title("แก้ไขงานซ่อม")
        tk.Label(pop, text=f"Job ID: {iid}").pack(anchor='w', padx=10, pady=(8,0))
        tk.Label(pop, text=f"สินค้า: {prod_name}").pack(anchor='w', padx=10)

        tk.Label(pop, text="S/N:").pack(anchor='w', padx=10, pady=(8,0))
        e_sn = tk.Entry(pop, width=40); e_sn.pack(padx=10, pady=(0,4), fill='x')
        if cur_sn: e_sn.insert(0, cur_sn)

        tk.Label(pop, text="อาการ:").pack(anchor='w', padx=10, pady=(8,0))
        e_issue = tk.Entry(pop, width=40); e_issue.pack(padx=10, pady=(0,4), fill='x')
        if cur_issue: e_issue.insert(0, cur_issue)

        tk.Label(pop, text="ลูกค้า:").pack(anchor='w', padx=10, pady=(8,0))
        e_cust = tk.Entry(pop, width=40); e_cust.pack(padx=10, pady=(0,4), fill='x')
        if cur_cust: e_cust.insert(0, cur_cust)

        tk.Label(pop, text="สถานะ:").pack(anchor='w', padx=10, pady=(8,0))
        statuses = ["รอดำเนินการ", "กำลังซ่อม", "เสร็จ", "รออะไหล่", "ส่งซ่อม"]
        status_combo = ttk.Combobox(pop, values=statuses, state='readonly', width=30)
        status_combo.pack(padx=10, pady=(0,8))
        if cur_status in statuses:
            status_combo.set(cur_status)
        else:
            status_combo.current(0)

        def save_all():
            new_sn = e_sn.get()
            new_issue = e_issue.get()
            new_cust = e_cust.get()
            new_st = status_combo.get()
            conn = sqlite3.connect(DB_PATH); c = conn.cursor()
            c.execute("UPDATE repairs SET serial_number=?, issue_desc=?, status=?, customer_name=? WHERE id=?",
                      (new_sn, new_issue, new_st, new_cust, iid))
            conn.commit(); conn.close(); pop.destroy(); self.create_repair_ui()

        tk.Button(pop, text="บันทึก", command=save_all, bg='#1976D2', fg='white').pack(pady=10)

if __name__ == "__main__":
    app = InventoryApp()
    app.mainloop()