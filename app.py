from __future__ import annotations

from typing import Any

import requests
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse

from sources import provider_status, search_all_sources

APP_TITLE = "MovieFinder"
IA_SEARCH = "https://archive.org/advancedsearch.php"
IA_METADATA = "https://archive.org/metadata/"
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "MovieFinder/0.1 (personal media discovery tool)"})

app = FastAPI(title=APP_TITLE)


def search_archive(query: str, rows: int = 12) -> list[dict[str, Any]]:
    """Search all configured public catalog providers, not only Internet Archive."""
    return search_all_sources(query, rows=rows)


def get_public_files(identifier: str) -> list[dict[str, Any]]:
    """List video files exposed by an item's public metadata endpoint."""
    response = SESSION.get(IA_METADATA + identifier, timeout=25)
    response.raise_for_status()
    metadata = response.json()
    output = []
    extensions = (".mp4", ".mkv", ".avi", ".mov", ".mpeg", ".mpg", ".ogv", ".webm")
    for item in metadata.get("files", []):
        name = item.get("name", "")
        if not name or str(item.get("private", "")).lower() == "true":
            continue
        if not name.lower().endswith(extensions):
            continue
        metadata_fields = metadata.get("metadata", {})
        license_url = str(metadata_fields.get("licenseurl") or metadata_fields.get("license_url") or "").lower()
        license_allowed = (
            "creativecommons.org/publicdomain/zero/" in license_url
            or "creativecommons.org/publicdomain/mark/" in license_url
            or "creativecommons.org/licenses/by/" in license_url
            or "creativecommons.org/licenses/by-sa/" in license_url
        )
        file_info = {
            "name": name,
            "size": item.get("size"),
            "format": item.get("format"),
            "license_url": license_url or None,
            "download_allowed": license_allowed,
        }
        if license_allowed:
            file_info["url"] = f"https://archive.org/download/{identifier}/{requests.utils.quote(name)}"
        output.append(file_info)
    return output


