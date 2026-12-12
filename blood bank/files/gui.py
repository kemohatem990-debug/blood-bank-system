import tkinter as tk
from tkinter import ttk, messagebox

from models import ValidationError, BLOOD_TYPES, EXPIRY_WARNING_DAYS

NAVY = "#1F3A5F"


def make_tree(parent, cols, widths, height=6):
    tree = ttk.Treeview(parent, columns=cols, show="headings", height=height)
    for c, w in zip(cols, widths):
        tree.heading(c, text=c.replace("_", " ").title())
        tree.column(c, width=w)
    return tree


def fill_tree(tree, rows):
    tree.delete(*tree.get_children())
    for row in rows:
        tree.insert("", tk.END, values=row)


class StockPanel(tk.Frame):
    """Blood-type tiles with counts plus low-stock / expiring alerts."""

    def __init__(self, parent, service):
        super().__init__(parent)
        self.svc = service
        self.tiles = {}
        for i, t in enumerate(BLOOD_TYPES):
            lbl = tk.Label(self, width=7, relief="groove", bd=2,
                           font=("Arial", 11, "bold"))
            lbl.grid(row=0, column=i, padx=2, pady=2)
            self.tiles[t] = lbl
        self.alert = tk.Label(self, fg="red")
        self.alert.grid(row=1, column=0, columnspan=len(BLOOD_TYPES))
        self.refresh()

    def refresh(self):
        counts = self.svc.stock_counts()
        low = self.svc.low_stock_types()
        for t, lbl in self.tiles.items():
            lbl.config(text=f"{t}\n{counts[t]}",
                       bg="#F8D7DA" if t in low else "#D4EDDA")
        parts = []
        if low:
            parts.append("Low stock: " + ", ".join(low))
        n = self.svc.expiring_count()
        if n:
            parts.append(f"{n} unit(s) expire within {EXPIRY_WARNING_DAYS} days")
        self.alert.config(text="   |   ".join(parts))


class Page(tk.Frame):
    """Base page: title bar with a Back button and a grid body."""

    def __init__(self, app, title):
        super().__init__(app.root)
        self.app = app
        self.svc = app.svc
        bar = tk.Frame(self, bg=NAVY)
        bar.pack(fill="x")
        tk.Label(bar, text=title, fg="white", bg=NAVY,
                 font=("Arial", 14, "bold")).pack(side="left", padx=10, pady=6)
        tk.Button(bar, text="Back", command=app.show_menu).pack(
            side="right", padx=10)
        self.body = tk.Frame(self)
        self.body.pack(padx=10, pady=10)
        self.stock = StockPanel(self.body, self.svc)
        self.stock.grid(row=0, column=0, columnspan=3, pady=(0, 8))

class LabPage(Page):
    def __init__(self, app):
        super().__init__(app, "Lab Technician")
        b = self.body
        tk.Label(b, text="Donor:").grid(row=1, column=0, sticky="e")
        self.combo = ttk.Combobox(b, state="readonly", width=30)
        self.combo.grid(row=1, column=1, padx=5, pady=4)
        tk.Button(b, text="Record donation",
                  command=self.record).grid(row=1, column=2)
        self.tree = make_tree(b, ("id", "blood_type", "collected", "expires"),
                              (60, 100, 110, 110))
        self.tree.grid(row=2, column=0, columnspan=3, pady=6)
        tk.Button(b, text="Remove expired units",
                  command=self.remove_expired).grid(row=3, column=0,
                                                    columnspan=3)
        self.refresh()

    def refresh(self):
        self.stock.refresh()
        self.combo["values"] = [f"{d.id} - {d}" for d in self.svc.list_donors()]
        fill_tree(self.tree, [(u.id, u.blood_type, u.collected, u.expires)
                              for u in self.svc.list_units()])

    def record(self):
        sel = self.combo.get()
        if not sel:
            messagebox.showwarning("Donor", "Choose a donor first")
            return
        try:
            expires = self.svc.record_donation(int(sel.split(" - ")[0]))
            messagebox.showinfo("Saved", f"Unit stored. Expires {expires}")
            self.refresh()
        except ValidationError as err:
            messagebox.showerror("Not allowed", str(err))

    def remove_expired(self):
        n = self.svc.remove_expired()
        messagebox.showinfo("Expired units", f"{n} unit(s) removed")
        self.refresh()


