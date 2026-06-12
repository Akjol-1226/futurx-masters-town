"""
Dry-run test for town_economy — no network, no engine. Verifies ledger
correctness: token transfer (incl. insufficient funds), energy clamp,
atomic asset sale, persistence round-trip, prompt snippet.

Run:  python3 integration/test_economy_dryrun.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(HERE, "..", "generative_agents", "reverie", "backend_server")
sys.path.insert(0, BACKEND)

from town_economy import TownEconomy, DEFAULT_TOKEN, MAX_ENERGY


def check(label, got, expect):
    ok = got == expect
    print(f"  [{'OK' if ok else 'FAIL'}] {label}: {got!r}")
    assert ok, f"{label}: expected {expect!r}, got {got!r}"


tmp = tempfile.mktemp(suffix=".json")
econ = TownEconomy(tmp)

print("== defaults ==")
check("new persona default token", econ.balance("Isabella Rodriguez"), DEFAULT_TOKEN)
check("new persona default energy", econ.energy("Isabella Rodriguez"), MAX_ENERGY)

print("== token ops ==")
check("credit", econ.credit("Isabella Rodriguez", 50), 150)
check("debit affordable", econ.debit("Isabella Rodriguez", 30), True)
check("balance after debit", econ.balance("Isabella Rodriguez"), 120)
check("debit unaffordable rejected", econ.debit("Isabella Rodriguez", 9999), False)
check("balance unchanged after failed debit", econ.balance("Isabella Rodriguez"), 120)

print("== transfer ==")
econ.ensure("Klaus Mueller", token=100)
check("transfer ok", econ.transfer("Isabella Rodriguez", "Klaus Mueller", 20), True)
check("src after transfer", econ.balance("Isabella Rodriguez"), 100)
check("dst after transfer", econ.balance("Klaus Mueller"), 120)
check("transfer beyond balance rejected", econ.transfer("Isabella Rodriguez", "Klaus Mueller", 9999), False)

print("== energy ==")
check("spend energy ok", econ.spend_energy("Klaus Mueller", 40), True)
check("energy after spend", econ.energy("Klaus Mueller"), 60)
check("spend beyond rejected", econ.spend_energy("Klaus Mueller", 999), False)
check("restore clamps at MAX", econ.restore_energy("Klaus Mueller", 999), MAX_ENERGY)

print("== knowledge assets + atomic sale ==")
econ.add_asset("Klaus Mueller", "鸦片贸易与内陆信贷章节", kind="research")
check("asset added", [a["title"] for a in econ.assets("Klaus Mueller")],
      ["鸦片贸易与内陆信贷章节"])
# Isabella buys it for 80
ok = econ.sell_asset("Klaus Mueller", "Isabella Rodriguez", "鸦片贸易与内陆信贷章节", 80)
check("sale succeeds", ok, True)
check("seller gained tokens", econ.balance("Klaus Mueller"), 200)   # 120 + 80
check("buyer paid tokens", econ.balance("Isabella Rodriguez"), 20)  # 100 - 80
check("asset left seller", [a["title"] for a in econ.assets("Klaus Mueller")], [])
check("asset reached buyer", [a["title"] for a in econ.assets("Isabella Rodriguez")],
      ["鸦片贸易与内陆信贷章节"])
# unaffordable sale is atomic (no partial state change)
econ.add_asset("Maria Lopez", "一首关于咖啡馆的诗")
before = econ.balance("Isabella Rodriguez")
check("unaffordable sale rejected", econ.sell_asset("Maria Lopez", "Isabella Rodriguez",
      "一首关于咖啡馆的诗", 9999), False)
check("buyer balance unchanged (atomic)", econ.balance("Isabella Rodriguez"), before)
check("asset still with seller (atomic)", [a["title"] for a in econ.assets("Maria Lopez")],
      ["一首关于咖啡馆的诗"])

print("== persistence round-trip ==")
econ2 = TownEconomy(tmp)
check("reloaded seller balance", econ2.balance("Klaus Mueller"), 200)
check("reloaded buyer asset", [a["title"] for a in econ2.assets("Isabella Rodriguez")],
      ["鸦片贸易与内陆信贷章节"])

print("== prompt snippet ==")
snip = econ2.state_snippet("Isabella Rodriguez")
assert "20 Token" in snip and "鸦片贸易与内陆信贷章节" in snip
print(f"  [OK] snippet: {snip}")

os.remove(tmp)
print("\nALL ECONOMY DRY-RUN CHECKS PASSED ✅")
