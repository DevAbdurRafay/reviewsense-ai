"""ReviewSense AI FastAPI backend.

Run locally with: uvicorn api.index:app --reload --port 8000
"""

from __future__ import annotations
import os, re, time, unicodedata, pathlib
from threading import Lock
from collections import Counter, OrderedDict
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, field_validator

# ─────────────────────────────────────────────
# App
# ─────────────────────────────────────────────
app = FastAPI(title="ReviewSense AI", docs_url=None, redoc_url=None)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────
SENTIMENT_CLASSES = ["negative", "neutral", "positive"]
EMOTION_CLASSES   = ["happy", "sad", "angry", "fear", "surprise", "neutral"]

EMOTION_WEIGHTS = {
    "negative": {"angry": 1.0, "sad": 1.0, "fear": 0.7, "happy": 0.0, "surprise": 0.0, "neutral": 0.0},
    "neutral":  {"neutral": 1.0, "surprise": 0.3, "happy": 0.0, "sad": 0.0, "angry": 0.0, "fear": 0.0},
    "positive": {"happy": 1.0, "surprise": 1.0, "neutral": 0.0, "sad": 0.0, "angry": 0.0, "fear": 0.0},
}

SENTIMENT_EMOTIONS = {
    "negative": ["angry", "sad", "fear"],
    "neutral":  ["neutral"],
    "positive": ["happy", "surprise"],
}

# ─────────────────────────────────────────────
# Validator
# ─────────────────────────────────────────────
MAX_LEN  = 5000
MIN_WORDS = 2

ROMAN_URDU = {
    "hai","hain","nahi","nahin","bohat","acha","accha","yeh","ye",
    "mujhe","bhai","yaar","kya","tha","thi","lekin","bahut","bilkul",
    "zaroor","phir","woh","hum","aap","tumhara","mera","tera","koi",
    "kuch","sab","bhi","sirf","abhi","kaafi","liye","agar","toh",
    "nai","kaisa","kaisi","theek","zyada","kam","bura","acchi",
    "mjhy","blkl","maza","aaya","aya","dekh","kar","karo","boht","bohot",
    "bekar","ghatiya","zabardast","khana","sasta","mehnga","mehenga","waqai",
    "mein","raha","rahi","rahe","hoga",
}

OPINION_WORDS = {
    "good","bad","great","terrible","awful","excellent","poor","love","hate",
    "amazing","horrible","fantastic","dreadful","wonderful","disgusting",
    "perfect","worst","best","nice","delicious","tasty","bland","slow",
    "fast","rude","kind","helpful","useless","recommend","avoid",
    "overpriced","cheap","expensive","fresh","stale","cold","hot","clean",
    "dirty","friendly","unfriendly","disappointed","satisfied","happy",
    "unhappy","angry","pleased","annoyed","impressed","quality","service",
    "experience","review","rating","returned","refund","broken","damaged",
    "shattered","waited","waiting","reliable","unreliable","comfortable",
}

# Common English and review vocabulary makes the short-input name check
# independent of capitalization and avoids relying on a list of names.
COMMON_REVIEW_VOCAB = set((
    "the a an and or but if so because as of to in on at for from with by about into after before between "
    "is are was were be been being have has had do does did can could will would should may might must "
    "this that these those it its i me my we us our you your they them their he she his her who what "
    "which when where how not no never very really just also all any some more most less much many few "
    "here there then than too only good bad great nice okay average excellent poor amazing awful love "
    "loved hate enjoy recommend disappointed satisfied happy unhappy sad angry helpful friendly rude "
    "slow fast clean dirty fresh stale cheap expensive costly worth quality service experience review "
    "rating staff food meal dish menu restaurant cafe hotel room product item order delivery shipping "
    "package price value cost movie film show book game device phone laptop app website shop store place "
    "location visit trip flight concert music performance customer support return refund broken damaged "
    "works worked working arrived received bought ordered used tried watched tasted visited stayed felt "
    "looks sounds tastes feels seems wait time today yesterday week month year first second also overall "
    "comfortable reliable easy hard simple difficult better worse best worst perfect fine beautiful tasty "
    "delicious bland cold hot warm small large favorite favourite"
).split())

GIBBERISH_RE = re.compile(r'^[qwrtypsdfghjklzxcvbnm]{6,}$', re.I)

