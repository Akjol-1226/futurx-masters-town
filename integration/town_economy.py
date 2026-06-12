"""
Town Economy (MVP-1 ledger primitives)
=======================================
A small, self-contained state layer giving the town three economic primitives,
so masters operate under real constraints instead of pure role-play:

  * Token          — currency. Earn / spend / transfer. A ledger, not narrative.
  * Energy         — 0..100 action budget. Actions cost it; rest/food restores.
  * Knowledge Asset — tradable artifacts a master produces (a lecture, a poem,
                      a research note). Can be transferred / sold for Token.

This module ONLY owns the truth of economic state + a natural-language snippet
to inject into a master's decision/conversation prompt. It does NOT decide
behavior — the master reads its state and reasons in natural language.

Persistence: one JSON file per simulation. No external deps.

NOTE: wiring this snippet into the conversation/decision prompts (and tuning how
much it sways behavior) is deliberately deferred until MVP-0 has been validated
live — see RUNBOOK / project notes. This file is the verified primitive only.
"""

import json
import os
import threading

DEFAULT_TOKEN = 100
DEFAULT_ENERGY = 100
MAX_ENERGY = 100

_lock = threading.Lock()


class TownEconomy:
    def __init__(self, path):
        self.path = path
        self.state = {"personas": {}}
        self._load()

    # ---- persistence -------------------------------------------------------
    def _load(self):
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    self.state = json.load(f)
            except Exception:
                self.state = {"personas": {}}
        if "personas" not in self.state:
            self.state["personas"] = {}

    def _save(self):
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.state, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    def _p(self, name):
        """Get (creating if needed) a persona's economic record."""
        p = self.state["personas"].get(name)
        if p is None:
            p = {"token": DEFAULT_TOKEN, "energy": DEFAULT_ENERGY, "assets": []}
            self.state["personas"][name] = p
        # backfill missing keys for older files
        p.setdefault("token", DEFAULT_TOKEN)
        p.setdefault("energy", DEFAULT_ENERGY)
        p.setdefault("assets", [])
        return p

    def ensure(self, name, token=None, energy=None):
        with _lock:
            p = self._p(name)
            if token is not None:
                p["token"] = token
            if energy is not None:
                p["energy"] = energy
            self._save()

    # ---- token -------------------------------------------------------------
    def balance(self, name):
        with _lock:
            return self._p(name)["token"]

    def credit(self, name, amount):
        if amount < 0:
            raise ValueError("credit amount must be >= 0")
        with _lock:
            p = self._p(name)
            p["token"] += amount
            self._save()
            return p["token"]

    def debit(self, name, amount):
        """Spend tokens. Returns True if affordable (and applied), else False."""
        if amount < 0:
            raise ValueError("debit amount must be >= 0")
        with _lock:
            p = self._p(name)
            if p["token"] < amount:
                return False
            p["token"] -= amount
            self._save()
            return True

    def transfer(self, src, dst, amount):
        """Move tokens src->dst. Returns True on success, False if src can't afford."""
        if amount < 0:
            raise ValueError("transfer amount must be >= 0")
        with _lock:
            ps, pd = self._p(src), self._p(dst)
            if ps["token"] < amount:
                return False
            ps["token"] -= amount
            pd["token"] += amount
            self._save()
            return True

    # ---- energy ------------------------------------------------------------
    def energy(self, name):
        with _lock:
            return self._p(name)["energy"]

    def spend_energy(self, name, amount):
        """Returns True if enough energy (and applied), else False."""
        if amount < 0:
            raise ValueError("energy amount must be >= 0")
        with _lock:
            p = self._p(name)
            if p["energy"] < amount:
                return False
            p["energy"] -= amount
            self._save()
            return True

    def restore_energy(self, name, amount):
        with _lock:
            p = self._p(name)
            p["energy"] = min(MAX_ENERGY, p["energy"] + amount)
            self._save()
            return p["energy"]

    # ---- knowledge assets --------------------------------------------------
    def add_asset(self, name, title, kind="work", value=0):
        with _lock:
            p = self._p(name)
            asset = {"title": title, "kind": kind, "value": value}
            p["assets"].append(asset)
            self._save()
            return asset

    def assets(self, name):
        with _lock:
            return list(self._p(name)["assets"])

    def transfer_asset(self, src, dst, title):
        """Move the first asset matching title from src to dst. Returns asset or None."""
        with _lock:
            ps, pd = self._p(src), self._p(dst)
            for i, a in enumerate(ps["assets"]):
                if a.get("title") == title:
                    moved = ps["assets"].pop(i)
                    pd["assets"].append(moved)
                    self._save()
                    return moved
            return None

    def sell_asset(self, src, dst, title, price):
        """dst buys `title` from src for `price` tokens. Atomic: both or neither.
        Returns True on success."""
        with _lock:
            ps, pd = self._p(src), self._p(dst)
            idx = next((i for i, a in enumerate(ps["assets"])
                        if a.get("title") == title), None)
            if idx is None or pd["token"] < price:
                return False
            pd["token"] -= price
            ps["token"] += price
            ps["assets"].pop(idx)
            pd["assets"].append({"title": title, "kind": "bought", "value": price})
            self._save()
            return True

    # ---- prompt snippet ----------------------------------------------------
    def state_snippet(self, name):
        """Natural-language economic state to inject into a master's prompt."""
        with _lock:
            p = self._p(name)
        assets = "、".join(a["title"] for a in p["assets"]) or "（暂无）"
        return (
            f"你目前的经济状况：余额 {p['token']} Token，"
            f"精力 {p['energy']}/100，"
            f"拥有的知识产出：{assets}。"
            "做决定时请把这些约束考虑进去（精力不够要休息，想要的东西要付得起钱）。"
        )
