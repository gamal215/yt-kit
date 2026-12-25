#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ytkit.py — عدة يوتيوب بالعربي (نسخة قناة جمال أيمن)

مبنية على youtube-agent-skill (github.com/Jakeschincariol/youtube-agent-skill, MIT)
ومعاد كتابة كل حاجة فيها للعربية: صيغ الهوك، فحص العنوان والثامبنيل كوحدة،
الفصول من الترانسكريبت، وقراءة تصدير الـretention.

الأوامر:
  python3 ytkit.py formulas
  python3 ytkit.py hook --hook "أول ١٥ ثانية"
  python3 ytkit.py hook --file hooks.txt
  python3 ytkit.py package --title "العنوان" --thumb "نص الثامبنيل"
  python3 ytkit.py package --titles titles.txt --thumb "نص الثامبنيل"
  python3 ytkit.py chapters transcript.srt --target 6
  python3 ytkit.py chapters script.txt --duration 600      # تقدير قبل التصوير
  python3 ytkit.py retention retention.csv --duration 600 --transcript transcript.srt
  python3 ytkit.py audit --title "..." --thumb "..." [--hook "..."] [--file transcript.srt]

كل الأوامر بتقبل --json لو محتاج مخرجات للبرمجة.
بدون مكتبات، بايثون ٣ بس.
"""

import csv, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
FORMULAS_FILE = os.path.join(HERE, "hooks-ar.json")

# ───────────────────────── تطبيع عربي ─────────────────────────
_TASHKEEL = re.compile("[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
AR = "\u0621-\u063A\u0641-\u064A\u066E-\u06D3"          # حروف عربية (بدون علامات)
DIGMAP = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٪", "01234567890123456789%")


def unify(s):
    """شيل التشكيل والتطويل ووحّد الهمزات والألف والياء والتاء المربوطة."""
    s = _TASHKEEL.sub("", s)
    s = re.sub("[أإآٱ]", "ا", s)
    return s.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")


def norm(s):
    """التطبيع + أرقام عربية→لاتينية + حروف صغيرة."""
    return unify(s).translate(DIGMAP).lower()


def toks(s):
    return re.findall("[" + AR + "0-9A-Za-z']+", norm(s))


def W(word):
    """حدود كلمة عربية (بايثون \\b بتشتغل، بس دي أضمن مع علامات الترقيم)."""
    return "(?<![" + AR + "])" + re.escape(norm(word)) + "(?![" + AR + "])"


def anyof(words):
    return "(?:" + "|".join(W(w) for w in words) + ")"


# ───────────────────────── قوائم عربية ─────────────────────────
STOP = set("""في من علي عن الي الى مع هذا هذه ذلك تلك التي الذي اللي هو هي هم هما احنا انا انت انتم
كل بعض بعد قبل بين حتي لكن او ثم قد كان كانت يكون تكون لما ما لا لم لن ان ال ضمير الف انه انها
ايضا كذلك هناك هنا الان دي ده دا كده زي ولا مش هوما ليه عشان يعني بس جدا اوي قوي هو اول اكتر
واحد واحدة تاني تانية كلش كلو اكثر اقل نفس غير ذات ذو عند لدي عليه عليها فيه فيها منه منها اليه
اليها به بها له لها""".split())

VAGUE = set("""مذهل خارق اسطوري سر اسرار افضل اقوي اسرع اضخم حصري كامل شامل نهائي مفاجاه صادم
ممنوع مرعب رهيب ضخم عملاق جبار مثير لايصدق جنون خيالي تاريخي اسطوره الاسطوره الافضل الاقوي
عظيم مبدع مبتكر ثوري غير_متوقع كل_حاجه كل_شيء""".split())

FILLER = set("""بصراحه بجد فعلا طبعا اكيد يعني خالص جدا شويه النهارده دلوقتي الفيديو الفيديوهات
القناه اشترك اشتركوا سلام اهلا مرحبا ياجماعه ياجماعة تمام ماشي""".split())

SECOND = set("""انت انتي انتم عندك عندكم ليك لك ليكي بيك فيك عليك عليكي معاك معاكم بتاعك بتاعتك
بتاعكم شوف شوفي خليك خليكي جرب جربي تقدر تقدري هتقدر هتقدري تنسي هتنسي بتعمل تعمل هتعمل
مستنيك مستنياك عايزك محتاجك دنيتك حياتك شغلك مشروعك قناتك جمهورك وقتك فلوسك اسمك بيتك قلمك
كتابك نفسك راسك دماغك""".split())

K_EXCEPT = set("كذلك هناك هنالك مبارك مشترك ملك اليك لديك فيك""".split())

