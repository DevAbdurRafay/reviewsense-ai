"""Quick smoke tests for api/index.py — run with:
   .venv/Scripts/python test_smoke.py
"""
import sys
sys.path.insert(0, '.')
from api.index import validate_text, _build

DEMOS = [
    ("Movie is good but not so good as the hype is created",                                                                                                        "neutral",  "neutral"),
    ("I waited three weeks for this custom birthday gift only for it to arrive completely shattered, and customer support just sent an automated reply.",            "negative", "angry"),
    ("It really hurts to see my favorite childhood restaurant close down after thirty years.",                                                                       "negative", "sad"),
    ("Finally found a burger spot in town that doesnt skimp on the cheese, 10/10 coming back every Friday.",                                                        "positive", "happy"),
    ("waited 50 mins for cold fries and the guy at the counter had major attitude when i asked for ketchup",                                                        "negative", "angry"),
]

REJECTS = [
    ("",                                   "too_short"),
    ("\u06cc\u06c1 \u067e\u0631\u0648\u0688\u06a9\u067d \u0628\u06c1\u062a \u0627\u0686\u06be\u0627 \u06c1\u06d2",  "non_english_script"),
    ("yeh product bohat acha hai",         "roman_urdu"),
    ("Ali Khan",                           "not_a_review"),
    ("asdfghjkl qwerty zxcvbn",           "not_english"),
    ("a" * 5001,                           "too_long"),
]

failures = 0

print("=== Demo review checks ===")
for text, exp_s, exp_e in DEMOS:
    r = _build(text, "bilstm")
    s = r["sentiment"]["label"]
    e = r["emotion"]["label"]
    ok = s == exp_s and e == exp_e
    status = "PASS" if ok else "FAIL"
    if not ok:
        failures += 1
    print(f"  [{status}] sentiment={s} (want {exp_s}), emotion={e} (want {exp_e})")
    print(f"         text: {text[:60]}")

print()
print("=== Validator rejection checks ===")
for text, exp_reason in REJECTS:
    v = validate_text(text)
    got_reason = v.get("reason")
    ok = not v["valid"] and got_reason == exp_reason
    status = "PASS" if ok else "FAIL"
    if not ok:
        failures += 1
    print(f"  [{status}] reason={got_reason} (want {exp_reason}): {repr(text[:30])}")

print()
print("=== Batch of 200 ===")
from api.index import api_batch
from pydantic import BaseModel
class _Req(BaseModel):
    texts: list
    model: str = "best"
texts200 = [f"This product is review number {i} and it was quite good overall." for i in range(200)]
req = _Req(texts=texts200)
result = api_batch(req)
agg = result["aggregates"]
ok = agg["total"] == 200
status = "PASS" if ok else "FAIL"
if not ok:
    failures += 1
print(f"  [{status}] batch of 200: total={agg['total']}, valid={agg['valid']}, rejected={agg['rejected']}")

print()
if failures == 0:
    print("All checks PASSED.")
else:
    print(f"{failures} check(s) FAILED.")
    sys.exit(1)
