# -*- coding: utf-8 -*-
"""
ناشر صفحات فيسبوك
------------------
برنامج محلي يعرض صفحاتك على فيسبوك، تختار منها ما تريد، وتنشر عليها
منشورًا واحدًا (نص / رابط / صورة) دفعة واحدة، أو تجدوله لوقت لاحق.

يعمل عبر Graph API الرسمي فقط.
التشغيل:  python app.py   ثم افتح  http://127.0.0.1:5000
"""

import datetime
import json
import os
import secrets
import time
from pathlib import Path

import requests
from flask import Flask, redirect, render_template_string, request, url_for

# ----------------------------------------------------------------- الإعدادات
GRAPH_VERSION = os.getenv("FB_GRAPH_VERSION", "v25.0")
GRAPH = f"https://graph.facebook.com/{GRAPH_VERSION}"

# اختياري: إذا وضعتهما، يحوّل البرنامج رمزك القصير إلى رمز طويل الأمد،
# فتصبح رموز الصفحات لا تنتهي صلاحيتها.
APP_ID = os.getenv("FB_APP_ID", "").strip()
APP_SECRET = os.getenv("FB_APP_SECRET", "").strip()

CONFIG_FILE = Path(__file__).with_name("config.json")
DELAY_BETWEEN_PAGES = 2          # ثوانٍ بين كل صفحة وأخرى
MAX_IMAGE_MB = 10
SCHEDULE_MIN = datetime.timedelta(minutes=10)
SCHEDULE_MAX = datetime.timedelta(days=30)

app = Flask(__name__)
app.secret_key = secrets.token_hex(16)

# رموز الصفحات تبقى في ذاكرة الخادم فقط ولا تُرسل إلى المتصفح
_pages_cache: list[dict] = []


class GraphError(Exception):
    pass


# ------------------------------------------------------------ أدوات Graph API
def _check(resp: requests.Response) -> dict:
    try:
        data = resp.json()
    except ValueError:
        raise GraphError(f"رد غير متوقع من فيسبوك (HTTP {resp.status_code})")
    if "error" in data:
        err = data["error"]
        msg = err.get("error_user_msg") or err.get("message") or str(err)
        code = err.get("code")
        if code == 190:
            msg = "رمز الوصول غير صالح أو انتهت صلاحيته. أدخل رمزًا جديدًا. (" + msg + ")"
        elif code in (10, 200) or (isinstance(code, int) and 200 <= code < 300):
            msg = "صلاحية ناقصة: تأكد من منح pages_manage_posts. (" + msg + ")"
        raise GraphError(msg)
    return data


def graph_get(path: str, token: str, **params) -> dict:
    params["access_token"] = token
    return _check(requests.get(f"{GRAPH}/{path.lstrip('/')}", params=params, timeout=30))


def graph_post(path: str, token: str, data: dict, files=None) -> dict:
    data = {**data, "access_token": token}
    return _check(requests.post(f"{GRAPH}/{path.lstrip('/')}", data=data, files=files, timeout=120))


def exchange_long_lived(short_token: str) -> str:
    """تحويل رمز المستخدم القصير إلى رمز طويل الأمد (~60 يومًا)."""
    data = _check(requests.get(
        f"{GRAPH}/oauth/access_token",
        params={
            "grant_type": "fb_exchange_token",
            "client_id": APP_ID,
            "client_secret": APP_SECRET,
            "fb_exchange_token": short_token,
        },
        timeout=30,
    ))
    return data["access_token"]


def fetch_pages(user_token: str) -> list[dict]:
    """كل الصفحات التي تديرها، مع رمز كل صفحة وصورتها وصلاحياتك عليها."""
    pages = []
    data = graph_get("me/accounts", user_token,
                     fields="id,name,access_token,tasks,category,picture{url}",
                     limit=100)
    while True:
        for p in data.get("data", []):
            tasks = p.get("tasks") or []
            pages.append({
                "id": p["id"],
                "name": p.get("name", p["id"]),
                "token": p.get("access_token", ""),
                "category": p.get("category", ""),
                "picture": (p.get("picture") or {}).get("data", {}).get("url", ""),
                # إذا لم يرجع فيسبوك المهام نفترض أنك تستطيع النشر
                "can_post": (not tasks) or ("CREATE_CONTENT" in tasks),
            })
        nxt = (data.get("paging") or {}).get("next")
        if not nxt:
            break
        data = _check(requests.get(nxt, timeout=30))
    return pages