STAKE = set("""خسر خساره خسرت ضيع ضاع ضيعت فشل فاشل فشلت خطر مخاطر ممنوع بلاش توقف وقفت غلط غلطه
غلطات اخطاء نهايه مات موت ظلام ثمن تمن دفع تدفع حسابك اخر اخيره تندم تعب سنين عمري وقتك فلوسك
مش_هتقدر قبل_ما من_غير سرق يسرق سرقه فقد يفتقد افتقد ذكري نسيان يتنسي اتشال محا يمحو مسح
وحد لوحده غريب ظلم حبس قيد سلسله دمعه وجع تعب سنين عمري حلمك حلمه اسمك اسمه""".split())

CURIOSITY = set("""ليه لماذا ازاي كيف ايه ماذا مين امتي فين السبب لكن بس غير محدش اغلب معظم الحقيقه
الفرق في_حين عكس ولا""".split())

CLOSED = ["عشان", "لان", "يعني", "السبب هو", "بسبب", "وده اللي"]

def strip_al(t):
    return t[2:] if t.startswith("ال") and len(t) > 4 else t


def stems(tok):
    """جذوع تقريبية: ال التعريف، بي/بت/هت المصرية، وواو/ياء النهاية."""
    out = {tok, strip_al(tok)}
    b = strip_al(tok)
    for pre in ("بي", "بت", "هت", "هن", "من", "ال"):
        if b.startswith(pre) and len(b) - len(pre) >= 3:
            out.add(b[len(pre):])
    for x in list(out):
        for suf in ("ها", "هم", "كم", "نا", "ين", "ون", "ات", "ه", "ت", "ي", "ا", "و"):
            if x.endswith(suf) and len(x) - len(suf) >= 3:
                out.add(x[:-len(suf)])
    return out


def hit(tok, S):
    """مطابقة عربية: بتتجاوز «ال» والتصريف (خسر/خسرت/خساره، بيسرق/سرق)."""
    st = stems(tok)
    for x in st:
        if x in S:
            return True
    for w in S:
        if len(w) < 3:
            continue
        for x in st:
            if len(x) >= 3 and (x.startswith(w) or w.startswith(x) and len(x) >= 4):
                return True
    return False


CONCRETE = re.compile(
    r"\d[\d,.]*\s*(%|في الميه|في المايه)?"
    r"|(مليون|مليار|تريليون|الف|ملايين|مليارات|الاف)"
    r"|(ال)?(قرن|سنه|عام|شهر|اسبوع|يوم|ساعه|دقيقه|ثانيه|ثواني|دقايق|ساعات)"
    r"|(19|20)\d{2}|1[34]\d{2}\s*(هـ|ه)?"
)

# ───────────────────────── الهوك ─────────────────────────
def specificity(t):
    tk = toks(t)
    if not tk:
        return 0
    nums = len(CONCRETE.findall(norm(t)))
    vague = sum(1 for x in tk if hit(x, VAGUE))
    filler = sum(1 for x in tk if hit(x, FILLER))
    s = 40 + nums * 22 - vague * 16 - filler * 5
    # مفيش حروف كابيتال في العربي، فمفيش إشارة لأسماء العلم. بنعوّض:
    # اسم بين «» أو رقم مكتوب بالحروف أو كلمة لاتينية = إشارة تخصيص.
    if re.search("[\u00AB\u00BB\"\u201C\u201D]", t):
        s += 8
    if re.search(r"[A-Za-z]{3,}", t):
        s += 8
    return max(0, min(100, s))