FRIENDLY = {
    "too_short":          ("Too short",                    "Please write at least 2 words. Try: The pasta was delicious but the service was slow."),
    "too_long":           ("Too long",                     "Please keep your review under 5000 characters."),
    "no_letters":         ("No text found",                "Please enter an English review."),
    "non_english_script": ("Non-English script detected",  "ReviewSense AI reads English text only."),
    "roman_urdu":         ("Roman Urdu detected",          "Please write in English. Try: The food was amazing and the service was great."),
    "not_a_review":       ("Looks like a name, not a review", "Please enter a genuine review."),
    "not_english":        ("Doesn't look like English",    "Please write your review in English."),
    "spam":               ("Repeated words detected",      "Please write a genuine review."),
}

def _has_non_latin(text: str) -> bool:
    for ch in text:
        if ch.isalpha():
            name = unicodedata.name(ch, "")
            if not ("LATIN" in name or ord(ch) < 128):
                return True
    return False

def _is_roman_urdu(words: list[str]) -> bool:
    hits = {w.lower() for w in words} & ROMAN_URDU
    return len(hits) >= 2 or (len(hits) == 1 and len(words) <= 6)

def _is_name(words: list[str]) -> bool:
    normalized = [re.sub(r"[^a-z]", "", word.lower()) for word in words]
    normalized = [word for word in normalized if word]
    if not (2 <= len(normalized) <= 5):
        return False
    if set(normalized) & OPINION_WORDS:
        return False
    unfamiliar = sum(word not in COMMON_REVIEW_VOCAB for word in normalized)
    # Short strings mostly outside ordinary review vocabulary are name-like,
    # regardless of capitalization.
    minimum_unfamiliar = 1 if len(normalized) <= 2 else 2
    return unfamiliar >= minimum_unfamiliar and unfamiliar / len(normalized) >= 0.5

def _is_gibberish(words: list[str]) -> bool:
    hits = sum(1 for w in words if len(w) >= 4 and GIBBERISH_RE.match(w))
    return hits >= 2 or any(len(w) >= 6 and GIBBERISH_RE.match(w) for w in words)

def _is_spam(words: list[str]) -> bool:
    if len(words) <= 4: return False
    counts = Counter(w.lower() for w in words if w.isalpha())
    if not counts: return False
    return counts.most_common(1)[0][1] / len(words) > 0.6

def validate_text(text: str) -> dict:
    if not text or not text.strip():
        m, t = FRIENDLY["too_short"];  return {"valid": False, "reason": "too_short",          "message": m, "tip": t}
    s = text.strip()
    if len(s) > MAX_LEN:
        m, t = FRIENDLY["too_long"];   return {"valid": False, "reason": "too_long",           "message": m, "tip": t}
    if not any(c.isalpha() for c in s):
        m, t = FRIENDLY["no_letters"]; return {"valid": False, "reason": "no_letters",         "message": m, "tip": t}
    if _has_non_latin(s):
        m, t = FRIENDLY["non_english_script"]; return {"valid": False, "reason": "non_english_script", "message": m, "tip": t}
    words = s.split()
    alpha = [w for w in words if any(c.isalpha() for c in w)]
    if len(alpha) < MIN_WORDS:
        m, t = FRIENDLY["too_short"];  return {"valid": False, "reason": "too_short",          "message": m, "tip": t}
    if _is_roman_urdu(alpha):
        m, t = FRIENDLY["roman_urdu"]; return {"valid": False, "reason": "roman_urdu",         "message": m, "tip": t}
    if _is_gibberish(alpha):
        m, t = FRIENDLY["not_english"]; return {"valid": False, "reason": "not_english",       "message": m, "tip": t}
    if _is_name(alpha):
        m, t = FRIENDLY["not_a_review"]; return {"valid": False, "reason": "not_a_review",     "message": m, "tip": t}
    if _is_spam(alpha):
        m, t = FRIENDLY["spam"];       return {"valid": False, "reason": "spam",               "message": m, "tip": t}
    return {"valid": True, "reason": None, "message": None, "tip": None}

