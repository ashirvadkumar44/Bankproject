"""
Bank Management System - Streamlit version
Run:  streamlit run bank_streamlit.py

Privacy:
  * Users only see their own account after logging in. The data file is never shown.
  * PINs are stored hashed (salted PBKDF2), not as plain text.
  * Optional admin panel, enabled only if you set an ADMIN_PASSWORD
    (environment variable, or .streamlit/secrets.toml).
"""
import hashlib
import hmac
import json
import os
import random
import secrets
import string
from pathlib import Path

import streamlit as st

DATABASE = Path(__file__).parent / "data.json"
MAX_DEPOSIT = 10000
MAX_ATTEMPTS = 5


# ======================================================================
#  BANK LOGIC
# ======================================================================
class BankError(Exception):
    pass


def hash_pin(pin, salt=None):
    salt = salt or secrets.token_hex(8)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt.encode(), 100_000).hex()
    return f"{salt}${digest}"


def check_pin(pin, stored):
    if "$" not in stored:                       # old plain-text pin
        return hmac.compare_digest(pin, stored)
    salt, _ = stored.split("$", 1)
    return hmac.compare_digest(hash_pin(pin, salt), stored)


class Bank:
    def __init__(self):
        self.data = self._load()

    def _load(self):
        if not DATABASE.exists():
            return []
        try:
            raw = json.loads(DATABASE.read_text())
        except json.JSONDecodeError:
            DATABASE.replace(DATABASE.with_suffix(".broken.json"))
            return []
        changed = False
        for u in raw:                           # upgrade accounts from older versions
            if "accountNo." in u:
                u["accountNo"] = u.pop("accountNo."); changed = True
            if "$" not in str(u["pin"]):
                u["pin"] = hash_pin(str(u["pin"]).zfill(4)); changed = True
            u["contact"] = str(u["contact"])
        if changed:
            DATABASE.write_text(json.dumps(raw, indent=4))
        return raw

    def save(self):
        DATABASE.write_text(json.dumps(self.data, indent=4))

    def _acc_no(self):
        existing = {u["accountNo"] for u in self.data}
        while True:
            chars = (random.choices(string.digits, k=3)
                     + random.choices(string.ascii_letters, k=2)
                     + random.choices("!@#$%^&*()", k=2))
            random.shuffle(chars)
            acc = "".join(chars)
            if acc not in existing:
                return acc

    @staticmethod
    def _pin_ok(pin):
        return len(pin) == 4 and pin.isdigit()

    def create(self, name, age, contact, email, pin):
        if not name.strip():
            raise BankError("Name is required.")
        if age < 18:
            raise BankError("You must be 18 or older.")
        if not self._pin_ok(pin):
            raise BankError("PIN must be exactly 4 digits.")
        user = {"name": name.strip(), "age": int(age), "contact": contact.strip(),
                "email": email.strip(), "pin": hash_pin(pin),
                "accountNo": self._acc_no(), "balance": 0}
        self.data.append(user)
        self.save()
        return user["accountNo"]

    def find(self, acc):
        return next((u for u in self.data if u["accountNo"] == acc.strip()), None)

    def login(self, acc, pin):
        user = self.find(acc)
        if user and check_pin(pin.strip(), user["pin"]):
            return user["accountNo"]
        raise BankError("Wrong account number or PIN.")

    def deposit(self, acc, amount):
        if amount <= 0:
            raise BankError("Amount must be greater than 0.")
        if amount > MAX_DEPOSIT:
            raise BankError(f"Maximum deposit is ₹{MAX_DEPOSIT:,} at a time.")
        self.find(acc)["balance"] += amount
        self.save()

    def withdraw(self, acc, amount):
        user = self.find(acc)
        if amount <= 0:
            raise BankError("Amount must be greater than 0.")
        if amount > user["balance"]:
            raise BankError("Insufficient funds.")
        user["balance"] -= amount
        self.save()

    def update(self, acc, name, age, contact, email, pin):
        user = self.find(acc)
        if pin and not self._pin_ok(pin):
            raise BankError("PIN must be exactly 4 digits.")
        if age < 18:
            raise BankError("Age must be 18 or above.")
        user.update(name=name.strip() or user["name"], age=int(age),
                    contact=contact.strip() or user["contact"],
                    email=email.strip() or user["email"])
        if pin:
            user["pin"] = hash_pin(pin)
        self.save()

    def delete(self, acc):
        self.data.remove(self.find(acc))
        self.save()


# ======================================================================
#  USER INTERFACE
# ======================================================================
st.set_page_config(page_title="My Bank", page_icon="🏦", layout="centered")
st.markdown("""
<style>
  .balance-card{background:linear-gradient(135deg,#1e3a8a,#2563eb);color:#fff;
    padding:24px 28px;border-radius:16px;margin-bottom:12px}
  .balance-card small{opacity:.8}
  .balance-card h1{color:#fff;margin:4px 0 8px;font-size:2.4rem}
</style>""", unsafe_allow_html=True)

ss = st.session_state
ss.setdefault("acc", None)
ss.setdefault("is_admin", False)
ss.setdefault("attempts", 0)
bank = Bank()                                   # re-read file on each run


def admin_password():
    pw = os.environ.get("ADMIN_PASSWORD")
    if pw:
        return pw
    try:
        return st.secrets["ADMIN_PASSWORD"]
    except Exception:
        return None


