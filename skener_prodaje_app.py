"""
Skener prodaje - samostalna desktop aplikacija
================================================
Jedna aplikacija koja:
- radi u pozadini i prepoznaje skeniranje barkoda bez obzira koji prozor
  je trenutno aktivan (tvoj kasa-program i dalje normalno radi kao i prije),
- cuva proizvode i prodaju lokalno (fajl podaci.json),
- prikazuje statistiku, pregled po danima i izvoz u CSV.

INSTALACIJA (jednom):
    pip install keyboard

POKRETANJE:
    python skener_prodaje_app.py

Da napravis .exe koji vise ne treba Python instaliran (radi se NA WINDOWSU,
na istom racunaru gdje ces ga koristiti):
    pip install pyinstaller
    pyinstaller --onefile --noconsole --name "SkenerProdaje" skener_prodaje_app.py
Gotov .exe ce se pojaviti u folderu "dist".

Napomena: na nekim racunarima treba pokrenuti kao Administrator da bi
globalno prisluskivanje tipki ispravno radilo.
"""

import csv
import json
import os
import queue
import threading
import time
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, simpledialog, ttk

try:
    import keyboard
    KEYBOARD_OK = True
except Exception:
    KEYBOARD_OK = False

# ---------- Podesavanja prepoznavanja skenera ----------
FAST_AVG_MS = 45   # prosjecan razmak izmedju tipki (ms) da bi se smatralo skeniranjem
IDLE_MS = 80       # ms tisine koje zatvaraju paket znakova (ako nema Entera)
MIN_LEN = 4        # minimalna duzina barkoda

DATA_DIR = os.path.join(os.path.expanduser("~"), "SkenerProdaje")
DATA_FILE = os.path.join(DATA_DIR, "podaci.json")


def money(n):
    return f"{n:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


class ScannerListener:
    """Globalno hvata tastaturu i prepoznaje brze nizove znakova (skener)."""

    def __init__(self, on_code):
        self.on_code = on_code
        self._lock = threading.Lock()
        self._chars = []
        self._times = []
        self._timer = None
        self.active = False

    def start(self):
        if not KEYBOARD_OK:
            return False
        try:
            keyboard.hook(self._on_key)
            self.active = True
            return True
        except Exception:
            self.active = False
            return False

    def _char_for(self, event):
        name = event.name
        if name is None:
            return None
        if len(name) == 1:
            return name
        return {"space": " "}.get(name)

    def _flush(self):
        with self._lock:
            chars = self._chars[:]
            times = self._times[:]
            self._chars = []
            self._times = []
        code = "".join(chars).strip()
        if len(code) < MIN_LEN:
            return
        if len(times) >= 2:
            gaps = [times[i] - times[i - 1] for i in range(1, len(times))]
            avg = sum(gaps) / len(gaps)
            if avg > FAST_AVG_MS:
                return  # presporo - rucno kucanje, ignorisi
        self.on_code(code)

    def _reset_timer(self):
        if self._timer:
            self._timer.cancel()
        self._timer = threading.Timer(IDLE_MS / 1000.0, self._flush)
        self._timer.daemon = True
        self._timer.start()

    def _on_key(self, event):
        if event.event_type != "down":
            return
        if event.name == "enter":
            if self._timer:
                self._timer.cancel()
            self._flush()
            return
        ch = self._char_for(event)
        if ch is None:
            return
        now = time.time() * 1000.0
        with self._lock:
            self._chars.append(ch)
            self._times.append(now)
        self._reset_timer()