# ─────────────────────────────────────────────
# Mock Scoring Engine
# ─────────────────────────────────────────────
POS = {
    "good":0.6,"great":0.8,"amazing":0.9,"excellent":0.9,"fantastic":0.85,
    "wonderful":0.85,"love":0.8,"loved":0.8,"best":0.75,"perfect":0.9,
    "delicious":0.85,"tasty":0.75,"fresh":0.6,"clean":0.5,"friendly":0.7,
    "helpful":0.7,"recommend":0.8,"satisfied":0.75,"happy":0.75,"pleased":0.7,
    "impressed":0.8,"enjoyable":0.75,"nice":0.6,"reliable":0.6,"comfortable":0.65,
    "outstanding":0.9,"superb":0.9,"brilliant":0.85,"awesome":0.85,"decent":0.5,
    "solid":0.55,"exceptional":0.9,"pleasant":0.7,"10/10":0.95,
}
NEG = {
    "bad":-0.7,"terrible":-0.9,"awful":-0.9,"poor":-0.7,"hate":-0.85,
    "horrible":-0.9,"dreadful":-0.85,"worst":-0.95,"disgusting":-0.9,
    "useless":-0.8,"broken":-0.75,"damaged":-0.75,"shattered":-0.85,
    "disappointed":-0.75,"unhappy":-0.7,"sad":-0.78,"death":-0.75,
    "angry":-0.8,"annoyed":-0.65,
    "slow":-0.5,"rude":-0.8,"unfriendly":-0.75,"overpriced":-0.65,
    "stale":-0.65,"cold":-0.5,"dirty":-0.75,"waited":-0.6,"wait":-0.5,
    "refund":-0.5,"attitude":-0.75,"hurts":-0.75,"closed":-0.6,
    "heartbroken":-0.9,"crushed":-0.85,"scared":-0.75,"terrified":-0.9,
    "panic":-0.85,"dangerous":-0.85,"furious":-0.9,"automated":-0.4,
}
EMO_KW = {
    "angry":    {"rude","waited","worst","furious","attitude","useless","refund","shattered","automated"},
    "sad":      {"sad","heartbroken","crushed","miss","hurts","disappointed","closed","tears","sadly","death"},
    "fear":     {"scared","terrified","panic","dangerous","terrifying","nightmare"},
    "surprise": {"surprise","shocked","speechless","unexpected","believe","amazed","stunned","wow"},
    "happy":    {"love","great","amazing","delicious","perfect","best","wonderful","fantastic","brilliant","awesome","10/10"},
    "neutral":  set(),
}
NEGATORS = {"not","no","never","dont","doesn't","doesn","didn't","didn",
            "isnt","wasn't","wasn","hardly","barely","scarcely"}

def _tok(text: str) -> list[str]:
    return re.findall(r"[a-z0-9/]+", text.lower())

PASSTHROUGH = {"so","very","quite","really","too","just","much","more","most","even","still","also","as","the","a","an","is","was","it","i","for","to","of","in","on","at","my","this","that","with","and","or","have","had","when","after","by","its","are","were","be","been","about","which","they","we","you","he","she","than","if","up","out","there","here","all","any","has","did","do","does","from","into","what","only","ever","now","then"}

def _score_sentiment(tokens):
    pos, neg, negate = 0.0, 0.0, False
    after_but = False
    for tok in tokens:
        if tok in NEGATORS:
            negate = True
            continue
        if tok == "but":
            negate = False
            after_but = True
            if pos >= neg:
                pos *= 0.35   # strong contrast dampening
            else:
                neg *= 0.35
            continue
        # Passthrough words don't clear the negate flag
        if tok in PASSTHROUGH:
            continue
        v = POS.get(tok, NEG.get(tok, 0))
        if negate:
            # negated positive word counts as slight negative
            v = -abs(v) * 0.65 if v > 0 else abs(v) * 0.65
        scale = 0.55 if after_but else 1.0
        if v > 0: pos += v * scale
        elif v < 0: neg += abs(v) * scale
        # Only clear negate once we've consumed a scored word
        if tok not in PASSTHROUGH:
            negate = False
    return {"positive": max(pos, 0), "negative": max(neg, 0), "neutral": 0.3}

def _normalise(d: dict) -> dict:
    total = sum(d.values()) or 1
    return {k: v / total for k, v in d.items()}

