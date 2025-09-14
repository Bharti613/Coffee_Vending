#!/usr/bin/env python3
"""
Coffee Vending Machine — Wizard UI (Welcome → Choose → Customize → Pay → Dispense)

Upgrades in this version
- Multi-step flow: Welcome screen → pick base coffee → customize (size, milk, sugar, strength, extras) → payment → dispensing.
- Live price calculator and order summary.
- Cleaner, app-like UI with light/dark theme toggle and keyboard shortcuts.
- Inventory + change return + out-of-service + restock (from previous version).

Run
    python3 coffee_machine.py
"""
from __future__ import annotations
import enum
import tkinter as tk
from tkinter import ttk
from dataclasses import dataclass, field
from typing import Dict, Optional

# =============================== CORE LOGIC ===============================
class State(enum.Enum):
    WELCOME = "WELCOME"
    SELECT_BASE = "SELECT_BASE"
    CUSTOMIZE = "CUSTOMIZE"
    PAYMENT = "PAYMENT"
    DISPENSING = "DISPENSING"
    OUT_OF_SERVICE = "OUT_OF_SERVICE"

@dataclass
class Order:
    base: Optional[str] = None
    size: str = "M"            # S, M, L
    milk: str = "Dairy"        # None, Dairy, Oat, Almond
    sugar: int = 0             # 0..3
    strength: int = 2          # 1..3
    extras: Dict[str, bool] = field(default_factory=lambda: {
        "Extra shot": False,
        "Vanilla": False,
        "Caramel": False,
        "Hazelnut": False,
    })

class CoffeeMachineCore:
    def __init__(self):
        # base prices in cents
        self.menu = {
            "Espresso": 150,
            "Americano": 180,
            "Latte": 250,
            "Cappuccino": 230,
            "Mocha": 280,
        }
        # base recipes per small size
        self.recipes = {
            "Espresso":   {"water": 30,  "beans": 8,  "milk": 0},
            "Americano":  {"water": 120, "beans": 8,  "milk": 0},
            "Latte":      {"water": 40,  "beans": 8,  "milk": 120},
            "Cappuccino": {"water": 40,  "beans": 8,  "milk": 90},
            "Mocha":      {"water": 40,  "beans": 8,  "milk": 110},
        }
        self.inventory = {"water": 2000, "beans": 300, "milk": 1500}
        self.accepted_denoms = [10, 20, 50, 100, 200]  # 10p..£2
        self.size_price = {"S": 0, "M": 30, "L": 60}
        self.milk_price = {"None": 0, "Dairy": 0, "Oat": 20, "Almond": 20}
        self.extras_price = {"Extra shot": 70, "Vanilla": 40, "Caramel": 40, "Hazelnut": 40}
        self.size_factor = {"S": 1.0, "M": 1.3, "L": 1.6}
        self.state: State = State.WELCOME
        self.balance: int = 0
        self.oos_flag = False
        self.order = Order()

    # ---------- helpers ----------
    def _has_ingredients(self, recipe: Dict[str, float]) -> bool:
        return all(self.inventory[k] >= int(v) for k, v in recipe.items())

    def compute_recipe(self, order: Order) -> Dict[str, int]:
        base = self.recipes[order.base]
        f = self.size_factor[order.size]
        strength_f = {1: 0.8, 2: 1.0, 3: 1.3}[order.strength]
        beans = base["beans"] * strength_f + (order.extras["Extra shot"] * 8)
        recipe = {
            "water": base["water"] * f,
            "beans": beans,
            "milk": base["milk"] * f if order.milk != "None" else 0,
        }
        return {k: int(round(v)) for k, v in recipe.items()}

    def compute_price(self, order: Order) -> int:
        if not order.base:
            return 0
        price = self.menu[order.base]
        price += self.size_price[order.size]
        price += self.milk_price[order.milk]
        for k, v in order.extras.items():
            if v:
                price += self.extras_price[k]
        return price

    def _consume(self, recipe: Dict[str, int]):
        for k, v in recipe.items():
            self.inventory[k] -= v

    def _check_oos(self):
        if any(v <= 0 for v in self.inventory.values()):
            self.state = State.OUT_OF_SERVICE

    # ---------- public API ----------
    def set_oos(self, value: bool):
        self.oos_flag = value
        self.state = State.OUT_OF_SERVICE if value else State.WELCOME
        if not value:
            self.reset_order()

    def restock(self, water=1200, beans=200, milk=1000):
        self.inventory["water"] += water
        self.inventory["beans"] += beans
        self.inventory["milk"] += milk
        if not self.oos_flag and self.state == State.OUT_OF_SERVICE:
            self.state = State.WELCOME

    def reset_order(self):
        self.order = Order()
        self.balance = 0
        if not self.oos_flag:
            self.state = State.WELCOME

    def start_order(self):
        if self.state == State.OUT_OF_SERVICE:
            return "Out of service."
        self.state = State.SELECT_BASE
        return "What would you like to drink?"

    def select_base(self, name: str):
        if name not in self.menu:
            return "Unknown drink."
        self.order.base = name
        self.state = State.CUSTOMIZE
        return f"Customise your {name}."

    def set_customise(self, **kwargs):
        # size, milk, sugar, strength, extras
        for k, v in kwargs.items():
            if k == "extras" and isinstance(v, dict):
                self.order.extras.update(v)
            elif hasattr(self.order, k):
                setattr(self.order, k, v)
        return "Updated."

    def confirm_and_pay(self):
        # move to payment if ingredients are available
        recipe = self.compute_recipe(self.order)
        if not self._has_ingredients(recipe):
            return "Not enough ingredients for this configuration. Please adjust."
        self.state = State.PAYMENT
        return "Ready for payment."

    def insert(self, cents: int):
        if self.state != State.PAYMENT:
            return "Please proceed to payment first."
        if cents not in self.accepted_denoms:
            return "Coin not accepted."
        self.balance += cents
        price = self.compute_price(self.order)
        if self.balance >= price:
            self.state = State.DISPENSING
            change = self.balance - price
            return f"Paid £{self.balance/100:.2f}. Dispensing... Change £{change/100:.2f}."
        remain = max(0, price - self.balance)
        return f"Balance £{self.balance/100:.2f}. Need £{remain/100:.2f} more."

    def cancel(self):
        refund = self.balance
        self.reset_order()
        if refund:
            return f"Cancelled. Returning £{refund/100:.2f}."
        return "Cancelled."

    def dispense(self):
        if self.state != State.DISPENSING or not self.order.base:
            return False, "Nothing to dispense.", 0
        recipe = self.compute_recipe(self.order)
        if not self._has_ingredients(recipe):
            refund = self.balance
            self.reset_order()
            return False, f"Out of ingredients. Refunding £{refund/100:.2f}.", refund
        self._consume(recipe)
        price = self.compute_price(self.order)
        change = self.balance - price
        drink = self.order.base
        self.reset_order()
        self._check_oos()
        return True, f"Enjoy your {drink}!", change