class App:
    def __init__(self, root):
        self.root = root
        root.title("Skener prodaje")
        root.geometry("760x560")

        self.state = {"products": {}, "recent": []}
        self.code_queue = queue.Queue()
        self.pending_code = None

        self._load()
        self._build_ui()
        self._poll_queue()

        self.listener = ScannerListener(lambda code: self.code_queue.put(code))
        ok = self.listener.start()
        if ok:
            self.status_var.set("Status skenera: aktivan (radi u pozadini)")
        elif not KEYBOARD_OK:
            self.status_var.set("Greska: nedostaje biblioteka 'keyboard' (pip install keyboard)")
        else:
            self.status_var.set("Greska: pokreni aplikaciju kao Administrator")

        root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------- Perzistencija ----------
    def _load(self):
        try:
            if os.path.exists(DATA_FILE):
                with open(DATA_FILE, "r", encoding="utf-8") as f:
                    self.state = json.load(f)
        except Exception as e:
            print("Greska pri ucitavanju podataka:", e)

    def _save(self):
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(DATA_FILE, "w", encoding="utf-8") as f:
                json.dump(self.state, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print("Greska pri spremanju podataka:", e)

    # ---------- UI ----------
    def _build_ui(self):
        top = ttk.Frame(self.root, padding=10)
        top.pack(fill="x")
        self.status_var = tk.StringVar(value="Status skenera: provjera...")
        ttk.Label(top, textvariable=self.status_var).pack(anchor="w")

        manual_row = ttk.Frame(top)
        manual_row.pack(fill="x", pady=(8, 0))
        ttk.Label(manual_row, text="Rucni unos barkoda:").pack(side="left")
        self.manual_entry = ttk.Entry(manual_row)
        self.manual_entry.pack(side="left", fill="x", expand=True, padx=6)
        self.manual_entry.bind("<Return>", lambda e: self._manual_add())
        ttk.Button(manual_row, text="Dodaj", command=self._manual_add).pack(side="left")

        self.last_var = tk.StringVar(value="")
        ttk.Label(top, textvariable=self.last_var, foreground="#1F6F54").pack(anchor="w", pady=(6, 0))

        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        # --- Tab: Zadnja skeniranja ---
        tab_recent = ttk.Frame(nb, padding=10)
        nb.add(tab_recent, text="Zadnja skeniranja")
        self.recent_list = tk.Listbox(tab_recent)
        self.recent_list.pack(fill="both", expand=True)

        # --- Tab: Statistika ---
        tab_stats = ttk.Frame(nb, padding=10)
        nb.add(tab_stats, text="Statistika")
        cols = ("naziv", "kom", "cijena", "ukupno")
        self.stats_tree = ttk.Treeview(tab_stats, columns=cols, show="headings")
        for c, t, w in [("naziv", "Proizvod", 260), ("kom", "Kom.", 70),
                        ("cijena", "Cijena", 100), ("ukupno", "Ukupno", 100)]:
            self.stats_tree.heading(c, text=t)
            self.stats_tree.column(c, width=w, anchor="w" if c == "naziv" else "e")
        self.stats_tree.pack(fill="both", expand=True)
        self.stats_total_var = tk.StringVar(value="")
        ttk.Label(tab_stats, textvariable=self.stats_total_var, font=("", 10, "bold")).pack(anchor="e", pady=(6, 0))

        # --- Tab: Po danima ---
        tab_daily = ttk.Frame(nb, padding=10)
        nb.add(tab_daily, text="Po danima")
        self.daily_tree = ttk.Treeview(tab_daily, columns=("kom", "ukupno"), show="tree headings")
        self.daily_tree.heading("#0", text="Dan / proizvod")
        self.daily_tree.heading("kom", text="Kom.")
        self.daily_tree.heading("ukupno", text="Ukupno")
        self.daily_tree.column("kom", width=80, anchor="e")
        self.daily_tree.column("ukupno", width=100, anchor="e")
        self.daily_tree.pack(fill="both", expand=True)

        # --- Dugmad na dnu ---
        bottom = ttk.Frame(self.root, padding=10)
        bottom.pack(fill="x")
        ttk.Button(bottom, text="Izvezi CSV", command=self._export_csv).pack(side="left")
        ttk.Button(bottom, text="Obrisi sve podatke", command=self._clear_all).pack(side="left", padx=8)

        self._refresh_all()

    # ---------- Obrada skeniranja ----------
    def _poll_queue(self):
        try:
            while True:
                code = self.code_queue.get_nowait()
                self._handle_code(code)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_queue)

    def _manual_add(self):
        code = self.manual_entry.get().strip()
        self.manual_entry.delete(0, "end")
        if code:
            self._handle_code(code)

    def _handle_code(self, code):
        code = code.strip()
        if not code:
            return
        if code in self.state["products"]:
            self._record_sale(code)
        else:
            self._open_new_product(code)

    def _record_sale(self, code):
        p = self.state["products"][code]
        p["count"] += 1
        ts = datetime.now().isoformat()
        self.state["recent"].append({"ts": ts, "code": code, "name": p["name"], "price": p["price"]})
        self._save()
        self.last_var.set(f"Zabiljezeno: {p['name']} (ukupno {p['count']}x)")
        self._refresh_all()

    def _open_new_product(self, code):
        win = tk.Toplevel(self.root)
        win.title("Novi proizvod")
        win.geometry("340x200")
        win.transient(self.root)
        win.grab_set()

        ttk.Label(win, text=f"Barkod: {code}", foreground="#6B6A63").pack(anchor="w", padx=14, pady=(14, 6))
        ttk.Label(win, text="Naziv proizvoda").pack(anchor="w", padx=14)
        name_entry = ttk.Entry(win)
        name_entry.pack(fill="x", padx=14)
        name_entry.focus_set()

        ttk.Label(win, text="Cijena (KM)").pack(anchor="w", padx=14, pady=(10, 0))
        price_entry = ttk.Entry(win)
        price_entry.pack(fill="x", padx=14)

        def save_and_close():
            name = name_entry.get().strip()
            if not name:
                messagebox.showwarning("Nedostaje naziv", "Unesi naziv proizvoda.", parent=win)
                return
            try:
                price = float(price_entry.get().replace(",", "."))
            except ValueError:
                price = 0.0
            self.state["products"][code] = {"name": name, "price": price, "count": 0}
            self._save()
            win.destroy()
            self._record_sale(code)

        def cancel():
            win.destroy()

        row = ttk.Frame(win)
        row.pack(fill="x", padx=14, pady=14)
        ttk.Button(row, text="Spremi i zabiljezi prodaju", command=save_and_close).pack(side="left")
        ttk.Button(row, text="Odustani", command=cancel).pack(side="left", padx=8)
        win.bind("<Return>", lambda e: save_and_close())

    # ---------- Prikazi ----------
    def _refresh_all(self):
        self._refresh_recent()
        self._refresh_stats()
        self._refresh_daily()

    def _refresh_recent(self):
        self.recent_list.delete(0, "end")
        for r in list(reversed(self.state["recent"]))[:20]:
            t = r["ts"][11:16] if len(r["ts"]) >= 16 else ""
            self.recent_list.insert("end", f"{t}   {r['name']}")

    def _refresh_stats(self):
        for row in self.stats_tree.get_children():
            self.stats_tree.delete(row)
        items = sorted(self.state["products"].items(), key=lambda kv: -kv[1]["count"])
        sum_count, sum_total = 0, 0.0
        for code, p in items:
            total = p["count"] * p["price"]
            sum_count += p["count"]
            sum_total += total
            self.stats_tree.insert("", "end", values=(p["name"], p["count"], money(p["price"]), money(total)))
        self.stats_total_var.set(f"Ukupno: {sum_count} kom. / {money(sum_total)} KM")

    def _refresh_daily(self):
        for row in self.daily_tree.get_children():
            self.daily_tree.delete(row)
        days = {}
        for r in self.state["recent"]:
            day_key = r["ts"][:10]
            d = days.setdefault(day_key, {"products": {}, "count": 0, "total": 0.0})
            price = r.get("price") or self.state["products"].get(r["code"], {}).get("price", 0)
            dp = d["products"].setdefault(r["code"], {"name": r["name"], "count": 0, "total": 0.0})
            dp["count"] += 1
            dp["total"] += price
            d["count"] += 1
            d["total"] += price
        for day_key in sorted(days.keys(), reverse=True):
            d = days[day_key]
            label = f"{day_key}  ({d['count']} kom. / {money(d['total'])} KM)"
            parent = self.daily_tree.insert("", "end", text=label, open=(day_key == datetime.now().strftime("%Y-%m-%d")))
            for p in sorted(d["products"].values(), key=lambda x: -x["count"]):
                self.daily_tree.insert(parent, "end", text=p["name"], values=(p["count"], money(p["total"])))

    # ---------- Alati ----------
    def _export_csv(self):
        path = os.path.join(DATA_DIR, f"prodaja_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(["Barkod", "Naziv", "Komada", "Cijena", "Ukupno"])
                for code, p in self.state["products"].items():
                    w.writerow([code, p["name"], p["count"], f"{p['price']:.2f}", f"{p['count']*p['price']:.2f}"])
            messagebox.showinfo("Izvezeno", f"CSV sacuvan ovdje:\n{path}")
        except Exception as e:
            messagebox.showerror("Greska", str(e))

    def _clear_all(self):
        if messagebox.askyesno("Potvrda", "Obrisati sve proizvode i statistiku? Ovo se ne moze ponistiti."):
            self.state = {"products": {}, "recent": []}
            self._save()
            self._refresh_all()
            self.last_var.set("Svi podaci obrisani.")

    def _on_close(self):
        self._save()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