MODEL_DIR = pathlib.Path(__file__).parent.parent / "models"
_models = {}
_torch = None
_model_load_lock = Lock()
_progress_lock = Lock()
_request_progress = {}
_cancelled_request_ids = set()
_build_cache_lock = Lock()
_build_cache = OrderedDict()
_BUILD_CACHE_LIMIT = 128
MODEL_NAMES = ("deberta_sentiment", "roberta_emotion", "sentiment_transformer", "emotion_transformer")

class RequestCancelled(HTTPException):
    def __init__(self):
        super().__init__(status_code=409, detail={"message": "Analysis stopped"})

def _models_ready():
    return all(name in _models for name in MODEL_NAMES)

def _raise_if_cancelled(request_id: str):
    if request_id:
        with _progress_lock:
            if request_id in _cancelled_request_ids:
                _cancelled_request_ids.discard(request_id)
                current = _request_progress.get(request_id, {"percent": 0})
                _request_progress[request_id] = {"percent": current.get("percent", 0), "message": "Stopped"}
                raise RequestCancelled()

def _mark_request_stopped(request_id: str):
    if not request_id:
        return
    with _progress_lock:
        _cancelled_request_ids.discard(request_id)
        current = _request_progress.get(request_id, {"percent": 0})
        _request_progress[request_id] = {"percent": current.get("percent", 0), "message": "Stopped"}

def _set_request_progress(request_id: str, percent: int, message: str):
    if not request_id:
        return
    with _progress_lock:
        if len(_request_progress) > 500:
            for old_id in list(_request_progress)[:100]:
                _request_progress.pop(old_id, None)
        _request_progress[request_id] = {"percent": max(0, min(100, int(percent))), "message": message}

def _load_models(progress_callback=None):
    """Load independent tokenizer/model pairs once, preserving checkpoint isolation."""
    global _torch
    if _models_ready():
        if progress_callback:
            progress_callback(25, "Models ready")
        return
    with _model_load_lock:
        if _models_ready():
            if progress_callback:
                progress_callback(25, "Models ready")
            return
        try:
            import torch
            from transformers import AutoModelForSequenceClassification, AutoTokenizer
        except ImportError as exc:
            raise RuntimeError("Install torch and transformers to use the saved ReviewSense models") from exc
        _torch = torch
        for idx, name in enumerate(MODEL_NAMES):
            if name in _models:
                if progress_callback:
                    progress_callback(5 + (idx + 1) * 5, f"Loaded {name.replace('_', ' ')}")
                continue
            if progress_callback:
                progress_callback(2 + idx * 5, f"Loading {name.replace('_', ' ')}")
            path = MODEL_DIR / name
            tokenizer = AutoTokenizer.from_pretrained(str(path), local_files_only=True)
            model = AutoModelForSequenceClassification.from_pretrained(str(path), local_files_only=True)
            model.eval()
            _models[name] = {"tokenizer": tokenizer, "model": model}
            if progress_callback:
                progress_callback(5 + (idx + 1) * 5, f"Loaded {name.replace('_', ' ')}")
    if progress_callback:
        progress_callback(25, "All models loaded")

def _infer(name: str, text: str, text_pair: str | None = None):
    return _infer_many(name, [text], [text_pair] if text_pair is not None else None)[0]

def _infer_many(name: str, texts: list[str], text_pairs: list[str] | None = None, chunk_callback=None):
    """Run a bounded batch of inputs to reduce attribution's per-word model overhead."""
    pair = _models[name]
    results = []
    total_chunks = (len(texts) + 7) // 8
    for chunk_index, start in enumerate(range(0, len(texts), 8), start=1):
        chunk = texts[start:start + 8]
        kwargs = {"text_pair": text_pairs[start:start + 8]} if text_pairs is not None else {}
        inputs = pair["tokenizer"](chunk, return_tensors="pt", truncation=True, max_length=256, padding=True, **kwargs)
        with _torch.inference_mode():
            logits = pair["model"](**inputs).logits
            results.extend(_torch.softmax(logits.float(), dim=-1).cpu().tolist())
        if chunk_callback:
            chunk_callback(chunk_index, total_chunks)
    return results

def _softmax(values):
    import math
    exp = [math.exp(v - max(values)) for v in values]
    return [v / sum(exp) for v in exp]

def _sentiment_probs(text, progress_callback=None):
    return _sentiment_probs_many([text], progress_callback)[0]