class NursePage(Page):
    def __init__(self, app):
        super().__init__(app, "Hospital Nurse")
        b = self.body
        form = tk.Frame(b)
        form.grid(row=1, column=0, columnspan=3)
        tk.Label(form, text="Hospital:").grid(row=0, column=0)
        self.hospital = tk.Entry(form, width=18)
        self.hospital.grid(row=0, column=1, padx=4)
        tk.Label(form, text="Type:").grid(row=0, column=2)
        self.type = ttk.Combobox(form, state="readonly", width=5,
                                 values=BLOOD_TYPES)
        self.type.current(0)
        self.type.grid(row=0, column=3, padx=4)
        tk.Label(form, text="Units:").grid(row=0, column=4)
        self.units = tk.Entry(form, width=5)
        self.units.grid(row=0, column=5, padx=4)
        tk.Button(form, text="Create request",
                  command=self.create).grid(row=0, column=6, padx=4)

        cols = ("id", "hospital", "blood_type", "units", "issued", "status")
        self.req_tree = make_tree(b, cols, (40, 150, 80, 60, 60, 90), height=5)
        self.req_tree.grid(row=2, column=0, columnspan=3, pady=6)
        self.req_tree.bind("<<TreeviewSelect>>", self.show_compatible)
        tk.Label(b, text="Compatible units (oldest expiry first)").grid(
            row=3, column=0, columnspan=3)
        self.unit_tree = make_tree(b, ("id", "blood_type", "expires",
                                       "days_left"), (60, 100, 110, 80),
                                   height=4)
        self.unit_tree.grid(row=4, column=0, columnspan=3, pady=6)
        tk.Button(b, text="Issue units",
                  command=self.issue).grid(row=5, column=0, columnspan=3)
        self.refresh()

    def refresh(self):
        self.stock.refresh()
        fill_tree(self.req_tree, [(r.id, r.hospital, r.blood_type, r.units,
                                   r.issued, r.status)
                                  for r in self.svc.list_requests()])
        fill_tree(self.unit_tree, [])

    def selected_request(self):
        sel = self.req_tree.selection()
        if not sel:
            return None
        return self.req_tree.item(sel[0])["values"]

    def create(self):
        try:
            self.svc.create_request(self.hospital.get(), self.type.get(),
                                    int(self.units.get()))
            self.hospital.delete(0, tk.END)
            self.units.delete(0, tk.END)
            self.refresh()
        except ValueError:
            messagebox.showerror("Error", "Units must be a number")
        except ValidationError as err:
            messagebox.showerror("Invalid", str(err))

    def show_compatible(self, event=None):
        row = self.selected_request()
        if not row:
            return
        today = self.svc.today()
        units = self.svc.compatible_units(row[2])
        fill_tree(self.unit_tree, [(u.id, u.blood_type, u.expires,
                                    u.days_left(today)) for u in units])

    def issue(self):
        row = self.selected_request()
        if not row:
            messagebox.showwarning("Request", "Select a request first")
            return
        try:
            n = self.svc.issue_units(row[0])
            messagebox.showinfo("Issued", f"{n} unit(s) issued")
            self.refresh()
        except ValidationError as err:
            messagebox.showerror("Cannot issue", str(err))


class CoordinatorPage(Page):
    def __init__(self, app):
        super().__init__(app, "Donor Coordinator")
        b = self.body
        form = tk.Frame(b)
        form.grid(row=1, column=0, columnspan=3)
        tk.Label(form, text="Name:").grid(row=0, column=0)
        self.name = tk.Entry(form, width=16)
        self.name.grid(row=0, column=1, padx=4)
        tk.Label(form, text="Type:").grid(row=0, column=2)
        self.type = ttk.Combobox(form, state="readonly", width=5,
                                 values=BLOOD_TYPES)
        self.type.current(0)
        self.type.grid(row=0, column=3, padx=4)
        tk.Label(form, text="Phone:").grid(row=0, column=4)
        self.phone = tk.Entry(form, width=14)
        self.phone.grid(row=0, column=5, padx=4)
        tk.Button(form, text="Register donor",
                  command=self.register).grid(row=0, column=6, padx=4)

        cols = ("id", "name", "blood_type", "last_donation", "phone",
                "eligible")
        self.tree = make_tree(b, cols, (40, 130, 80, 100, 110, 100))
        self.tree.grid(row=2, column=0, columnspan=3, pady=6)
        self.tree.bind("<<TreeviewSelect>>", self.check)
        self.status = tk.Label(b, text="Select a donor to check eligibility")
        self.status.grid(row=3, column=0, columnspan=3)
        self.refresh()

    def refresh(self):
        self.stock.refresh()
        today = self.svc.today()
        rows = []
        for d in self.svc.list_donors():
            wait = d.days_to_wait(today)
            eligible = "Yes" if wait == 0 else f"In {wait} days"
            rows.append((d.id, d.name, d.blood_type,
                         d.last_donation or "-", d.phone, eligible))
        fill_tree(self.tree, rows)

    def register(self):
        try:
            self.svc.register_donor(self.name.get(), self.type.get(),
                                    self.phone.get())
            self.name.delete(0, tk.END)
            self.phone.delete(0, tk.END)
            self.refresh()
        except ValidationError as err:
            messagebox.showerror("Invalid", str(err))

    def check(self, event=None):
        sel = self.tree.selection()
        if not sel:
            return
        values = self.tree.item(sel[0])["values"]
        if values[5] == "Yes":
            self.status.config(text=f"{values[1]} is eligible to donate",
                               fg="green")
        else:
            self.status.config(text=f"{values[1]} is not eligible: "
                                    f"{values[5].lower()}", fg="red")


class App:
    def __init__(self, root, service):
        self.root = root
        self.svc = service
        self.current = None
        root.title("LifeLink Blood Bank")
        self.show_menu()

    def show(self, frame):
        if self.current:
            self.current.destroy()
        self.current = frame
        frame.pack(padx=10, pady=10)

    def show_menu(self):
        menu = tk.Frame(self.root)
        tk.Label(menu, text="LifeLink Blood Bank",
                 font=("Arial", 18, "bold"), fg=NAVY).pack(pady=10)
        tk.Label(menu, text="Choose your role").pack(pady=(0, 10))
        roles = (("Lab Technician", LabPage),
                 ("Hospital Nurse", NursePage),
                 ("Donor Coordinator", CoordinatorPage))
        for text, page in roles:
            tk.Button(menu, text=text, width=22, height=2,
                      command=lambda p=page: self.show(p(self))).pack(pady=5)
        self.show(menu)