def guard(fn, *args, success=None):
    """Run a bank action, show errors nicely. Returns True on success."""
    try:
        result = fn(*args)
    except BankError as e:
        st.error(str(e))
        return False
    if success:
        st.success(success)
    return result if result is not None else True


def logout():
    ss.acc = None
    ss.is_admin = False


# ---------------------------------------------------------------- login
def login_page():
    st.title("🏦 My Bank")
    tab_in, tab_new, tab_admin = st.tabs(["Log in", "Create account", "Admin"])

    with tab_in:
        with st.form("login"):
            acc = st.text_input("Account number")
            pin = st.text_input("4-digit PIN", type="password", max_chars=4)
            go = st.form_submit_button("Log in", type="primary", width="stretch")
        if go:
            if ss.attempts >= MAX_ATTEMPTS:
                st.error("Too many failed attempts. Refresh the page to try again.")
            else:
                try:
                    ss.acc = bank.login(acc, pin)
                    ss.attempts = 0
                    st.rerun()
                except BankError as e:
                    ss.attempts += 1
                    st.error(f"{e}  ({MAX_ATTEMPTS - ss.attempts} tries left)")

    with tab_new:
        with st.form("create"):
            name = st.text_input("Full name")
            age = st.number_input("Age", min_value=0, max_value=120, value=18, step=1)
            contact = st.text_input("Contact number")
            email = st.text_input("Email")
            pin = st.text_input("Choose a 4-digit PIN", type="password", max_chars=4)
            go = st.form_submit_button("Create account", type="primary", width="stretch")
        if go:
            acc = guard(bank.create, name, age, contact, email, pin)
            if acc:
                st.success("Account created! Save your account number:")
                st.code(acc, language=None)
                st.caption("Use it with your PIN in the **Log in** tab.")

    with tab_admin:
        if not admin_password():
            st.info("Admin panel is off. Set an `ADMIN_PASSWORD` to turn it on.")
        else:
            with st.form("admin"):
                pw = st.text_input("Admin password", type="password")
                go = st.form_submit_button("Open admin panel", width="stretch")
            if go:
                if hmac.compare_digest(pw, admin_password()):
                    ss.is_admin = True
                    st.rerun()
                else:
                    st.error("Wrong admin password.")


# ------------------------------------------------------------ dashboard
def dashboard():
    user = bank.find(ss.acc)
    if user is None:                            # account was deleted elsewhere
        logout(); st.rerun(); return

    top, out = st.columns([4, 1])
    top.title("🏦 My Bank")
    if out.button("Log out", width="stretch"):
        logout(); st.rerun()

    if ss.get("flash"):
        st.success(ss.pop("flash"))
    st.markdown(f"""<div class="balance-card"><small>Hello, {user['name']}</small><br>
      <small>Available balance</small><h1>₹ {user['balance']:,}</h1>
      <small>A/C &nbsp;{user['accountNo']}</small></div>""", unsafe_allow_html=True)

    t_money, t_details, t_edit, t_del = st.tabs(["💰 Money", "📄 Details", "✏️ Edit", "🗑️ Delete"])

    with t_money:
        amount = st.number_input("Amount (₹)", min_value=0, step=100, key="amt")
        c1, c2 = st.columns(2)
        for btn, fn, word in ((c1.button("＋ Deposit", width="stretch", type="primary"), bank.deposit, "Deposit"),
                              (c2.button("－ Withdraw", width="stretch"), bank.withdraw, "Withdrawal")):
            if btn and guard(fn, ss.acc, amount):
                ss.flash = f"{word} of ₹{amount:,} successful."
                st.rerun()

    with t_details:
        for label, key in [("Name", "name"), ("Age", "age"), ("Contact", "contact"),
                           ("Email", "email"), ("Account no.", "accountNo")]:
            st.markdown(f"**{label}:** {user[key]}")

    with t_edit:
        st.caption("Leave text fields empty to keep them unchanged.")
        with st.form("edit"):
            name = st.text_input("Name", placeholder=user["name"])
            age = st.number_input("Age", min_value=0, max_value=120, value=int(user["age"]))
            contact = st.text_input("Contact", placeholder=user["contact"])
            email = st.text_input("Email", placeholder=user["email"])
            pin = st.text_input("New PIN (optional)", type="password", max_chars=4)
            go = st.form_submit_button("Save changes", type="primary")
        if go and guard(bank.update, ss.acc, name, age, contact, email, pin,
                        success="Details updated."):
            st.rerun()

    with t_del:
        st.warning("This permanently deletes your account.")
        sure = st.checkbox("I understand, delete my account")
        if st.button("Delete account", disabled=not sure):
            bank.delete(ss.acc)
            logout()
            st.rerun()


# ---------------------------------------------------------------- admin
def admin_page():
    top, out = st.columns([4, 1])
    top.title("🔐 Admin panel")
    if out.button("Log out", width="stretch"):
        logout(); st.rerun()

    st.metric("Accounts", len(bank.data))
    st.metric("Total money held", f"₹ {sum(u['balance'] for u in bank.data):,}")
    rows = [{"Account": u["accountNo"], "Name": u["name"], "Age": u["age"],
             "Contact": u["contact"], "Email": u["email"], "Balance": u["balance"]}
            for u in bank.data]                 # PIN hashes are never shown
    st.dataframe(rows, width="stretch", hide_index=True)


# ----------------------------------------------------------------- main
if ss.is_admin:
    admin_page()
elif ss.acc:
    dashboard()
else:
    login_page()