def address(t):
    tk = toks(t)
    hits = 0.0
    for x in tk:
        if hit(x, SECOND):
            hits += 1
        elif len(x) >= 4 and x.endswith("ك") and x not in STOP and x not in K_EXCEPT:
            hits += 0.5
    first = 30 if any(hit(x, SECOND) for x in tk[:6]) else 0
    return max(0, min(100, round(26 + hits * 20 + first)))


def stakes(t):
    tk = toks(t)
    n = sum(1 for x in tk if hit(x, STAKE))
    n += 1 if re.search(anyof(["مش هتقدر", "هتندم", "مش هتعرف"]), norm(t)) else 0
    return max(0, min(100, 22 + n * 26 + (14 if CONCRETE.search(norm(t)) else 0)))


def curiosity(t):
    nt = norm(t)
    tk = toks(t)
    n = sum(1 for x in tk if hit(x, CURIOSITY))
    q = 18 if nt.strip().endswith("؟") else 0
    closed = -18 if any(k in nt for k in CLOSED) else 0
    return max(0, min(100, 24 + n * 17 + q + closed))


def brevity(t):
    n = len(toks(t))
    if n == 0:
        return 0
    # العربي أطول في الكلمة من الإنجليزي: ٦–٢٠ كلمة = نفس واحد في أول ١٠ ثواني
    if 6 <= n <= 20:
        return 100
    if n < 6:
        return max(30, 100 - (6 - n) * 11)
    return max(10, 100 - (n - 20) * 7)


PROPS = [("SPECIFICITY", "التخصيص", specificity),
         ("ADDRESS", "المخاطبة", address),
         ("STAKES", "الرهان", stakes),
         ("CURIOSITY", "الفضول", curiosity),
         ("BREVITY", "الاختصار", brevity)]

FIX = {
    "SPECIFICITY": "بدّل صفة برقم أو اسم أو تاريخ",
    "ADDRESS": "قول «انت» في أول ست كلمات",
    "STAKES": "قول إيه اللي بيخسره لو كمّل بالطريقة دي",
    "CURIOSITY": "اشطب النص اللي بيجاوب على السؤال بنفسه",
    "BREVITY": "٦ لـ٢٠ كلمة. اقراها بصوتك وقف عند آخر نفس",
}


def load_formulas():
    try:
        with open(FORMULAS_FILE, encoding="utf-8") as fh:
            return json.load(fh)["hooks"]
    except Exception:
        return []


def classify(t):
    nt = norm(t)
    best, hits = None, 0
    for f in load_formulas():
        n = 0
        for p in f.get("match", []):
            try:
                if re.search(p, nt):
                    n += 1
            except re.error:
                pass
        if n > hits:
            best, hits = f, n
    return (best["name"] if best else "بدون صيغة"), hits


def band(v):
    return "قوي" if v >= 72 else "مقبول" if v >= 55 else "ضعيف"


def score_hook(t):
    parts = {label: fn(t) for _, label, fn in PROPS}
    vals = list(parts.values())
    verdict = round(0.6 * (sum(vals) / len(vals)) + 0.4 * min(vals))
    name, hits = classify(t)
    return {"hook": t.strip(), "properties": parts, "verdict": verdict,
            "band": band(verdict), "formula": name, "matched": hits}


