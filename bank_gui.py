"""
Bank Management System - GUI version (Tkinter)
Run:  python bank_gui.py
Data is stored in data.json (same format as bank.py).
"""
import json
import random
import string
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

# ======================================================================
#  BANK LOGIC  (no input()/print() here - it only returns or raises)
# ======================================================================
class BankError(Exception):
    """Raised when an operation is not allowed (shown to the user)."""


class Bank:
    DATABASE = Path(__file__).parent / "data.json"
    MAX_DEPOSIT = 10000

    def __init__(self):
        self.data = self._load()

    def _load(self):
        if not self.DATABASE.exists():
            return []
        try:
            with open(self.DATABASE, "r") as fs:
                data = json.load(fs)
        except json.JSONDecodeError:
            # keep a copy of the broken file instead of overwriting it
            self.DATABASE.replace(self.DATABASE.with_suffix(".broken.json"))
            return []
        return [self._fix_old_record(u) for u in data]

    @staticmethod
    def _fix_old_record(user):
        """Convert accounts saved by the original program to the new format."""
        if "accountNo." in user:                      # old key had a dot
            user["accountNo"] = user.pop("accountNo.")
        user["pin"] = str(user["pin"]).zfill(4)      # old pin was a number
        user["contact"] = str(user["contact"])       # old contact was a number
        return user

    def _save(self):
        with open(self.DATABASE, "w") as fs:
            json.dump(self.data, fs, indent=4)

    @staticmethod
    def _check_pin(pin):
        if not (len(pin) == 4 and pin.isdigit()):
            raise BankError("PIN must be exactly 4 digits.")

    @staticmethod
    def _to_int(value, field):
        value = value.strip()
        if not value.isdigit():
            raise BankError(f"{field} must be a number.")
        return int(value)

    def _generate_accountno(self):
        existing = {u["accountNo"] for u in self.data}
        while True:
            digits = random.choices(string.digits, k=3)
            alpha = random.choices(string.ascii_letters, k=2)
            special = random.choices("!@#$%^&*()", k=2)
            chars = digits + alpha + special
            random.shuffle(chars)
            acc = "".join(chars)
            if acc not in existing:      # make sure it is unique
                return acc

    # ---- operations ----
    def create_account(self, name, age, contact, email, pin):
        if not name.strip():
            raise BankError("Name is required.")
        age = self._to_int(age, "Age")
        if age < 18:
            raise BankError("You must be 18 or older to open an account.")
        self._check_pin(pin)
        user = {
            "name": name.strip(),
            "age": age,
            "contact": contact.strip(),
            "email": email.strip(),
            "pin": pin,
            "accountNo": self._generate_accountno(),
            "balance": 0,
        }
        self.data.append(user)
        self._save()
        return user

    def login(self, acc, pin):
        for user in self.data:
            if user["accountNo"] == acc.strip() and user["pin"] == pin.strip():
                return user
        raise BankError("Wrong account number or PIN.")

    def deposit(self, user, amount):
        amount = self._to_int(amount, "Amount")
        if amount <= 0:
            raise BankError("Amount must be greater than 0.")
        if amount > self.MAX_DEPOSIT:
            raise BankError(f"You can deposit at most ₹{self.MAX_DEPOSIT:,} at a time.")
        user["balance"] += amount
        self._save()

    def withdraw(self, user, amount):
        amount = self._to_int(amount, "Amount")
        if amount <= 0:
            raise BankError("Amount must be greater than 0.")
        if amount > user["balance"]:
            raise BankError("Insufficient funds.")
        user["balance"] -= amount
        self._save()

    def update(self, user, name, age, contact, email, pin):
        if age.strip():
            age = self._to_int(age, "Age")
            if age < 18:
                raise BankError("Age must be 18 or above.")
        if pin.strip():
            self._check_pin(pin.strip())
        # all checks passed -> apply
        if name.strip():
            user["name"] = name.strip()
        if str(age).strip():
            user["age"] = int(age)
        if contact.strip():
            user["contact"] = contact.strip()
        if email.strip():
            user["email"] = email.strip()
        if pin.strip():
            user["pin"] = pin.strip()
        self._save()

    def delete(self, user):
        self.data.remove(user)
        self._save()


# ======================================================================
#  USER INTERFACE
# ======================================================================
BG = "#eef2f7"
CARD = "#ffffff"
PRIMARY = "#1e3a8a"
PRIMARY_HOVER = "#1d4ed8"
GREEN = "#15803d"
RED = "#b91c1c"
TEXT = "#0f172a"
MUTED = "#64748b"
BORDER = "#cbd5e1"
FONT = "Segoe UI"


def make_button(parent, text, command, color=PRIMARY, width=None):
    btn = tk.Button(
        parent, text=text, command=command, bg=color, fg="white",
        activebackground=PRIMARY_HOVER, activeforeground="white",
        font=(FONT, 11, "bold"), relief="flat", bd=0, cursor="hand2",
        padx=16, pady=9,
    )
    if width:
        btn.config(width=width)
    return btn