def publish_to_page(page: dict, message: str, link: str,
                    image: tuple | None, schedule_ts: int | None) -> dict:
    """ينشر على صفحة واحدة ويعيد معرّف المنشور ورابطه."""
    token = page["token"]
    extra = {}
    if schedule_ts:
        extra = {"published": "false", "scheduled_publish_time": str(schedule_ts)}

    if image:
        filename, content, mimetype = image
        caption = message + (("\n\n" + link) if link else "")
        data = {"caption": caption, **extra}
        res = graph_post(f"{page['id']}/photos", token, data,
                         files={"source": (filename, content, mimetype)})
        post_id = res.get("post_id") or res.get("id")
    else:
        data = {**extra}
        if message:
            data["message"] = message
        if link:
            data["link"] = link
        res = graph_post(f"{page['id']}/feed", token, data)
        post_id = res.get("id")

    return {"id": post_id, "url": f"https://www.facebook.com/{post_id}" if post_id else ""}


# ---------------------------------------------------------------- الإعدادات المحفوظة
def load_config() -> dict:
    if CONFIG_FILE.exists():
        try:
            return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except ValueError:
            pass
    return {}


def save_config(cfg: dict) -> None:
    CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(CONFIG_FILE, 0o600)
    except OSError:
        pass


def get_pages(force: bool = False) -> list[dict]:
    global _pages_cache
    if _pages_cache and not force:
        return _pages_cache
    token = load_config().get("user_token")
    if not token:
        return []
    _pages_cache = fetch_pages(token)
    return _pages_cache