# =============================== UI (Tkinter) ===============================
THEMES = {
    "light": {"bg":"#f7f7fb","fg":"#111827","panel":"#ffffff","accent":"#3b82f6","subtle":"#e5e7eb","good":"#10b981","warn":"#ef4444"},
    "dark":  {"bg":"#0f172a","fg":"#e5e7eb","panel":"#111827","accent":"#60a5fa","subtle":"#1f2937","good":"#34d399","warn":"#f87171"},
}

class WizardApp(tk.Tk):
    def __init__(self, core: CoffeeMachineCore):
        super().__init__()
        self.title("Coffee Vending Machine ☕")
        self.geometry("940x640")
        self.resizable(False, False)
        self.core = core
        self.theme = "dark"
        self._style()
        self._build()
        self.show_frame("welcome")

    # --------------------- theming ---------------------
    def _style(self):
        self.style = ttk.Style(self)
        try: self.style.theme_use("clam")
        except tk.TclError: pass
        self.apply_theme(self.theme)

    def apply_theme(self, name):
        t = THEMES[name]
        self.configure(bg=t["bg"]) 
        self.style.configure("TFrame", background=t["bg"]) 
        self.style.configure("TLabelframe", background=t["bg"], foreground=t["fg"]) 
        self.style.configure("TLabelframe.Label", background=t["bg"], foreground=t["fg"]) 
        self.style.configure("TLabel", background=t["bg"], foreground=t["fg"]) 
        self.style.configure("TButton", padding=10)
        self.style.configure("Primary.TButton", foreground="#fff", background=t["accent"])
        self.style.map("Primary.TButton", background=[("active", t["accent"])])
        self.style.configure("Price.TLabel", font=("Segoe UI", 16, "bold"))
        self.style.configure("Title.TLabel", font=("Segoe UI", 22, "bold"))
        self.style.configure("Sub.TLabel", font=("Segoe UI", 12))
        self.style.configure("Warn.TLabel", foreground=t["warn"]) 
        self.style.configure("Good.TLabel", foreground=t["good"]) 
        self.style.configure("Mono.TLabel", font=("Consolas", 11))
        self.style.configure("TProgressbar", troughcolor=t["subtle"], background=t["accent"])

    # --------------------- frames ---------------------
    def _build(self):
        # header
        head = ttk.Frame(self, padding=12)
        head.pack(fill="x")
        ttk.Label(head, text="Coffee Vending Machine", style="Title.TLabel").pack(side="left")
        ttk.Button(head, text="Toggle Theme", command=self._toggle_theme).pack(side="right")

        # container for wizard frames
        self.container = ttk.Frame(self, padding=12)
        self.container.pack(fill="both", expand=True)
        self.frames: Dict[str, ttk.Frame] = {}

        self._build_welcome()
        self._build_select()
        self._build_customize()
        self._build_payment()

        # footer status
        self.status = tk.StringVar(value="Shortcuts: N next • B back • C cancel • R restock • O OOS")
        bar = ttk.Frame(self, padding=(12,0,12,12))
        bar.pack(fill="x")
        ttk.Label(bar, textvariable=self.status, style="Sub.TLabel").pack(anchor="w")

        # keybinds
        self.bind("<KeyPress-n>", lambda e: self._next())
        self.bind("<KeyPress-b>", lambda e: self._back())
        self.bind("<KeyPress-c>", lambda e: self._cancel())
        self.bind("<KeyPress-o>", lambda e: self._toggle_oos())
        self.bind("<KeyPress-r>", lambda e: self._restock())

    def show_frame(self, key: str):
        for f in self.frames.values():
            f.pack_forget()
        self.frames[key].pack(fill="both", expand=True)

    # --------------------- WELCOME ---------------------
    def _build_welcome(self):
        f = ttk.Frame(self.container)
        self.frames["welcome"] = f
        ttk.Label(f, text="Welcome!", style="Title.TLabel").pack(pady=(40,10))
        ttk.Label(f, text="Press Start to begin your order.", style="Sub.TLabel").pack(pady=(0,20))
        ttk.Button(f, text="Start Order", style="Primary.TButton", command=self._start).pack()
        # maintenance
        tools = ttk.Frame(f, padding=20)
        tools.pack(side="bottom", pady=10)
        ttk.Button(tools, text="Restock", command=self._restock).pack(side="left", padx=6)
        self.oos_btn = ttk.Button(tools, text="Set Out-of-Service", command=self._toggle_oos)
        self.oos_btn.pack(side="left", padx=6)
        # inventory
        self.inv_var = tk.StringVar()
        ttk.Label(f, textvariable=self.inv_var, style="Mono.TLabel").pack(side="bottom", pady=5)
        self._refresh_inventory()

    def _start(self):
        self.core.start_order()
        self.show_frame("select")

    # --------------------- SELECT BASE ---------------------
    def _build_select(self):
        f = ttk.Frame(self.container)
        self.frames["select"] = f
        ttk.Label(f, text="What would you like to drink?", style="Title.TLabel").pack(anchor="w")
        grid = ttk.Frame(f)
        grid.pack(fill="both", expand=True, pady=10)
        icons = {"Espresso":"☕", "Americano":"🫗", "Latte":"🥛", "Cappuccino":"🧋", "Mocha":"🍫"}
        self.base_buttons = {}
        for i, (name, price) in enumerate(self.core.menu.items()):
            r, c = divmod(i, 3)
            txt = f"{icons.get(name,'☕')}  {name}\n£{price/100:.2f}"
            b = ttk.Button(grid, text=txt, width=22, command=lambda n=name: self._choose_base(n))
            b.grid(row=r, column=c, padx=8, pady=8, ipadx=6, ipady=10, sticky="nsew")
            self.base_buttons[name] = b
        for r in range(2): grid.grid_rowconfigure(r, weight=1)
        for c in range(3): grid.grid_columnconfigure(c, weight=1)

        nav = ttk.Frame(f)
        nav.pack(fill="x")
        ttk.Button(nav, text="Back", command=self._back).pack(side="left")

    def _choose_base(self, name):
        msg = self.core.select_base(name)
        self.status.set(msg)
        self.show_frame("customize")
        self._update_price()

    # --------------------- CUSTOMIZE ---------------------
    def _build_customize(self):
        f = ttk.Frame(self.container)
        self.frames["customize"] = f
        ttk.Label(f, text="Customise your drink", style="Title.TLabel").pack(anchor="w")
        body = ttk.Frame(f)
        body.pack(fill="both", expand=True, pady=10)

        # Size
        size_box = ttk.Labelframe(body, text="Size")
        size_box.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)
        self.size_var = tk.StringVar(value="M")
        for i, s in enumerate(["S","M","L"]):
            ttk.Radiobutton(size_box, text=f"{s}", value=s, variable=self.size_var, command=self._update_custom).grid(row=0, column=i, padx=6, pady=6)

        # Milk
        milk_box = ttk.Labelframe(body, text="Milk")
        milk_box.grid(row=0, column=1, sticky="nsew", padx=8, pady=8)
        self.milk_var = tk.StringVar(value="Dairy")
        for i, m in enumerate(["None","Dairy","Oat","Almond"]):
            ttk.Radiobutton(milk_box, text=m, value=m, variable=self.milk_var, command=self._update_custom).grid(row=0, column=i, padx=6, pady=6)

        # Sugar
        sugar_box = ttk.Labelframe(body, text="Sugar")
        sugar_box.grid(row=1, column=0, sticky="nsew", padx=8, pady=8)
        self.sugar_var = tk.IntVar(value=0)
        ttk.Scale(sugar_box, from_=0, to=3, orient="horizontal", command=lambda _=None: self._update_custom(), variable=self.sugar_var).pack(fill="x", padx=10, pady=10)
        ttk.Label(sugar_box, textvariable=tk.StringVar(value="0–3 tsp (optional)"), style="Sub.TLabel").pack()

        # Strength
        strong_box = ttk.Labelframe(body, text="Strength")
        strong_box.grid(row=1, column=1, sticky="nsew", padx=8, pady=8)
        self.strength_var = tk.IntVar(value=2)
        for i, s in enumerate([1,2,3]):
            ttk.Radiobutton(strong_box, text=str(s), value=s, variable=self.strength_var, command=self._update_custom).grid(row=0, column=i, padx=6, pady=6)

        # Extras
        extras_box = ttk.Labelframe(body, text="Extras")
        extras_box.grid(row=2, column=0, columnspan=2, sticky="nsew", padx=8, pady=8)
        self.extra_vars: Dict[str, tk.BooleanVar] = {}
        for i, k in enumerate(["Extra shot","Vanilla","Caramel","Hazelnut"]):
            var = tk.BooleanVar(value=False)
            self.extra_vars[k] = var
            ttk.Checkbutton(extras_box, text=f"{k}", variable=var, command=self._update_custom).grid(row=0, column=i, padx=6, pady=6)

        # Summary & price
        side = ttk.Frame(f)
        side.pack(fill="x")
        self.summary_var = tk.StringVar()
        self.price_var = tk.StringVar()
        ttk.Label(side, textvariable=self.summary_var, style="Sub.TLabel").pack(side="left")
        ttk.Label(side, textvariable=self.price_var, style="Price.TLabel").pack(side="right")

        nav = ttk.Frame(f)
        nav.pack(fill="x", pady=(8,0))
        ttk.Button(nav, text="Back", command=self._back).pack(side="left")
        ttk.Button(nav, text="Proceed to Payment", style="Primary.TButton", command=self._to_payment).pack(side="right")

        for c in range(2):
            body.grid_columnconfigure(c, weight=1)

    def _update_custom(self):
        extras = {k:v.get() for k,v in self.extra_vars.items()}
        self.core.set_customise(size=self.size_var.get(), milk=self.milk_var.get(), sugar=int(self.sugar_var.get()), strength=int(self.strength_var.get()), extras=extras)
        self._update_price()

    def _update_price(self):
        price = self.core.compute_price(self.core.order)
        o = self.core.order
        self.price_var.set(f"£{price/100:.2f}")
        parts = [o.base, f"Size {o.size}", o.milk, f"Sugar {o.sugar} tsp", f"Strength {o.strength}"]
        for k, v in o.extras.items():
            if v: parts.append(k)
        self.summary_var.set("  •  ".join(p for p in parts if p))

    def _to_payment(self):
        msg = self.core.confirm_and_pay()
        self.status.set(msg)
        if self.core.state == State.PAYMENT:
            self.show_frame("payment")
        else:
            # show warning inline
            self.status.set(msg)

    # --------------------- PAYMENT ---------------------
    def _build_payment(self):
        f = ttk.Frame(self.container)
        self.frames["payment"] = f
        ttk.Label(f, text="Payment", style="Title.TLabel").pack(anchor="w")

        top = ttk.Frame(f)
        top.pack(fill="x", pady=6)
        self.balance_var = tk.StringVar()
        ttk.Label(top, textvariable=self.balance_var, style="Mono.TLabel").pack(side="left")
        self.order_label = ttk.Label(top, text="", style="Sub.TLabel")
        self.order_label.pack(side="right")

        coins = ttk.Frame(f)
        coins.pack(side="left", fill="y", padx=6, pady=6)
        ttk.Label(coins, text="Insert coins/bills").pack(anchor="w")
        for c in self.core.accepted_denoms:
            ttk.Button(coins, text=f"£{c/100:.2f}", command=lambda v=c: self._insert(v)).pack(fill="x", pady=4)

        right = ttk.Frame(f)
        right.pack(fill="both", expand=True, padx=6, pady=6)
        # progress
        self.progress = ttk.Progressbar(right, maximum=100, length=520)
        self.progress.pack(pady=8)
        # actions
        act = ttk.Frame(right)
        act.pack(fill="x")
        ttk.Button(act, text="Back", command=self._back).pack(side="left")
        ttk.Button(act, text="Cancel / Refund", command=self._cancel).pack(side="right")
        # inventory
        self.inv_label2 = ttk.Label(right, text="", style="Mono.TLabel")
        self.inv_label2.pack(anchor="w", pady=(6,0))

    def _insert(self, cents: int):
        msg = self.core.insert(cents)
        self.status.set(msg)
        self._refresh_payment()
        if self.core.state == State.DISPENSING:
            self._simulate_dispense()

    # --------------------- common helpers ---------------------
    def _toggle_theme(self):
        self.theme = "light" if self.theme == "dark" else "dark"
        self.apply_theme(self.theme)

    def _toggle_oos(self):
        self.core.set_oos(not self.core.oos_flag)
        self.oos_btn.config(text=("Set In-Service" if self.core.oos_flag else "Set Out-of-Service"))

    def _restock(self):
        self.core.restock()
        self._refresh_inventory()

    def _cancel(self):
        self.status.set(self.core.cancel())
        self.show_frame("welcome")
        self._refresh_inventory()

    def _back(self):
        # simple back behavior by state
        if self.frames["payment"].winfo_ismapped():
            self.show_frame("customize")
            return
        if self.frames["customize"].winfo_ismapped():
            self.show_frame("select")
            return
        self.show_frame("welcome")

    def _refresh_inventory(self):
        inv = self.core.inventory
        txt = f"Water {inv['water']}ml | Beans {inv['beans']}g | Milk {inv['milk']}ml"
        if "inv_var" in self.__dict__:
            self.inv_var.set(txt)
        if "inv_label2" in self.__dict__:
            self.inv_label2.config(text=txt)

    def _refresh_payment(self):
        self.balance_var.set(f"Balance £{self.core.balance/100:.2f}")
        self.order_label.config(text=f"Total £{self.core.compute_price(self.core.order)/100:.2f}")

    def _simulate_dispense(self):
        self.progress['value'] = 0
        steps, delay = 24, 50
        def step(i):
            if i > steps:
                ok, msg, change = self.core.dispense()
                tail = f" Change £{change/100:.2f}." if change else ""
                self.status.set((msg or "Done.") + tail)
                self._refresh_inventory()
                self.show_frame("welcome")
                return
            self.progress['value'] = int(i/steps*100)
            self.after(delay, lambda: step(i+1))
        step(0)

# =============================== ENTRY ===============================
if __name__ == "__main__":
    app = WizardApp(CoffeeMachineCore())
    app.mainloop()