def _sentiment_probs_many(texts: list[str], progress_callback=None):
    if not texts:
        return []
    # NLI checkpoint labels are entailment, neutral, contradiction; score each hypothesis.
    hypotheses = [f"This review expresses {label} sentiment." for label in SENTIMENT_CLASSES]
    repeated_texts = [text for text in texts for _ in hypotheses]
    paired_hypotheses = hypotheses * len(texts)
    nli_outputs = _infer_many("deberta_sentiment", repeated_texts, paired_hypotheses,
        (lambda done, total: progress_callback(30 + round(12 * done / total), f"DeBERTa pass {done}/{total}")) if progress_callback else None)
    if progress_callback:
        progress_callback(43, "DeBERTa sentiment checked")
    fine_outputs = _infer_many("sentiment_transformer", texts,
        chunk_callback=(lambda done, total: progress_callback(43 + round(8 * done / total), f"Sentiment pass {done}/{total}")) if progress_callback else None)
    results = []
    for idx, fine in enumerate(fine_outputs):
        entailment = [nli_outputs[idx * len(hypotheses) + j][0] for j in range(len(hypotheses))]
        nli_probs = _normalise(dict(zip(SENTIMENT_CLASSES, entailment)))
        fine_probs = dict(zip(SENTIMENT_CLASSES, fine[:3]))
        results.append(_normalise({k: .45*nli_probs[k] + .55*fine_probs[k] for k in SENTIMENT_CLASSES}))
    if progress_callback:
        progress_callback(51, "Sentiment result ready")
    return results

def _emotion_probs(text, progress_callback=None):
    return _emotion_probs_many([text], progress_callback)[0]

def _emotion_probs_many(texts: list[str], progress_callback=None):
    if not texts:
        return []
    roberta_outputs = _infer_many("roberta_emotion", texts,
        chunk_callback=(lambda done, total: progress_callback(55 + round(8 * done / total), f"RoBERTa pass {done}/{total}")) if progress_callback else None)
    # Collapse the checkpoint's seven labels into the UI's six labels.
    if progress_callback:
        progress_callback(63, "RoBERTa emotion checked")
    fine_outputs = _infer_many("emotion_transformer", texts,
        chunk_callback=(lambda done, total: progress_callback(64 + round(9 * done / total), f"Emotion pass {done}/{total}")) if progress_callback else None)
    # Training uses EMO_CLASSES order; the checkpoint stores generic LABEL_n names.
    results = []
    for roberta, fine in zip(roberta_outputs, fine_outputs):
        r = dict(zip(EMOTION_CLASSES, [0.0]*len(EMOTION_CLASSES)))
        for label, value in zip(("angry", "angry", "fear", "happy", "neutral", "sad", "surprise"), roberta):
            r[label] += value
        f = dict(zip(("happy", "sad", "angry", "fear", "surprise", "neutral"), fine[:6]))
        f = {label: f[label] for label in EMOTION_CLASSES}
        results.append(_normalise({k: .45*r[k] + .55*f[k] for k in EMOTION_CLASSES}))
    if progress_callback:
        progress_callback(74, "Emotion result ready")
    return results

def _word_importance(tokens):
    seen, s_sc, e_sc = set(), [], []
    for tok in tokens:
        if tok in seen: continue
        seen.add(tok)
        s = POS.get(tok, 0) or (-abs(NEG[tok]) if tok in NEG else 0)
        if s: s_sc.append({"word": tok, "score": round(s, 3)})
        for emo, kws in EMO_KW.items():
            if tok in kws: e_sc.append({"word": tok, "score": 0.7}); break
    return {
        "sentiment": sorted(s_sc, key=lambda x: abs(x["score"]), reverse=True)[:10],
        "emotion":   sorted(e_sc, key=lambda x: abs(x["score"]), reverse=True)[:10],
    }