def make_entry(parent, label, show=None):
    tk.Label(parent, text=label, bg=CARD, fg=MUTED, font=(FONT, 10)).pack(anchor="w", pady=(10, 2))
    entry = tk.Entry(
        parent, font=(FONT, 12), relief="flat", bg="#f8fafc", fg=TEXT,
        highlightthickness=1, highlightbackground=BORDER, highlightcolor=PRIMARY,
        show=show or "",
    )
    entry.pack(fill="x", ipady=6)
    return entry


class BankApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.bank = Bank()
        self.user = None

        self.title("Bank Management System")
        self.geometry("520x720")
        self.minsize(480, 700)
        self.configure(bg=BG)

        # header bar
        header = tk.Frame(self, bg=PRIMARY, height=64)
        header.pack(fill="x")
        tk.Label(header, text="🏦  My Bank", bg=PRIMARY, fg="white",
                 font=(FONT, 18, "bold")).pack(side="left", padx=20, pady=14)
        self.header_right = tk.Frame(header, bg=PRIMARY)
        self.header_right.pack(side="right", padx=16)

        self.body = tk.Frame(self, bg=BG)
        self.body.pack(fill="both", expand=True, padx=24, pady=20)

        self.show_login()

    # ---------- helpers ----------
    def clear(self):
        for w in self.body.winfo_children():
            w.destroy()
        for w in self.header_right.winfo_children():
            w.destroy()

    def card(self, title, subtitle=None):
        frame = tk.Frame(self.body, bg=CARD, highlightthickness=1, highlightbackground=BORDER)
        frame.pack(fill="both", expand=True)
        inner = tk.Frame(frame, bg=CARD)
        inner.pack(fill="both", expand=True, padx=28, pady=22)
        tk.Label(inner, text=title, bg=CARD, fg=TEXT, font=(FONT, 17, "bold")).pack(anchor="w")
        if subtitle:
            tk.Label(inner, text=subtitle, bg=CARD, fg=MUTED, font=(FONT, 10)).pack(anchor="w")
        return inner

    def link(self, parent, text, command):
        lbl = tk.Label(parent, text=text, bg=CARD, fg=PRIMARY_HOVER,
                       font=(FONT, 10, "underline"), cursor="hand2")
        lbl.bind("<Button-1>", lambda e: command())
        return lbl

    def run(self, action, success_msg=None):
        """Run a bank action, show an error popup if it fails."""
        try:
            action()
        except BankError as err:
            messagebox.showerror("Error", str(err), parent=self)
            return False
        except Exception as err:      # anything unexpected, e.g. file can't be saved
            messagebox.showerror(
                "Something went wrong",
                f"{type(err).__name__}: {err}\n\nData file: {self.bank.DATABASE}",
                parent=self)
            return False
        if success_msg:
            messagebox.showinfo("Success", success_msg, parent=self)
        return True

    # ---------- screens ----------
    def show_login(self):
        self.clear()
        self.user = None
        c = self.card("Welcome back", "Log in with your account number and PIN")
        acc = make_entry(c, "Account number")
        pin = make_entry(c, "4-digit PIN", show="•")
        acc.focus()

        def do_login():
            def action():
                self.user = self.bank.login(acc.get(), pin.get())
            if self.run(action):
                self.show_dashboard()

        pin.bind("<Return>", lambda e: do_login())
        make_button(c, "Log in", do_login).pack(fill="x", pady=(22, 10))
        row = tk.Frame(c, bg=CARD)
        row.pack()
        tk.Label(row, text="New here?", bg=CARD, fg=MUTED, font=(FONT, 10)).pack(side="left")
        self.link(row, "Create an account", self.show_create).pack(side="left", padx=4)

    def show_create(self):
        self.clear()
        c = self.card("Open a new account", "You must be 18 or older")
        name = make_entry(c, "Full name")
        age = make_entry(c, "Age")
        contact = make_entry(c, "Contact number")
        email = make_entry(c, "Email")
        pin = make_entry(c, "Choose a 4-digit PIN", show="•")
        name.focus()

        def do_create():
            result = {}
            def action():
                result["u"] = self.bank.create_account(
                    name.get(), age.get(), contact.get(), email.get(), pin.get())
            if self.run(action):
                messagebox.showinfo(
                    "Account created",
                    f"Your account number is:\n\n{result['u']['accountNo']}\n\n"
                    "Please note it down - you need it to log in.",
                    parent=self)
                self.user = result["u"]
                self.show_dashboard()

        make_button(c, "Create account", do_create, color=GREEN).pack(fill="x", pady=(20, 10))
        self.link(c, "← Back to login", self.show_login).pack()

    def show_dashboard(self):
        self.clear()
        u = self.user
        make_button(self.header_right, "Log out", self.show_login, color="#334155").pack()

        # balance card
        bal = tk.Frame(self.body, bg=PRIMARY)
        bal.pack(fill="x")
        tk.Label(bal, text=f"Hello, {u['name']}", bg=PRIMARY, fg="#c7d2fe",
                 font=(FONT, 11)).pack(anchor="w", padx=22, pady=(18, 0))
        tk.Label(bal, text="Available balance", bg=PRIMARY, fg="#c7d2fe",
                 font=(FONT, 10)).pack(anchor="w", padx=22, pady=(10, 0))
        tk.Label(bal, text=f"₹ {u['balance']:,}", bg=PRIMARY, fg="white",
                 font=(FONT, 30, "bold")).pack(anchor="w", padx=22)
        tk.Label(bal, text=f"A/C  {u['accountNo']}", bg=PRIMARY, fg="#c7d2fe",
                 font=(FONT, 10)).pack(anchor="w", padx=22, pady=(0, 18))

        # money in / out
        money = tk.Frame(self.body, bg=CARD, highlightthickness=1, highlightbackground=BORDER)
        money.pack(fill="x", pady=16)
        inner = tk.Frame(money, bg=CARD)
        inner.pack(fill="x", padx=22, pady=16)
        tk.Label(inner, text="Amount (₹)", bg=CARD, fg=MUTED, font=(FONT, 10)).pack(anchor="w")
        amount = tk.Entry(inner, font=(FONT, 14), relief="flat", bg="#f8fafc", fg=TEXT,
                          highlightthickness=1, highlightbackground=BORDER, highlightcolor=PRIMARY)
        amount.pack(fill="x", ipady=6, pady=(2, 12))
        btns = tk.Frame(inner, bg=CARD)
        btns.pack(fill="x")
        btns.columnconfigure((0, 1), weight=1)

        def money_action(fn, word):
            def action():
                fn(u, amount.get())
            if self.run(action, f"{word} successful."):
                self.show_dashboard()

        make_button(btns, "＋ Deposit", lambda: money_action(self.bank.deposit, "Deposit"),
                    color=GREEN).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        make_button(btns, "－ Withdraw", lambda: money_action(self.bank.withdraw, "Withdrawal"),
                    color=RED).grid(row=0, column=1, sticky="ew", padx=(6, 0))

        # details
        det = tk.Frame(self.body, bg=CARD, highlightthickness=1, highlightbackground=BORDER)
        det.pack(fill="both", expand=True)
        d = tk.Frame(det, bg=CARD)
        d.pack(fill="both", expand=True, padx=22, pady=14)
        tk.Label(d, text="Account details", bg=CARD, fg=TEXT,
                 font=(FONT, 12, "bold")).pack(anchor="w", pady=(0, 6))
        for label, key in [("Name", "name"), ("Age", "age"),
                           ("Contact", "contact"), ("Email", "email")]:
            row = tk.Frame(d, bg=CARD)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=label, bg=CARD, fg=MUTED, font=(FONT, 10), width=9,
                     anchor="w").pack(side="left")
            tk.Label(row, text=u[key], bg=CARD, fg=TEXT, font=(FONT, 10)).pack(side="left")

        actions = tk.Frame(d, bg=CARD)
        actions.pack(fill="x", pady=(12, 0))
        self.link(actions, "✎ Edit details", self.show_update).pack(side="left")
        del_lbl = tk.Label(actions, text="Delete account", bg=CARD, fg=RED,
                           font=(FONT, 10, "underline"), cursor="hand2")
        del_lbl.bind("<Button-1>", lambda e: self.do_delete())
        del_lbl.pack(side="right")

    def show_update(self):
        self.clear()
        u = self.user
        make_button(self.header_right, "Log out", self.show_login, color="#334155").pack()
        c = self.card("Edit details", "Leave a field empty to keep it unchanged")
        name = make_entry(c, f"Name  (now: {u['name']})")
        age = make_entry(c, f"Age  (now: {u['age']})")
        contact = make_entry(c, f"Contact  (now: {u['contact']})")
        email = make_entry(c, f"Email  (now: {u['email']})")
        pin = make_entry(c, "New PIN", show="•")

        def do_update():
            def action():
                self.bank.update(u, name.get(), age.get(), contact.get(), email.get(), pin.get())
            if self.run(action, "Details updated."):
                self.show_dashboard()

        make_button(c, "Save changes", do_update).pack(fill="x", pady=(20, 10))
        self.link(c, "← Cancel", self.show_dashboard).pack()

    def do_delete(self):
        if messagebox.askyesno(
                "Delete account",
                f"Delete account {self.user['accountNo']}?\nThis cannot be undone.",
                icon="warning", parent=self):
            self.bank.delete(self.user)
            messagebox.showinfo("Deleted", "Your account has been deleted.", parent=self)
            self.show_login()


if __name__ == "__main__":
    BankApp().mainloop()