# ------------------------------------------------------------------ الواجهة
PAGE = """
<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ناشر صفحات فيسبوك</title>
<style>
  :root { --blue:#1877f2; --bg:#f0f2f5; --card:#fff; --text:#1c1e21; --muted:#65676b;
          --ok:#1a7f37; --err:#c62828; --border:#dddfe2; }
  * { box-sizing:border-box; }
  body { margin:0; font-family: "Segoe UI", Tahoma, "Noto Sans Arabic", sans-serif;
         background:var(--bg); color:var(--text); }
  header { background:var(--blue); color:#fff; padding:14px 24px; display:flex;
           align-items:center; justify-content:space-between; }
  header h1 { font-size:20px; margin:0; }
  header form { margin:0; }
  main { max-width:980px; margin:24px auto; padding:0 16px; }
  .card { background:var(--card); border-radius:10px; padding:20px;
          box-shadow:0 1px 3px rgba(0,0,0,.1); margin-bottom:20px; }
  h2 { font-size:17px; margin:0 0 14px; }
  label { font-weight:600; display:block; margin:12px 0 6px; }
  textarea, input[type=text], input[type=url], input[type=password], input[type=datetime-local] {
    width:100%; padding:10px; border:1px solid var(--border); border-radius:8px;
    font:inherit; }
  textarea { min-height:140px; resize:vertical; }
  .btn { background:var(--blue); color:#fff; border:0; border-radius:8px;
         padding:10px 18px; font:inherit; font-weight:600; cursor:pointer; }
  .btn.secondary { background:#e4e6eb; color:var(--text); }
  .btn.light { background:rgba(255,255,255,.2); color:#fff; }
  .btn:disabled { opacity:.5; cursor:not-allowed; }
  .muted { color:var(--muted); font-size:14px; }
  .pages { display:grid; grid-template-columns:repeat(auto-fill,minmax(220px,1fr)); gap:10px; }
  .page { display:flex; align-items:center; gap:10px; border:1px solid var(--border);
          border-radius:8px; padding:10px; cursor:pointer; background:#fff; }
  .page:has(input:checked) { border-color:var(--blue); background:#e7f0fd; }
  .page.disabled { opacity:.5; cursor:not-allowed; }
  .page img { width:40px; height:40px; border-radius:50%; object-fit:cover; flex:none; }
  .page .name { font-weight:600; font-size:14px; }
  .page .cat { font-size:12px; color:var(--muted); }
  .toolbar { display:flex; gap:8px; align-items:center; margin-bottom:12px; flex-wrap:wrap; }
  .alert { padding:12px 14px; border-radius:8px; margin-bottom:16px; }
  .alert.err { background:#fdecea; color:var(--err); }
  .alert.info { background:#e7f0fd; color:#0b4fa8; }
  table { width:100%; border-collapse:collapse; }
  th, td { text-align:right; padding:10px; border-bottom:1px solid var(--border); font-size:14px; }
  .ok { color:var(--ok); font-weight:600; } .fail { color:var(--err); font-weight:600; }
  .row { display:grid; grid-template-columns:1fr 1fr; gap:16px; }
  @media (max-width:700px){ .row { grid-template-columns:1fr; } }
  ol li { margin-bottom:6px; }
  code { background:#f0f2f5; padding:1px 6px; border-radius:4px; direction:ltr; display:inline-block; }
</style>
</head>
<body>
<header>
  <h1>📢 ناشر صفحات فيسبوك</h1>
  {% if logged_in %}
  <form method="post" action="{{ url_for('logout') }}">
    <button class="btn light" type="submit">تسجيل الخروج</button>
  </form>
  {% endif %}
</header>
<main>

{% if error %}<div class="alert err">{{ error }}</div>{% endif %}
{% if info %}<div class="alert info">{{ info }}</div>{% endif %}

{% if results %}
<div class="card">
  <h2>نتيجة النشر — نجح {{ results|selectattr('ok')|list|length }} من {{ results|length }}</h2>
  <table>
    <tr><th>الصفحة</th><th>الحالة</th><th>التفاصيل</th></tr>
    {% for r in results %}
    <tr>
      <td>{{ r.name }}</td>
      <td>{% if r.ok %}<span class="ok">✔ {{ 'تمت الجدولة' if scheduled else 'تم النشر' }}</span>
          {% else %}<span class="fail">✘ فشل</span>{% endif %}</td>
      <td>{% if r.ok and r.url %}<a href="{{ r.url }}" target="_blank">فتح المنشور</a>
          {% else %}{{ r.error }}{% endif %}</td>
    </tr>
    {% endfor %}
  </table>
</div>
{% endif %}

{% if not logged_in %}
<div class="card">
  <h2>الخطوة الأولى: ربط حسابك</h2>
  <ol class="muted">
    <li>افتح <a href="https://developers.facebook.com/tools/explorer/" target="_blank">Graph API Explorer</a> واختر تطبيقك.</li>
    <li>من <b>Permissions</b> أضف: <code>pages_show_list</code> <code>pages_manage_posts</code> <code>pages_read_engagement</code>
        (وأضف <code>business_management</code> إذا كانت صفحاتك داخل Business Manager).</li>
    <li>اضغط <b>Generate Access Token</b> ووافق على الصفحات، ثم انسخ الرمز والصقه هنا.</li>
  </ol>
  <form method="post" action="{{ url_for('save_token') }}">
    <label for="token">رمز الوصول (User Access Token)</label>
    <input type="password" id="token" name="token" required dir="ltr" placeholder="EAAB...">
    <p class="muted">
      {% if long_lived %}سيُحوَّل الرمز تلقائيًا إلى رمز طويل الأمد.
      {% else %}الرمز من Explorer صالح لساعة أو ساعتين فقط. لرمز طويل الأمد ضع FB_APP_ID و FB_APP_SECRET (راجع ملف README).{% endif %}
      يُحفظ الرمز على جهازك فقط في ملف config.json.
    </p>
    <button class="btn" type="submit">ربط وعرض صفحاتي</button>
  </form>
</div>

{% else %}
<form method="post" action="{{ url_for('publish') }}" enctype="multipart/form-data" id="pubForm">
<div class="card">
  <div class="toolbar">
    <h2 style="margin:0; flex:1">صفحاتك ({{ pages|length }})</h2>
    <button class="btn secondary" type="button" onclick="toggleAll(true)">تحديد الكل</button>
    <button class="btn secondary" type="button" onclick="toggleAll(false)">إلغاء التحديد</button>
    <button class="btn secondary" type="submit" formaction="{{ url_for('refresh') }}" formnovalidate>🔄 تحديث القائمة</button>
  </div>
  {% if not pages %}
    <p class="muted">لم تظهر أي صفحة. تأكد من أنك وافقت على الصفحات عند إنشاء الرمز، ومن إضافة صلاحية pages_show_list
       (و business_management إذا كانت الصفحات في Business Manager).</p>
  {% endif %}
  <div class="pages">
    {% for p in pages %}
    <label class="page {{ '' if p.can_post else 'disabled' }}" title="{{ '' if p.can_post else 'ليست لديك صلاحية النشر على هذه الصفحة' }}">
      <input type="checkbox" name="pages" value="{{ p.id }}" {{ '' if p.can_post else 'disabled' }}
             {{ 'checked' if p.id in selected else '' }} onchange="updateCount()">
      {% if p.picture %}<img src="{{ p.picture }}" alt="">{% endif %}
      <span><span class="name">{{ p.name }}</span><br><span class="cat">{{ p.category }}</span></span>
    </label>
    {% endfor %}
  </div>
</div>

<div class="card">
  <h2>المنشور</h2>
  <label for="message">النص</label>
  <textarea id="message" name="message" placeholder="اكتب منشورك هنا...">{{ form.message }}</textarea>

  <div class="row">
    <div>
      <label for="link">رابط (اختياري)</label>
      <input type="url" id="link" name="link" dir="ltr" placeholder="https://..." value="{{ form.link }}">
    </div>
    <div>
      <label for="image">صورة (اختياري، حتى {{ max_mb }} ميغابايت)</label>
      <input type="file" id="image" name="image" accept="image/jpeg,image/png,image/gif,image/webp">
    </div>
  </div>
  <p class="muted">إذا أرفقت صورة يُضاف الرابط إلى نص المنشور، لأن منشور الصورة لا يعرض معاينة للرابط.</p>

  <label><input type="checkbox" id="doSchedule" name="do_schedule" {{ 'checked' if form.do_schedule else '' }}
         onchange="document.getElementById('schedBox').style.display=this.checked?'block':'none'">
         جدولة المنشور بدل النشر الآن</label>
  <div id="schedBox" style="display:{{ 'block' if form.do_schedule else 'none' }}">
    <input type="datetime-local" name="schedule_at" value="{{ form.schedule_at }}" dir="ltr" style="max-width:280px">
    <p class="muted">بتوقيت جهازك. يجب أن يكون بعد 10 دقائق على الأقل وخلال 30 يومًا.</p>
  </div>

  <p style="margin-top:20px">
    <button class="btn" type="submit" id="pubBtn">نشر على <span id="count">0</span> صفحة</button>
  </p>
</div>
</form>
{% endif %}
</main>

<script>
  function updateCount(){
    const n = document.querySelectorAll('input[name=pages]:checked').length;
    const c = document.getElementById('count'); if (c) c.textContent = n;
    const b = document.getElementById('pubBtn'); if (b) b.disabled = (n === 0);
  }
  function toggleAll(v){
    document.querySelectorAll('input[name=pages]:not(:disabled)').forEach(cb => cb.checked = v);
    updateCount();
  }
  const f = document.getElementById('pubForm');
  if (f) f.addEventListener('submit', (e) => {
    if (e.submitter && e.submitter.id === 'pubBtn') {
      const n = document.querySelectorAll('input[name=pages]:checked').length;
      if (!confirm('سيتم النشر على ' + n + ' صفحة. متابعة؟')) { e.preventDefault(); return; }
      e.submitter.disabled = true; e.submitter.textContent = 'جارٍ النشر... لا تغلق الصفحة';
    }
  });
  updateCount();
</script>
</body>
</html>
"""