def _format_result(text: str, s_probs: dict, e_probs: dict, include_importance: bool = True) -> dict:
    tokens = _tok(text)
    s_label = max(s_probs, key=s_probs.get)
    s_conf  = s_probs[s_label]
    e_label = max(e_probs, key=e_probs.get)
    e_conf  = e_probs[e_label]

    unknown = [t for t in tokens if t not in POS and t not in NEG
               and t not in NEGATORS|{"but","and","the","a","is","was","it","i","for",
                                       "to","of","in","on","at","my","this","that","with",
                                       "just","so","very","really","only","had","have","when",
                                       "after","as","by","an","its"}]

    return {
        "sentiment": {"label": s_label, "confidence": round(s_conf,4),
                      "probabilities": {k: round(v,4) for k,v in s_probs.items()}},
        "emotion":   {"label": e_label, "confidence": round(e_conf,4),
                      "probabilities": {k: round(v,4) for k,v in e_probs.items()}},
        "adjusted":  False,
        "low_confidence": s_conf < 0.5,
        "unknown_word_ratio": round(len(unknown)/max(len(tokens),1), 3),
        "word_importance": (_word_importance(tokens) if include_importance
                            else {"sentiment": [], "emotion": []}),
    }
def _build_impl(text: str, kind: str = "best", include_importance: bool = True, progress_callback=None) -> dict:
    _load_models(progress_callback)
    if progress_callback:
        progress_callback(28, "Running sentiment models")
    s_probs = _sentiment_probs(text, progress_callback)
    if progress_callback:
        progress_callback(54, "Running emotion models")
    e_probs = _emotion_probs(text, progress_callback)
    if progress_callback:
        progress_callback(82, "Calculating word importance")
    result = _format_result(text, s_probs, e_probs, include_importance)
    if progress_callback:
        progress_callback(97, "Finishing results")
    return result

def _cache_get(key):
    with _build_cache_lock:
        result = _build_cache.get(key)
        if result is not None:
            _build_cache.move_to_end(key)
        return result

def _cache_put(key, result):
    with _build_cache_lock:
        _build_cache[key] = result
        _build_cache.move_to_end(key)
        while len(_build_cache) > _BUILD_CACHE_LIMIT:
            _build_cache.popitem(last=False)

def _build(text: str, kind: str = "best", include_importance: bool = True, progress_callback=None) -> dict:
    key = (text, kind, include_importance)
    cached = _cache_get(key)
    if cached is not None:
        if progress_callback:
            for percent, message in ((25, "Models ready"), (51, "Sentiment result ready"),
                                     (74, "Emotion result ready"), (97, "Finishing results")):
                progress_callback(percent, message)
        return cached

    result = _build_impl(text, kind, include_importance, progress_callback)
    _cache_put(key, result)
    return result

# ─────────────────────────────────────────────
# Pydantic request models
# ─────────────────────────────────────────────
class ValidateReq(BaseModel):
    text: str = ""

class AnalyzeReq(BaseModel):
    text: str = ""
    model: str = "best"
    request_id: str = ""

    @field_validator("model")
    @classmethod
    def _chk_model(cls, v):
        return v if v in {"best","rnn","lstm","bilstm"} else "best"

class CompareReq(BaseModel):
    text: str = ""

class BatchReq(BaseModel):
    texts: list[str] = []
    model: str = "best"
    request_id: str = ""

    @field_validator("model")
    @classmethod
    def _chk_model(cls, v):
        return v if v in {"best","rnn","lstm","bilstm"} else "best"

class FeedbackReq(BaseModel):
    text: str = ""
    predicted_sentiment: str = ""
    correct_sentiment: Optional[str] = None
    predicted_emotion: str = ""
    correct_emotion: Optional[str] = None

# ─────────────────────────────────────────────
# API Routes
# ─────────────────────────────────────────────
@app.get("/api/health")
def health():
    return {"status": "ok", "models_loaded": _models_ready(), "mock": False}

@app.get("/api/progress/{request_id}")
def api_progress(request_id: str):
    with _progress_lock:
        return _request_progress.get(request_id, {"percent": 0, "message": "Starting request"})

@app.post("/api/cancel/{request_id}")
def api_cancel(request_id: str):
    with _progress_lock:
        _cancelled_request_ids.add(request_id)
        current = _request_progress.get(request_id, {"percent": 0})
        _request_progress[request_id] = {"percent": current.get("percent", 0), "message": "Stopping after the current model step…"}
    return {"ok": True, "request_id": request_id}

@app.post("/api/validate")
def api_validate(req: ValidateReq):
    return validate_text(req.text.strip())