def show_hook(r):
    t = r["hook"]
    print("\n  " + t)
    print("  " + "-" * min(70, max(20, len(t))))
    for k, v in r["properties"].items():
        print("    %-10s %3d  %s" % (k, v, "#" * (v // 5)))
    print("    %-10s %3d  %s" % ("الحكم", r["verdict"], r["band"]))
    extra = ("  (%d نمط اتطابق)" % r["matched"]) if r["matched"] else "  (مفيش صيغة اتطابقت — ده غالبًا ملخص مش هوك)"
    print("    %-10s %s%s" % ("الصيغة", r["formula"], extra))
    low = min(r["properties"], key=r["properties"].get)
    print("    %-10s %s — %s" % ("أضعف حاجة", low, FIX[[p for p in PROPS if p[1] == low][0][0]]))


def cmd_hook(a):
    as_json = "--json" in a
    a = [x for x in a if x != "--json"]
    if "--hook" in a:
        lines = [a[a.index("--hook") + 1]]
    elif "--file" in a:
        lines = [l for l in open(a[a.index("--file") + 1], encoding="utf-8").read().splitlines() if l.strip()]
    else:
        print(__doc__)
        return 1
    rows = [score_hook(t) for t in lines]
    rows.sort(key=lambda r: -r["verdict"])
    if as_json:
        print(json.dumps([{k: v for k, v in r.items() if k != "matched"} for r in rows], ensure_ascii=False, indent=1))
        return 0
    for r in rows:
        show_hook(r)
    if len(rows) > 1:
        print("\n  الفايز: %s  (%d، %s)\n" % (rows[0]["hook"], rows[0]["verdict"], rows[0]["band"]))
    print("  ملاحظة: السكور ده مقياس لغوي مش تنبؤ. الأصلي متعاير على ٧٤ هوك إنجليزي،\n"
          "  والنسخة العربي دي مش متعايرة على داتا. رقم واطي = بص تاني، رقم عالي = مش وعد.\n")
    return 0


def cmd_formulas(a):
    fs = load_formulas()
    if "--json" in a:
        print(json.dumps(fs, ensure_ascii=False, indent=1))
        return 0
    print("\n  %d صيغة هوك\n" % len(fs))
    for i, f in enumerate(fs, 1):
        print("  %2d. %s" % (i, f["name"]))
        print("      الشكل: %s" % f["shape"])
        print("      مثال: %s" % f["example"])
        print("      بتفشل لما: %s\n" % f["fails_when"])
    return 0


# ───────────────────────── العنوان + الثامبنيل ─────────────────────────
DESKTOP, MOBILE, HARD = 60, 40, 100


def pkg_check(title, thumb=None):
    t = title.strip()
    n = len(t)
    issues, good = [], []

    if n > HARD:
        issues.append(("الطول", "%d حرف — حد يوتيوب الصلب %d" % (n, HARD)))
    elif n > DESKTOP:
        issues.append(("الطول", "%d حرف — بحث الكمبيوتر بيقطع عند %d" % (n, DESKTOP)))
    else:
        good.append("%d حرف، جوه حد %d" % (n, DESKTOP))

    if n > MOBILE:
        cut = t[:MOBILE]
        cut = cut.rsplit(" ", 1)[0] if " " in cut else cut
        issues.append(("الموبايل", 'في الموبايل هيظهر: «%s…» — اتأكد إن الموضوع لسه باين' % cut))

    shout = re.findall(r"[!]{2,}|[؟]{2,}|ـ{3,}", t)
    if shout:
        issues.append(("صراخ", "%d علامة تكرار (%s) — دي بتبان سبام في الفيد" % (len(shout), " ".join(shout[:3]))))
    emoji = re.findall("[\U0001F300-\U0001FAFF\u2600-\u27BF]", t)
    if len(emoji) > 2:
        issues.append(("إيموجي", "%d إيموجي في العنوان — اتنين الحد الأقصى" % len(emoji)))

    tk = toks(t)
    vague = sorted({x for x in tk if hit(x, VAGUE)})
    if vague:
        issues.append(("مطاط", "%s — بدّلها برقم أو اسم أو تاريخ" % "، ".join(vague)))

    nums = re.findall(r"\d[\d,.]*%?", norm(t))
    if nums:
        good.append("فيه رقم (%s)" % "، ".join(nums[:3]))
    elif re.search(r"(19|20)\d{2}|1[34]\d{2}", norm(t)):
        good.append("فيه تاريخ")
    elif CONCRETE.search(norm(t)):
        good.append("فيه مقدار بالكلام (مليون/ألف/سنة) — الرقم الصريح أقوى")
    else:
        issues.append(("بدون رقم", "مفيش رقم ولا تاريخ ولا اسم — أسهل إصلاح مفرد"))

    if t.strip().endswith("؟"):
        good.append("سؤال مفتوح في العنوان")

    head = [x for x in tk[:3] if x not in STOP]
    if not head:
        issues.append(("البداية", "أول تلات كلمات كلهم حشو — قدّم الموضوع"))

    brand = re.search(r"[|\-\u2013\u2014]\s*(جمال أيمن|جمال|جيمي)\s*$", t)
    if brand:
        issues.append(("ذيل القناة", "العنوان بينتهي باسم القناة — بياكل من مساحة الموبايل ومش بيزوّد نقرة"))

    if thumb:
        tw = set(toks(t)) - STOP
        hw = set(toks(thumb)) - STOP
        shared = tw & hw
        if shared:
            issues.append(("تكرار", "الثامبنيل بيكرر العنوان في: %s — الثامبنيل يقول اللي العنوان ميقولوش" % "، ".join(sorted(shared))))
        else:
            good.append("الثامبنيل والعنوان بكلمات مختلفة")
        tw_n = len(toks(thumb))
        if tw_n > 3:
            issues.append(("طول الثامبنيل", "%d كلمات على الثامبنيل — تلاتة الحد الأقصى في حجم الفيد" % tw_n))
        elif tw_n:
            good.append("%d كلمة على الثامبنيل" % tw_n)

    if n < 25:
        issues.append(("قصير", "%d حرف بس — سايب مساحة العنوان فاضية، ضيف الفايدة أو الرقم" % n))
    W_ISSUE = {"بدون رقم": 18, "تكرار": 18, "ذيل القناة": 14, "الموبايل": 12, "مطاط": 14,
               "قصير": 8, "طول الثامبنيل": 10, "الطول": 14, "صراخ": 12, "إيموجي": 8,
               "البداية": 8, "بدون رقم ": 18}
    score = max(0, min(100, 100 - sum(W_ISSUE.get(k, 12) for k, _ in issues) + 3 * len(good)))
    return {"title": t, "chars": n, "score": score, "issues": issues, "good": good,
            "mobile_cut": (t[:MOBILE].rsplit(" ", 1)[0] if n > MOBILE and " " in t[:MOBILE] else t[:MOBILE])}


def show_pkg(r):
    print('\n  «%s»' % r["title"])
    print("  %d حرف   سكور %d/100" % (r["chars"], r["score"]))
    for k, m in r["issues"]:
        print("    x  %-14s %s" % (k, m))
    for m in r["good"]:
        print("    ok %-14s %s" % ("", m))


def cmd_package(a):
    as_json = "--json" in a
    a = [x for x in a if x != "--json"]
    thumb = a[a.index("--thumb") + 1] if "--thumb" in a else None
    if "--title" in a:
        rows = [pkg_check(a[a.index("--title") + 1], thumb)]
    elif "--titles" in a:
        rows = [pkg_check(l, thumb) for l in open(a[a.index("--titles") + 1], encoding="utf-8").read().splitlines() if l.strip()]
    else:
        print(__doc__)
        return 1
    rows.sort(key=lambda r: -r["score"])
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return 0
    for r in rows:
        show_pkg(r)
    print("\n  الحدود: %d حرف للكمبيوتر، %d للموبايل، %d حد يوتيوب الصلب.\n"
          "  العربي مفيهوش كابيتال، ففحص «الصراخ» بقى علامات تكرار وإيموجي بدل الحروف الكبيرة.\n" % (DESKTOP, MOBILE, HARD))
    return 0


# ───────────────────────── الفصول ─────────────────────────
def parse_ts(s):
    s = s.strip().translate(DIGMAP).replace(",", ".")
    if not s:
        return None
    parts = s.split(":")
    try:
        vals = [float(p) for p in parts]
    except ValueError:
        return None
    t = 0.0
    for p in vals:
        t = t * 60 + p
    return t


def mmss(t):
    t = int(round(t))
    h, m, s = t // 3600, (t % 3600) // 60, t % 60
    return "%d:%02d:%02d" % (h, m, s) if h else "%d:%02d" % (m, s)


def load_cues(path):
    """(start, end, text) — SRT أو VTT أو نص فيه [mm:ss]، أو نص عادي (start=None)."""
    raw = open(path, encoding="utf-8-sig", errors="replace").read()
    lines = raw.splitlines()
    cues = []
    if any("-->" in l for l in lines):
        cur = None
        for l in lines:
            if "-->" in l:
                if cur and cur[2].strip():
                    cues.append((cur[0], cur[1], cur[2].strip()))
                a, b = l.split("-->")[:2]
                cur = [parse_ts(a.split()[0]), parse_ts(b.split()[0]), ""]
            elif cur is not None:
                s = l.strip()
                if not s:
                    if cur[2].strip():
                        cues.append((cur[0], cur[1], cur[2].strip()))
                    cur = None
                elif not s.isdigit():
                    cur[2] += " " + s
        if cur and cur[2].strip():
            cues.append((cur[0], cur[1], cur[2].strip()))
        return cues
    marked = []
    for l in lines:
        m = re.match(r"\s*[\[(]?(\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d+)?)[\])]?\s*(.*)", l)
        if m and m.group(2).strip():
            marked.append((parse_ts(m.group(1)), m.group(2).strip()))
    if marked:
        for i, (st, txt) in enumerate(marked):
            end = marked[i + 1][0] if i + 1 < len(marked) else st + 3
            cues.append((st, end, txt))
        return cues
    text = " ".join(l.strip() for l in lines if l.strip())
    for s in re.split(r"(?<=[.!؟?])\s+|\n+", text):
        if s.strip():
            cues.append((None, None, s.strip()))
    return cues


def keywords(text):
    return {x for x in toks(text) if len(x) >= 4 and x not in STOP}


def raw_tokens(s):
    return re.findall("[" + AR + "0-9A-Za-z']+", s)


def draft_title(text, kws, k=3):
    """أكتر ٣ كلمات مفتاحية، بالرسم الأصلي مش المطبَّع."""
    count, disp = {}, {}
    for tok in raw_tokens(text):
        n = norm(tok)
        if n in kws:
            count[n] = count.get(n, 0) + 1
            disp.setdefault(n, tok)
    order = sorted(count, key=lambda n: -count[n])[:k]
    return " ".join(disp[n] for n in order) or "مقطع"


def cmd_chapters(a):
    as_json = "--json" in a
    a = [x for x in a if x != "--json"]
    target = int(a[a.index("--target") + 1]) if "--target" in a else 7
    dur_arg = float(a[a.index("--duration") + 1]) if "--duration" in a else None
    files = [x for x in a if not x.startswith("--") and not re.match(r"^[\d.]+$", x)]
    if not files or not os.path.exists(files[0]):
        print(__doc__)
        return 1
    cues = load_cues(files[0])
    if len(cues) < 4:
        print("مفيش كفاية كلام يتقسّم فصول")
        return 1

    estimated = cues[0][0] is None
    if estimated:
        # نص بدون تايم كود: نوزّع المدة على الجمل بحسب عدد الكلمات
        total_words = sum(len(toks(c[2])) for c in cues) or 1
        dur = dur_arg or 600.0
        t = 0.0
        timed = []
        for c in cues:
            w = len(toks(c[2]))
            span = dur * w / total_words
            timed.append((t, t + span, c[2]))
            t += span
        cues = timed
    dur = dur_arg if dur_arg else cues[-1][1]

    cand = []
    for i in range(1, len(cues)):
        gap = cues[i][0] - cues[i - 1][1]
        before = " ".join(c[2] for c in cues[max(0, i - 12):i])
        after = " ".join(c[2] for c in cues[i:i + 12])
        kb, ka = keywords(before), keywords(after)
        shift = 1 - (len(kb & ka) / len(kb | ka)) if (kb | ka) else 0
        cand.append((gap * 1.6 + shift * 3.2, cues[i][0], i))
    cand.sort(reverse=True)
    picked, MIN = [0.0], 10.0
    for _, t, i in cand:
        if len(picked) >= target:
            break
        if all(abs(t - p) >= MIN for p in picked) and dur - t >= MIN:
            picked.append(t)
    picked.sort()

    chapters = []
    for n, t in enumerate(picked):
        end = picked[n + 1] if n + 1 < len(picked) else dur
        text = " ".join(c[2] for c in cues if c[0] >= t - 0.01 and c[1] <= end + 0.01)
        chapters.append({"start": round(t, 2), "label": mmss(t),
                         "draft_title": draft_title(text, keywords(text)),
                         "seconds": round(end - t, 2)})

    ok = len(chapters) >= 3 and chapters[0]["start"] == 0 and all(c["seconds"] >= MIN for c in chapters)
    out = {"valid": ok, "estimated": estimated, "chapters": chapters}
    if as_json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0
    print()
    for c in chapters:
        print("  %-7s %s" % (c["label"], c["draft_title"]))
    print("\n  %d فصول%s" % (len(chapters), "" if ok else
          "  -- غير صالحة: يوتيوب عايز ٣ فصول على الأقل، أول واحد 00:00، وكل فصل ١٠ ثواني على الأقل"))
    if estimated:
        print("  التوقيتات تقديرية (النص مفيهوش تايم كود) — راجعها بعد التسجيل")
    print("  غيّر عنوان كل سطر قبل اللصق. دي كلمات الموضوع، مش كلامك.\n")
    return 0


# ───────────────────────── الـretention ─────────────────────────
def load_csv(path):
    rows = []
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as fh:
        for r in csv.reader(fh):
            vals = []
            for c in r:
                c = c.strip().translate(DIGMAP).replace("%", "").replace(",", ".")
                if not c:
                    continue
                try:
                    vals.append(float(c))
                except ValueError:
                    t = parse_ts(c)
                    if t is not None:
                        vals.append(t)
            if len(vals) >= 2:
                rows.append((vals[0], vals[1]))
    return rows


def cmd_retention(a):
    as_json = "--json" in a
    a = [x for x in a if x != "--json"]
    tr = a[a.index("--transcript") + 1] if "--transcript" in a else None
    dur = float(a[a.index("--duration") + 1]) if "--duration" in a else None
    files = [x for x in a if not x.startswith("--") and x != tr and not re.match(r"^[\d.]+$", x)]
    if not files or not os.path.exists(files[0]):
        print(__doc__)
        return 1
    rows = load_csv(files[0])
    if len(rows) < 8:
        print("مش قادر أقرا ٨ نقط على الأقل من الـCSV ده")
        return 1

    xs = [r[0] for r in rows]
    ys = [r[1] for r in rows]
    pct_axis = max(xs) <= 100.5
    at = lambda x: (x / 100.0 * dur) if (pct_axis and dur) else x
    start = ys[0] or 100.0

    # الهوك: أول ٣٠ ثانية، أو ٣٠٪ من فيديو قصير، أو أول ١٠٪ لو المحور نسبة ومالناش مدة
    if pct_axis:
        if dur:
            cutoff_sec = 30.0 if dur >= 90 else max(3.0, dur * 0.3)
            cutoff = cutoff_sec / dur * 100
        else:
            cutoff = 10.0
    else:
        cutoff = 30.0 if (not dur or dur >= 90) else max(3.0, dur * 0.3)
    hook_end = min((y for x, y in rows if x <= cutoff), default=start)
    hook_leak = start - hook_end

    drops = []
    for i in range(1, len(rows)):
        d = ys[i - 1] - ys[i]
        span = (xs[i] - xs[i - 1]) or 1
        drops.append((d / span, xs[i - 1], xs[i], d))
    drops.sort(reverse=True)
    cliffs = [{"from": round(p, 2), "to": round(q, 2), "lost": round(d, 2),
               "at_seconds": round(at(p), 1) if (not pct_axis or dur) else None}
              for _, p, q, d in drops[:5] if d > 0.8]
    mid = [d for d, x0, _, _ in drops if x0 > cutoff]
    slide = sum(mid) / len(mid) if mid else 0

    said = {}
    if tr and os.path.exists(tr):
        for c in cliffs:
            if c["at_seconds"] is None:
                continue
            near = [q[2] for q in load_cues(tr) if q[0] is not None and q[0] <= c["at_seconds"] + 4 and q[1] >= c["at_seconds"] - 4]
            said[str(c["from"])] = " ".join(near)[:160]

    out = {"points": len(rows), "start": start, "hook_leak": round(hook_leak, 2),
           "end": ys[-1], "cliffs": cliffs, "slide_per_unit": round(slide, 3), "said": said}
    if as_json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0

    verdict = "سليم" if hook_leak < 25 else "بيسرّب" if hook_leak < 40 else "كارثة"
    print("\n  %s   %d نقطة   %.1f%% → %.1f%%\n" % (files[0], len(rows), ys[0], ys[-1]))
    print("  تسريب الهوك  %.1f%% في الافتتاحية   [%s]" % (hook_leak, verdict))
    print("                أقل من ٢٥ سليم. صلّح أول سطر قبل أي حاجة.\n")
    print("  الهبوطات     اللحظات اللي الناس مشيت فيها")
    for c in cliffs:
        where = "%.0f ث" % c["at_seconds"] if c["at_seconds"] is not None else "%.1f" % c["from"]
        print("    -%5.1f%%  عند %s%s" % (c["lost"], where, '   «%s»' % said.get(str(c["from"]), "") if said else ""))
    if not cliffs:
        print("    مفيش هبوط أشد من ٠.٨٪ — الخسارة كلها انزلاق، مش لحظات")
    print("\n  الانزلاق     %.3f%% لكل وحدة في النص" % slide)
    print("                الانزلاق المستوي إيقاع مش محتوى. اقطع النص، متعيد كتابته.\n")
    return 0


# ───────────────────────── المراجعة الكاملة ─────────────────────────
def cmd_audit(a):
    get = lambda f: a[a.index(f) + 1] if f in a else None
    title, thumb, hook = get("--title"), get("--thumb"), get("--hook")
    tr = get("--file")
    if not title:
        print(__doc__)
        return 1
    p = pkg_check(title, thumb)
    h = score_hook(hook) if hook else None
    show_pkg(p)
    if h:
        show_hook(h)
    fixes = []
    for k, m in p["issues"]:
        if k in ("تكرار", "بدون رقم", "الموبايل", "الطول", "ذيل القناة", "مطاط"):
            fixes.append(("التغليف", "%s: %s" % (k, m)))
    if h and h["verdict"] < 60:
        low = min(h["properties"], key=h["properties"].get)
        fixes.append(("أول ١٥ ثانية", "أضعف حاجة %s — %s" % (low, FIX[[x for x in PROPS if x[1] == low][0][0]])))
    if tr:
        fixes.append(("الفصول", "شغّل: python3 ytkit.py chapters %s" % tr))
    print("\n  ══ إصلاح واحد بس ══")
    if fixes:
        print("  %s — %s\n" % fixes[0])
        if len(fixes) > 1:
            print("  بعد كده: " + " | ".join("%s: %s" % f for f in fixes[1:]) + "\n")
    else:
        print("  التغليف والهوك سليمين. المشكلة مش هنا — شوف الـretention.\n")
    print("  تنشر ولا تغيّر؟\n")
    return 0


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 0
    cmd, rest = sys.argv[1], sys.argv[2:]
    table = {"hook": cmd_hook, "formulas": cmd_formulas, "package": cmd_package,
             "chapters": cmd_chapters, "retention": cmd_retention, "audit": cmd_audit}
    fn = table.get(cmd)
    if not fn:
        print(__doc__)
        return 1
    return fn(rest)


if __name__ == "__main__":
    sys.exit(main())