def render(**kw):
    cfg = load_config()
    ctx = dict(
        logged_in=bool(cfg.get("user_token")),
        long_lived=bool(APP_ID and APP_SECRET),
        pages=[], selected=set(), results=None, scheduled=False,
        error=None, info=None, max_mb=MAX_IMAGE_MB,
        form={"message": "", "link": "", "do_schedule": False, "schedule_at": ""},
    )
    ctx.update({k: v for k, v in kw.items() if v is not None})
    if ctx["logged_in"] and not ctx["pages"]:
        try:
            ctx["pages"] = get_pages()
        except GraphError as e:
            ctx["error"] = ctx["error"] or str(e)
        except requests.RequestException:
            ctx["error"] = ctx["error"] or "تعذّر الاتصال بفيسبوك. تحقق من الإنترنت."
    return render_template_string(PAGE, **ctx)


# ------------------------------------------------------------------- المسارات
@app.get("/")
def index():
    return render()


@app.post("/token")
def save_token():
    global _pages_cache
    token = request.form.get("token", "").strip()
    if not token:
        return render(error="الرجاء إدخال رمز الوصول.")
    try:
        me = graph_get("me", token, fields="id,name")
        info = f"مرحبًا {me.get('name', '')}! تم ربط حسابك."
        if APP_ID and APP_SECRET:
            try:
                token = exchange_long_lived(token)
                info += " (رمز طويل الأمد)"
            except GraphError as e:
                info += f" تعذّر تحويله إلى رمز طويل الأمد: {e}"
        save_config({**load_config(), "user_token": token, "user_name": me.get("name", "")})
        _pages_cache = []
        pages = get_pages(force=True)
        return render(info=info, pages=pages)
    except GraphError as e:
        return render(error=str(e))
    except requests.RequestException:
        return render(error="تعذّر الاتصال بفيسبوك. تحقق من الإنترنت.")