@app.get("/", response_class=HTMLResponse)
def home() -> HTMLResponse:
    return HTMLResponse("""<!doctype html>
<html lang="fa" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MovieFinder</title><style>
:root{color-scheme:dark}body{font-family:Tahoma,Arial;background:#101827;color:#eef2ff;margin:0;padding:24px}
main{max-width:900px;margin:auto}h1{margin-bottom:6px}.muted{color:#aab6ca}
form{display:flex;gap:8px;margin:24px 0}input{flex:1;min-width:0;padding:14px;border-radius:10px;border:1px solid #40506b;background:#182438;color:white}
button{padding:12px 20px;border:0;border-radius:10px;background:#3978e8;color:white;cursor:pointer}
button:disabled{opacity:.55;cursor:wait}.card{background:#182438;border:1px solid #33435d;border-radius:14px;padding:16px;margin:12px 0}
a{color:#83b4ff}.notice{background:#2b2630;padding:14px;border-radius:10px;line-height:1.8}
@media(max-width:520px){body{padding:14px}form{flex-direction:column}}
</style></head><body><main>
<h1>🎬 MovieFinder</h1><div class="muted">جست‌وجوی چندمنبعی فیلم، سریال و انیمه</div>
<div class="notice">MovieFinder چند کاتالوگ عمومی و منابع وب را بررسی می‌کند. برخی منابع به کلید API نیاز دارند؛ راهنمای تنظیم در README است. برچسب‌هایی مانند Uncut یا Extended به‌تنهایی کامل‌بودن نسخه را اثبات نمی‌کنند.</div>
<form id="search-form"><input id="q" placeholder="نام فیلم یا اثر را وارد کن..." minlength="2" maxlength="120" required><button id="search-button">جست‌وجو</button></form>
<div id="status" class="muted" role="status" aria-live="polite"></div><div id="results"></div>
<script>
const form=document.getElementById('search-form');
form.addEventListener('submit',async e=>{e.preventDefault();await runSearch()});
async function runSearch(){const q=document.getElementById('q').value.trim();if(q.length<2)return;
const status=document.getElementById('status'),results=document.getElementById('results'),button=document.getElementById('search-button');
status.textContent='در حال جست‌وجو...';results.replaceChildren();button.disabled=true;
try{const r=await fetch('/api/search?q='+encodeURIComponent(q));const data=await r.json();if(!r.ok||data.error)throw new Error(data.error||'خطا در دریافت نتایج');
status.textContent=data.results.length+' نتیجه پیدا شد';const missing=Object.entries(data.providers||{}).filter(([name,state])=>state==='needs_api_key').map(([name])=>name);if(missing.length){status.textContent+=' | برای پوشش گسترده وب، کلید Brave را در GitHub Secrets تنظیم کن؛ TMDB هم اختیاری است.'}
const accessLabels={subscription_or_paid:'اشتراکی / پولی (ادعای صفحه)',possibly_free:'احتمالاً رایگان (مجوز تأیید نشده)',unknown:'نامشخص'};
const versionLabels={uncensored_claim:'ادعای بدون سانسور',censored_claim:'ادعای سانسورشده',unknown:'نامشخص'};const groups={subscription_or_paid:document.createElement('div'),possibly_free:document.createElement('div'),unknown:document.createElement('div')};const groupTitles={subscription_or_paid:'سایت‌های اشتراکی یا پولی (بر اساس شواهد صفحه)',possibly_free:'سایت‌های احتمالاً رایگان (مجوز دانلود تأیید نشده)',unknown:'سایت‌های با وضعیت نامشخص'};
for(const x of data.results){const card=document.createElement('section');card.className='card';const title=document.createElement('b');title.textContent=x.title+(x.year?' ('+x.year+')':'');card.append(title,document.createElement('br'));
const source=document.createElement('p');source.className='muted';source.textContent='منبع: '+(x.source||'نامشخص')+' | نوع: '+(x.kind||'نامشخص');card.append(source);const labels=document.createElement('p');labels.className='muted';labels.textContent='دسترسی: '+(accessLabels[x.access_model]||accessLabels.unknown)+' | وضعیت نسخه: '+(versionLabels[x.version_status]||versionLabels.unknown);card.append(labels);const link=document.createElement('a');link.href=x.page;link.target='_blank';link.rel='noopener noreferrer';link.textContent='صفحه منبع';card.append(link);
const desc=document.createElement('p');desc.textContent=typeof x.page_description==='string'&&x.page_description?x.page_description.slice(0,260):(typeof x.description==='string'?x.description.slice(0,260):'');card.append(desc);if(Array.isArray(x.evidence)&&x.evidence.length){const ev=document.createElement('small');ev.className='muted';ev.textContent='شواهد: '+x.evidence.join('؛ ');card.append(ev)}if(x.technical_specs&&Object.keys(x.technical_specs).length){const specs=document.createElement('p');specs.className='muted';specs.textContent='مشخصات شناسایی‌شده: '+Object.entries(x.technical_specs).map(([k,v])=>k+': '+v).join(' | ');card.append(specs)}
if(x.source==='Internet Archive'){const btn=document.createElement('button');btn.textContent='بررسی فایل‌های عمومی';btn.addEventListener('click',()=>getFiles(x.identifier,card,btn));card.append(btn)}const groupKey=groups[x.access_model]?x.access_model:'unknown';groups[groupKey].append(card)}for(const key of ['subscription_or_paid','possibly_free','unknown']){if(groups[key].childElementCount){const heading=document.createElement('h2');heading.textContent=groupTitles[key];results.append(heading,groups[key])}}}
catch(e){status.textContent='خطا در جست‌وجو: '+e.message}finally{button.disabled=false}}
async function getFiles(id,card,button){button.disabled=true;let box=card.querySelector('.files');if(!box){box=document.createElement('div');box.className='files';card.append(box)}box.textContent='در حال بررسی...';
try{const r=await fetch('/api/item/'+encodeURIComponent(id)+'/files');const data=await r.json();if(!r.ok||data.error)throw new Error(data.error||'خطا در دریافت فایل‌ها');box.replaceChildren();
if(!data.files.length){box.textContent='فایل ویدیویی عمومی در فراداده این مورد پیدا نشد.';return}
for(const f of data.files){const p=document.createElement('p');if(f.download_allowed&&f.url){const a=document.createElement('a');a.href=f.url;a.target='_blank';a.rel='noopener noreferrer';a.textContent=f.name;p.append(a)}else{p.textContent=f.name+' — مجوز باز یا مالکیت عمومی تأیید نشده؛ لینک مستقیم ارائه نمی‌شود.'}box.append(p)}}catch(e){box.textContent='خطا: '+e.message}finally{button.disabled=false}}
</script></main></body></html>""")


@app.get("/api/search")
def api_search(q: str = Query(min_length=2, max_length=120)):
    try:
        return {"query": q, "results": search_archive(q), "providers": provider_status()}
    except requests.RequestException:
        return {"query": q, "results": [], "error": "منبع جست‌وجو در دسترس نیست؛ کمی بعد دوباره تلاش کن."}
    except (ValueError, KeyError):
        return {"query": q, "results": [], "error": "پاسخ منبع جست‌وجو قابل پردازش نیست."}


@app.get("/api/item/{identifier}/files")
def api_files(identifier: str):
    if not identifier.replace("-", "").replace("_", "").isalnum():
        return {"files": [], "error": "شناسه نامعتبر است."}
    try:
        return {"files": get_public_files(identifier)}
    except requests.RequestException:
        return {"files": [], "error": "فراداده این مورد در دسترس نیست."}


@app.get("/health")
def health():
    return {"status": "ok", "app": APP_TITLE}