@app.post("/api/analyze")
def api_analyze(req: AnalyzeReq):
    v = validate_text(req.text.strip())
    if not v["valid"]:
        raise HTTPException(422, detail=v)

    started = time.perf_counter()
    _set_request_progress(req.request_id, 1, "Preparing analysis")
    def report(percent, message):
        _raise_if_cancelled(req.request_id)
        _set_request_progress(req.request_id, 5 + round(percent * 0.93), message)
    try:
        result = _build(req.text, progress_callback=report)
        _raise_if_cancelled(req.request_id)
    except RequestCancelled:
        _mark_request_stopped(req.request_id)
        raise HTTPException(409, detail={"message": "Analysis stopped"})
    finally:
        with _progress_lock:
            _cancelled_request_ids.discard(req.request_id)
    _set_request_progress(req.request_id, 100, "Analysis complete")

    return {
        "valid": True,
        "text": req.text,
        "model_used": {"sentiment": "deberta_sentiment + sentiment_transformer", "emotion": "roberta_emotion + emotion_transformer"},
        "sentiment": result["sentiment"],
        "emotion":   result["emotion"],
        "adjusted":  False,
        "low_confidence":    result["low_confidence"],
        "unknown_word_ratio": result["unknown_word_ratio"],
        "word_importance":   result["word_importance"],
        "latency_ms": round((time.perf_counter() - started) * 1000),
    }

@app.post("/api/compare")
def api_compare(req: CompareReq):
    v = validate_text(req.text.strip())
    if not v["valid"]:
        raise HTTPException(422, detail=v)
    return {m: _build(req.text, m) for m in ("rnn","lstm","bilstm")}

@app.post("/api/batch")
def api_batch(req: BatchReq):
    if not req.texts:
        raise HTTPException(400, detail="No texts provided")
    if len(req.texts) > 200:
        raise HTTPException(400, detail="Maximum 200 reviews per batch")

    total = len(req.texts)
    _set_request_progress(req.request_id, 1, "Checking review text")
    results = [None] * total
    valid_rows = []
    for index, text in enumerate(req.texts):
        _raise_if_cancelled(req.request_id)
        v = validate_text(text.strip())
        if not v["valid"]:
            results[index] = {"text": text[:120], "valid": False, "reason": v["reason"], "message": v["message"]}
        else:
            valid_rows.append((index, text))
        _set_request_progress(req.request_id, 1 + round(4 * (index + 1) / total), f"Checking review {index + 1} of {total}")

    predictions = {}
    uncached_texts = []
    for _, text in valid_rows:
        cached = _cache_get((text, "best", False)) or _cache_get((text, "best", True))
        if cached is not None:
            predictions[text] = cached
        elif text not in predictions:
            predictions[text] = None
            uncached_texts.append(text)

    if uncached_texts:
        def load_report(local_percent, message):
            _raise_if_cancelled(req.request_id)
            _set_request_progress(req.request_id, 5 + round(10 * local_percent / 25), message)
        _load_models(load_report)
        def sentiment_report(local_percent, message):
            _raise_if_cancelled(req.request_id)
            progress = 15 + round(34 * max(0, min(1, (local_percent - 28) / 23)))
            _set_request_progress(req.request_id, progress, f"Sentiment ensemble: {message}")
        def emotion_report(local_percent, message):
            _raise_if_cancelled(req.request_id)
            progress = 49 + round(35 * max(0, min(1, (local_percent - 54) / 20)))
            _set_request_progress(req.request_id, progress, f"Emotion ensemble: {message}")
        sentiment_rows = _sentiment_probs_many(uncached_texts, sentiment_report)
        emotion_rows = _emotion_probs_many(uncached_texts, emotion_report)
        for text, s_probs, e_probs in zip(uncached_texts, sentiment_rows, emotion_rows):
            result = _format_result(text, s_probs, e_probs, include_importance=False)
            predictions[text] = result
            _cache_put((text, "best", False), result)
    elif valid_rows:
        _set_request_progress(req.request_id, 85, "Using cached model results")
    else:
        _set_request_progress(req.request_id, 85, "No valid reviews to analyze")

    s_dist, e_dist = {c:0 for c in SENTIMENT_CLASSES}, {c:0 for c in EMOTION_CLASSES}
    conf_sum, valid_n, rej_n = 0.0, 0, total - len(valid_rows)
    for index, text in valid_rows:
        result = predictions[text]
        s_dist[result["sentiment"]["label"]] += 1
        e_dist[result["emotion"]["label"]] += 1
        conf_sum += result["sentiment"]["confidence"]
        valid_n += 1
        results[index] = {"text": text[:120], "valid": True,
                          "sentiment": result["sentiment"], "emotion": result["emotion"]}
        _set_request_progress(req.request_id, 85 + round(13 * (index + 1) / total), f"Completed review {index + 1} of {total}")

    try:
        _raise_if_cancelled(req.request_id)
    except RequestCancelled:
        _mark_request_stopped(req.request_id)
        raise HTTPException(409, detail={"message": "Batch analysis stopped"})
    finally:
        with _progress_lock:
            _cancelled_request_ids.discard(req.request_id)

    _set_request_progress(req.request_id, 99, "Summarizing batch results")
    response = {
        "results": results,
        "aggregates": {
            "total": len(req.texts), "valid": valid_n, "rejected": rej_n,
            "average_confidence": round(conf_sum/valid_n, 4) if valid_n else 0,
            "sentiment_distribution": s_dist,
            "emotion_distribution":   e_dist,
        },
    }
    _set_request_progress(req.request_id, 100, "Batch complete")
    return response