@app.post("/logout")
def logout():
    global _pages_cache
    _pages_cache = []
    if CONFIG_FILE.exists():
        CONFIG_FILE.unlink()
    return redirect(url_for("index"))


@app.post("/refresh")
def refresh():
    try:
        pages = get_pages(force=True)
        return render(info=f"تم تحديث القائمة: {len(pages)} صفحة.", pages=pages,
                      selected=set(request.form.getlist("pages")), form=_form_state())
    except GraphError as e:
        return render(error=str(e))


def _form_state() -> dict:
    return {
        "message": request.form.get("message", ""),
        "link": request.form.get("link", "").strip(),
        "do_schedule": bool(request.form.get("do_schedule")),
        "schedule_at": request.form.get("schedule_at", ""),
    }


@app.post("/publish")
def publish():
    form = _form_state()
    selected_ids = request.form.getlist("pages")
    keep = dict(form=form, selected=set(selected_ids))

    pages_by_id = {p["id"]: p for p in get_pages()}
    targets = [pages_by_id[i] for i in selected_ids if i in pages_by_id]
    if not targets:
        return render(error="اختر صفحة واحدة على الأقل.", **keep)

    # الصورة
    image = None
    f = request.files.get("image")
    if f and f.filename:
        content = f.read()
        if len(content) > MAX_IMAGE_MB * 1024 * 1024:
            return render(error=f"حجم الصورة أكبر من {MAX_IMAGE_MB} ميغابايت.", **keep)
        image = (f.filename, content, f.mimetype or "image/jpeg")

    if not form["message"].strip() and not form["link"] and not image:
        return render(error="اكتب نصًا أو أضف رابطًا أو صورة.", **keep)

    # الجدولة
    schedule_ts = None
    if form["do_schedule"]:
        try:
            when = datetime.datetime.fromisoformat(form["schedule_at"])
        except ValueError:
            return render(error="اختر تاريخ ووقت الجدولة.", **keep)
        delta = when - datetime.datetime.now()
        if delta < SCHEDULE_MIN:
            return render(error="وقت الجدولة يجب أن يكون بعد 10 دقائق على الأقل من الآن.", **keep)
        if delta > SCHEDULE_MAX:
            return render(error="وقت الجدولة يجب أن يكون خلال 30 يومًا.", **keep)
        schedule_ts = int(when.timestamp())

    results = []
    for i, page in enumerate(targets):
        if i:
            time.sleep(DELAY_BETWEEN_PAGES)
        try:
            out = publish_to_page(page, form["message"], form["link"], image, schedule_ts)
            results.append({"name": page["name"], "ok": True, "url": out["url"], "error": ""})
        except GraphError as e:
            results.append({"name": page["name"], "ok": False, "url": "", "error": str(e)})
        except requests.RequestException as e:
            results.append({"name": page["name"], "ok": False, "url": "",
                            "error": f"خطأ في الاتصال: {e.__class__.__name__}"})

    all_ok = all(r["ok"] for r in results)
    # عند النجاح الكامل نفرّغ النموذج، وعند وجود فشل نُبقي المحتوى لإعادة المحاولة
    return render(results=results, scheduled=bool(schedule_ts),
                  form=None if all_ok else form,
                  selected=set() if all_ok else {p["id"] for p, r in zip(targets, results) if not r["ok"]})


if __name__ == "__main__":
    print("\n  افتح المتصفح على:  http://127.0.0.1:5000\n")
    app.run(host="127.0.0.1", port=5000, debug=False)