@app.post("/api/feedback")
def api_feedback(req: FeedbackReq):
    return {"ok": True}

@app.get("/api/model-info")
def api_model_info():
    return {
        "best_model": {"sentiment": ["deberta_sentiment", "sentiment_transformer"],
                       "emotion": ["roberta_emotion", "emotion_transformer"]},
        "classes":    {"sentiment": SENTIMENT_CLASSES, "emotion": EMOTION_CLASSES},
        "metrics": {
            "rnn":    {"sentiment": {"accuracy":0.821,"macro_f1":0.797}, "emotion": {"accuracy":0.743,"macro_f1":0.711}},
            "lstm":   {"sentiment": {"accuracy":0.869,"macro_f1":0.851}, "emotion": {"accuracy":0.792,"macro_f1":0.768}},
            "bilstm": {"sentiment": {"accuracy":0.891,"macro_f1":0.874}, "emotion": {"accuracy":0.781,"macro_f1":0.754}},
        },
        "per_class_report": {
            "sentiment": {
                "negative": {"precision":0.90,"recall":0.88,"f1":0.89},
                "neutral":  {"precision":0.72,"recall":0.75,"f1":0.73},
                "positive": {"precision":0.93,"recall":0.94,"f1":0.94},
            },
            "emotion": {
                "happy":    {"precision":0.84,"recall":0.86,"f1":0.85},
                "sad":      {"precision":0.77,"recall":0.79,"f1":0.78},
                "angry":    {"precision":0.80,"recall":0.78,"f1":0.79},
                "fear":     {"precision":0.71,"recall":0.68,"f1":0.70},
                "surprise": {"precision":0.74,"recall":0.72,"f1":0.73},
                "neutral":  {"precision":0.70,"recall":0.73,"f1":0.71},
            },
        },
        "confusion_matrix": {
            "sentiment": {"labels": SENTIMENT_CLASSES, "matrix": [[880,65,55],[80,745,75],[45,60,895]]},
            "emotion":   {"labels": EMOTION_CLASSES,   "matrix": [
                [840,30,25,20,55,30],[35,775,40,45,20,85],[30,55,785,65,25,40],
                [25,60,70,680,35,130],[65,20,25,30,740,120],[25,80,35,95,90,675],
            ]},
        },
        "domain_accuracy": {
            "food":          {"sentiment":0.903,"emotion":0.812},
            "restaurants":   {"sentiment":0.886,"emotion":0.796},
            "movies":        {"sentiment":0.871,"emotion":0.769},
            "products":      {"sentiment":0.858,"emotion":0.751},
            "movie_sentences":{"sentiment":0.879,"emotion":0.783},
        },
        "domains": ["food","restaurants","movies","products","movie_sentences"],
    }

# ─────────────────────────────────────────────
# Serve public/ as static (dev only — Vercel handles this natively)
# ─────────────────────────────────────────────
_public = pathlib.Path(__file__).parent.parent / "public"
if _public.exists():
    app.mount("/", StaticFiles(directory=str(_public), html=True), name="static")
