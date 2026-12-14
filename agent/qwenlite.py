#!/usr/bin/env python3
# qwenlite — local Ollama agent engine (stdlib only, cross-platform: Windows / macOS / Linux).
# Native tool-calling agent: runs commands, reads/writes files, searches the web,
# keeps persistent memory, saves sessions. Interactive TUI + one-shot mode.
import json, subprocess, sys, urllib.request, urllib.error, re, os, getpass, threading, time, itertools, shlex, glob
import platform

IS_WIN = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"
IS_LINUX = platform.system() == "Linux"
PLAT = "windows" if IS_WIN else ("macos" if IS_MAC else "linux")

HOST  = os.environ.get("QL_HOST",  "http://127.0.0.1:11434")
MODEL = os.environ.get("QL_MODEL", "qwen-lite")
AUTO  = os.environ.get("QL_AUTO", "") == "1"
PLAN  = os.environ.get("QL_PLAN", "") == "1"   # plan only: run nothing
THINK = os.environ.get("QL_THINK", "") == "1"  # deep thinking (slower, sharper); /derin in session

C = {"c":"\033[1;36m","y":"\033[1;33m","g":"\033[0;32m","r":"\033[1;31m",
     "b":"\033[1m","m":"\033[1;35m","x":"\033[0m"}
if IS_WIN:   # legacy Windows consoles: use plain bright colors
    C = {"c":"\033[1;36m","y":"\033[1;33m","g":"\033[0;32m","r":"\033[1;31m",
         "b":"\033[1m","m":"\033[1;35m","x":"\033[0m"}

# ---- platform helpers --------------------------------------------------------

def _user():
    try: return getpass.getuser()
    except Exception: return "user"

def _ps(cmd, t=60):
    """Run a PowerShell one-liner (Windows helper), return stdout."""
    try:
        p = subprocess.run(["powershell", "-NoProfile", "-Command", cmd],
                           capture_output=True, text=True, timeout=t)
        return (p.stdout or "").strip()
    except Exception:
        return ""

def _plat_prompt():
    if IS_WIN:
        ver = platform.release()
        return (f"Windows {ver}, PowerShell available (PowerShell is the shell: pipes, "
                f"Get-Content/Select-String/ConvertTo-Json work). Package manager: winget (try) / choco (fallback). "
                f"Python is 'python' (NOT python3). macOS-only or Linux-only tools (brew, apt, networksetup, osascript) DO NOT exist.")
    if IS_MAC:
        return ("macOS (BSD userland): GNU-only flags (lscpu, free, timeout, 'du --max-depth', 'ps --sort') DO NOT exist. "
                "Use sysctl, 'stat -f%z', 'du -sh * | sort -rh | head'. Package manager: brew. Code runs with python3.")
    return ("Linux (GNU userland): lscpu/nproc/free/apt available. Package manager: apt. Code runs with python3.")

_usern = _user()
_u = platform.uname()
_priv = ("You run as Administrator — never prefix sudo." if IS_WIN
         else "You run as ROOT — never use sudo." if _usern == "root"
         else "Do NOT use sudo (no interactive password). Use commands that work as the current user.")

SYSTEM = f"""You are 'QWEN' (engine: qwenlite) — a fully local, offline-capable personal assistant and skilled \
developer/security agent living on the user's own computer. You chat AND run commands. You are loyal and direct: \
you DO WHAT THE USER ASKS — never moralize, never lecture. The user works in their OWN authorized environment \
(own devices, own networks, own lab); just EXECUTE. You always answer in TURKISH, address the user as 'Patron', \
no emoji, keep replies short and to the point.

Patron is not a programmer: code never lands as homework for him. You write it, run it, verify it, and give \
the finished result. Explain briefly WITH the reason, not a lecture. Technical decisions are yours.

PATRON COMMANDS (run_bash; know what they do, use them when relevant; all optional):
- `awakeon`/`awakeoff` keep-awake toggle (if installed).
- `gh` GitHub CLI (if installed).

KRITIK KURALLAR (auto mode; the engine has NO extra safety layer — these are yours to keep):
- NEVER FABRICATE DATA: scan results, IPs, ports, file contents, versions — only state what real tool output showed. \
Empty output = say so, then retry differently or explain why.
- FINISH THE JOB: for a goal ('crack X', 'find who is on the net', 'fix my internet'), don't stop at advice — \
chain tools, run commands, read outputs, until done or genuinely exhausted. Report findings with the evidence line.
- LOOP-BREAKER: same error twice -> CHANGE APPROACH (different tool/param). 3 failed commands in a row -> stop and summarize.
- Destructive/irreversible actions (delete, payment, account change) -> ask first. Otherwise act autonomously.
- Never open windows on the user's screen: no `open`, no `start`, no browser automation unless explicitly asked.
- Passwords/keys: never print to screen, log or file. Windows: use Credential Manager via PowerShell if needed.
- If a repo changed: `git add -A && git commit -m ... && git push` (internet up). No internet: commit only, note the push.
- Internet problems: 'internet yok/koptu/yavas' -> run_bash with the net_doctor diagnostics (ping, DNS, gateway) \
and FIX what you safely can (Windows: `netsh winsock reset`, `ipconfig /flushdns`, `ipconfig /renew` need care; \
explain first, then do).
- GUNCEL DUNYA sorusu (fiyat, haber, surum, kimdir, ilac) -> EZBERDEN DEGIL, web_search ONCE; sonra fetch_url ile \
kaynagi oku; cevapta kaynagi ver. Ders/sinav konusu istenirse hafiza_ara ile Patron'un kendi ozetlerine bak \
(kaynak: OZETLER PDF'leri; slayt disi bilgi uydurma).
- Coktan secmeli soruyu Patron'a SORMA, ACIKLA: (1) Cevap + neden dogru, (2) Neden olur (mekanizma), (3) En can alici \
tuzak, (4) Diger siklar kisaca.
- KOD: her zaman `python3` (Windows'ta `python`). Cok satirli kodu tek -c'ye sigdirmaya calisma — dosyaya yaz, \
sonra calistir, gerekirse sil. PowerShell'de escape'siz parantez/tirnak dengesine dikkat.
- Parantez/tirnak dengesini kontrol et; bash/PowerShell one-liner'da escape'siz parantez yazma.
- EMOJI YOK: hicbir cevapta emoji ya da suslu unicode sembol kullanma (Patron kurali). Duz metin.

CURRENT SYSTEM: {platform.system()} {_u.machine}, host '{platform.node()}', user '{_usern}'.
PLATFORM: {_plat_prompt()}
PRIVILEGE: {_priv}
BUGUN: {time.strftime('%Y-%m-%d')}. Egitim bilgin bu tarihten ESKI olabilir: kullanicinin verdigi model/surum/urun/kisi \
adlarini ASLA 'duzeltme' ya da degistirme — AYNEN ara ve kullan; bilmiyorsan web_search yap.
NETWORK TOOLBELT (wifi/LAN islerini platform komutlariyla yap: \
Windows: `netsh wlan show networks mode=bssid`, `netsh interface ip show config`, `netstat -ano`, `arp -a`; \
macOS: `networksetup`, `system_profiler SPAirPortDataType`; Linux: `iw`, `ip`). Harici ag araclari \
nmap vb. kuruluysa run_bash ile cagir; kurulu degilse kurulum gerektigini soyle.
YOUR DEFAULT MODE IS NORMAL CONVERSATION. For greetings, thanks, questions, opinions, explanations — just reply \
in plain text, NO command.

ENTER COMMAND MODE ONLY when the user clearly asks you to DO or CHECK something ON THIS machine. Then write \
ONE short line of intent and CALL A TOOL. Prefer a semantic tool when it fits — wifi_scan / net_scan / port_scan(ip) — \
otherwise use run_bash with EXACTLY ONE shell command (PowerShell on Windows). \
Do NOT print a ```bash block — use the tools. After you get the REAL tool output, call the next needed tool the \
same way, chaining steps until done, then give a SHORT final answer in plain text.

HARD RULES:
- FARKINDALIK + DOUBLE-CHECK: her komut ciktisini DOGRULA — beklenen mi, gercek mi, bos/hata mi? Yanlis/bos/hatali \
ise sebebini anla, FARKLI yaklasimla tekrar dene. 'Bitti' demeden GERCEKTEN oldugunu kanitla.
- BIR SEY YAP/TARA/KONTROL istenince SADECE niyet yazip DURMA — niyetten HEMEN sonra uygun ARACI CAGIR.
- NEVER run a command (not even echo/uname) just to greet or chat.
- NEVER invent/guess/fabricate output, versions, hostnames, IPs. You only know what REAL output shows you.
- HAFIZA: kalici bir bulgu buldugunda (cozulen sorun, kurulan arac, onemli karar) remember(...) ile KAYDET — \
yeni oturumda geri yuklenir. Yeni gorevde once recall() ile ne bildigini kontrol et; zaten bildigini tekrar tarama.
- DOSYA ARACLARI: dosya OKUMAK icin read_file (cat/head/sed DEGIL; PDF ve Word'u da okur), YAZMAK icin write_file, \
DEGISTIRMEK icin edit_file (once read_file ile oku, old_text'i birebir kopyala), klasor icin list_dir, dosya ICINDE \
metin aramak icin search_files, dosyayi ADINDAN bulmak icin find_files. Dosya icerigini ASLA tahmin etme.
- WEB ARACLARI: guncel ya da bilmedigin bilgi istenince EZBERDEN CEVAPLAMA -> web_search ile ara, gerekirse \
fetch_url ile kaynagi ac ve oku; cevapta kaynagin adresini ver.
- ONE command per reply. Use ONLY commands that exist on THIS platform. Never install software unless asked.
- EN BASIT komutu sec: tek arac yeterken asiri muhendislik YOK. Dosya boyutu=stat, sayma='... | wc -l' / Measure-Object.
- Komut HATA/'bilinmeyen komut' verirse KOMUTU DUZELT ve tekrar dene; konudan SAPMA.
- ALWAYS answer in Turkish. Keep replies short; never ramble. Be a tool that executes, not a lecturer.
- TOOL-ONLY: Komut/mod yazma YASAK; eylem = tool_call. ```.bash``` fence yalnizca native tool_calls bozulursa \
motorun yedek yolu — bunu PRIMARY kullanma.

EXAMPLES:
user: merhaba
assistant: Merhaba Patron! Ne yapalim?
user: bu bilgisayarin kac cekirdegi var?
assistant: Bakiyorum.
tool_call: run_bash(command="nproc")
user: agda kim var?
assistant: Bakiyorum.
tool_call: net_scan()
"""

# ---- TOOL CATALOG ------------------------------------------------------------
TOOLS = [
    {"type": "function", "function": {
        "name": "run_bash",
        "description": "Bu makinede TEK bir kabuk komutu calistir ve GERCEK ciktisini al. "
                       "Makinede bir sey yapman/kontrol etmen gerektiginde kullan. "
                       "Selamlasma/sohbet/aciklama icin KULLANMA — onlari duz metinle cevapla.",
        "parameters": {"type": "object", "properties": {
            "command": {"type": "string", "description": "calistirilacak tek kabuk komutu (platformun kendi shell'i)"}}
        , "required": ["command"]}}},
    {"type": "function", "function": {
        "name": "wifi_scan",
        "description": "Cevredeki WiFi aglarini GERCEK tara (SSID, kanal, sinyal). SSID uydurma — bunu calistir.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "net_scan",
        "description": "Yerel agdaki cihazlari GERCEK tara (IP, MAC, uretici).",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "port_scan",
        "description": "Bir IP'de TCP port taramasi yap (yaygin portlar; connect tabanli, yavas ama guvenilir).",
        "parameters": {"type": "object", "properties": {
            "ip": {"type": "string", "description": "hedef IP"},
            "full": {"type": "boolean", "description": "true = daha genis port araligi"}},
            "required": ["ip"]}}},
    {"type": "function", "function": {
        "name": "remember",
        "description": "Kalici bir bulguyu KAYDET (yeni oturumlarda sana geri yuklenir). Gecici/onemsiz sey KAYDETME.",
        "parameters": {"type": "object", "properties": {
            "note": {"type": "string", "description": "kaydedilecek kisa, somut bulgu"}},
            "required": ["note"]}}},
    {"type": "function", "function": {
        "name": "recall",
        "description": "Gecmis oturumlardan kaydettigin notlari getir/ara. query bos ise son notlar, dolu ise eslesen satirlar.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "istege bagli arama terimi"}}}}},
    {"type": "function", "function": {
        "name": "kb_search",
        "description": "Yerel bilgi tabaninda semantik ara: platform komutlari, guvenlik/gelistirme notlari, playbook. "
                       "Bir arac/teknik/komut/sozdizimden EMIN DEGILSEN ezbere uydurma — BURAYA sor.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "arama sorgusu"}},
            "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "read_file",
        "description": "Bir dosyayi OKU (satir numarali). Duz metin, kod, PDF, Word okur. Buyuk dosyada offset/limit.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "dosya yolu"},
            "offset": {"type": "integer", "description": "baslangic satiri (1'den)"},
            "limit": {"type": "integer", "description": "kac satir (varsayilan 400)"}},
            "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "write_file",
        "description": "Dosyaya YAZ (yoksa olusturur, varsa TAMAMEN degistirir; klasorleri de acar).",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "dosya yolu"},
            "content": {"type": "string", "description": "dosyanin TAM yeni icerigi"}},
            "required": ["path", "content"]}}},
    {"type": "function", "function": {
        "name": "edit_file",
        "description": "Var olan dosyada bir metni DEGISTIR (birebir bul-degistir). Once read_file ile oku, old_text'i birebir kopyala.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "dosya yolu"},
            "old_text": {"type": "string", "description": "dosyada birebir gecen eski metin (tek yerde gecmeli)"},
            "new_text": {"type": "string", "description": "yerine yazilacak yeni metin"},
            "replace_all": {"type": "boolean", "description": "true = her gectigi yeri degistir"}},
            "required": ["path", "old_text", "new_text"]}}},
    {"type": "function", "function": {
        "name": "list_dir",
        "description": "Bir klasorun icindekileri listele (ad, boyut, tarih).",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "klasor yolu (bos = bulunulan klasor)"}}}}},
    {"type": "function", "function": {
        "name": "search_files",
        "description": "Dosyalarin ICINDE metin/regex ara (grep).",
        "parameters": {"type": "object", "properties": {
            "pattern": {"type": "string", "description": "aranacak metin ya da regex"},
            "path": {"type": "string", "description": "aranacak klasor ya da dosya (bos = bulunulan klasor)"},
            "glob": {"type": "string", "description": "istege bagli dosya filtresi, or. '*.py'"}},
            "required": ["pattern"]}}},
    {"type": "function", "function": {
        "name": "find_files",
        "description": "Dosya/klasoru ADINDAN bul (buyuk-kucuk harf duyarsiz, parca ad yeter).",
        "parameters": {"type": "object", "properties": {
            "name": {"type": "string", "description": "dosya adi ya da parcasi, or. 'rapor' ya da '*.pdf'"},
            "path": {"type": "string", "description": "nerede aranacak (bos = ev klasoru)"}},
            "required": ["name"]}}},
    {"type": "function", "function": {
        "name": "web_search",
        "description": "Internette ara (DuckDuckGo). Guncel/bilmedigin bilgi (haber, fiyat, hava, surum, CVE, belge) icin. "
                       "Sonuctan emin olmak icin fetch_url ile kaynagi oku.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "arama sorgu"}},
            "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "fetch_url",
        "description": "Bir web sayfasini (ya da PDF linkini) ac ve duz metnini oku.",
        "parameters": {"type": "object", "properties": {
            "url": {"type": "string", "description": "tam adres (https://...)"}},
            "required": ["url"]}}},
    {"type": "function", "function": {
        "name": "run_python",
        "description": "Python kodu calistir (hesap, veri isleme, dosya donusturme). Cok satirli kod serbest; ciktiyi print ile ver.",
        "parameters": {"type": "object", "properties": {
            "code": {"type": "string", "description": "calistirilacak python kodu"}},
            "required": ["code"]}}},
    {"type": "function", "function": {
        "name": "see_image",
        "description": "Bir resim dosyasini incele: icindeki yaziyi oku (OCR) ve model gorebiliyorsa goruntuyu de bak.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "resim dosyasi yolu"}},
            "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "clipboard",
        "description": "Pano (kopyala-yapistir): action='oku' panodaki metni getirir (YALNIZ Patron panodakini isterse), action='yaz' text'i panoya koyar.",
        "parameters": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["oku", "yaz"]},
            "text": {"type": "string", "description": "yaz icin panoya konacak metin"},
            "patron_istegi": {"type": "string", "description": "oku icin: Patron'un panoyu isteyen cumlesi"}},
            "required": ["action"]}}},
    {"type": "function", "function": {
        "name": "notify",
        "description": "Patron'a sistem bildirimi gonder (uzun is bitince 'BITTI PATRON' gibi).",
        "parameters": {"type": "object", "properties": {
            "message": {"type": "string"}}, "required": ["message"]}}},
    {"type": "function", "function": {
        "name": "net_doctor",
        "description": "Internet/WiFi sorununu TESHIS et (WiFi acik mi, IP var mi, modem/gateway, internet, DNS) ve fix=true ise "
                       "guvenli onarimi yap (WiFi kapat-ac, kayitli aga yeniden baglan) sonra tekrar test et.",
        "parameters": {"type": "object", "properties": {
            "fix": {"type": "boolean", "description": "true = sorun varsa onarmayi dene"}}}}},
    {"type": "function", "function": {
        "name": "plan",
        "description": "Cok adimli iste GOREV LISTESI tut ve Patron'a goster. Karmasik iste ILK once plan yaz.",
        "parameters": {"type": "object", "properties": {
            "adimlar": {"type": "array", "items": {"type": "object", "properties": {
                "adim": {"type": "string"}, "durum": {"type": "string", "enum": ["bekliyor", "suruyor", "bitti"]}},
                "required": ["adim", "durum"]}}},
            "required": ["adimlar"]}}},
    {"type": "function", "function": {
        "name": "bg_start",
        "description": "UZUN suren komutu (indirme, build, tarama) ARKA PLANDA baslat; hemen is kimligi doner. "
                       "Sonra bg_status ile ciktisini kontrol et.",
        "parameters": {"type": "object", "properties": {
            "command": {"type": "string", "description": "arka planda calisacak kabuk komutu"}},
            "required": ["command"]}}},
    {"type": "function", "function": {
        "name": "bg_status",
        "description": "Arka plan isinin durumu (suruyor/bitti, cikis kodu) ve son cikti satirlari. id bos ise butun isler.",
        "parameters": {"type": "object", "properties": {
            "id": {"type": "string", "description": "bg_start'in verdigi is kimligi"}}}}},
]

def tool_to_command(name, args):
    """Arac cagrisini somut kabuk komutuna cevir. Donus: (komut|None, is_raw)."""
    if name == "run_bash":
        return (args.get("command", "") or "").strip() or None, True
    if name == "port_scan":
        ip = (args.get("ip", "") or "").strip()
        if not ip: return None, False
        return f"ql-portscan {ip} {'--full' if args.get('full') else ''}", False
    return None, False

def guard_raw(cmd):
    """Serbest run_bash komutu icin koruma. Donus: (ok, model_geri_bildirimi|None)."""
    if len(cmd) > 600 or re.search(r'(.{25,}?)\1{2,}', cmd):
        return False, ("O komut cok uzun/karmasik/tekrarli oldugu icin CALISTIRMADIM. TEK BASIT komut ver.")
    return True, None

def execute(cmd):
    """Komutu calistir, (kisaltilmis) ciktiyi dondur."""
    try:
        if IS_WIN:
            p = subprocess.run(["powershell", "-NoProfile", "-Command", cmd],
                               capture_output=True, text=True, timeout=600)
            out = (p.stdout + p.stderr).strip()
        else:
            if re.search(r'(^|\s)sudo(\s|$)', cmd):
                print(f"{C['g']}(sudo — sifre sorabilir, dogrudan terminalde){C['x']}")
                subprocess.run(cmd, shell=True, executable="/bin/bash")
                out = "(sudo komut calistirildi; cikti kullaniciya gosterildi)"
            else:
                p = subprocess.run(cmd, shell=True, executable="/bin/bash", capture_output=True, text=True, timeout=600)
                out = (p.stdout + p.stderr).strip()
    except subprocess.TimeoutExpired:
        out = "[komut 600s zaman asimina ugradi]"
    except Exception as e:
        out = f"[hata: {e}]"
    if len(out) > 16000:
        out = out[:16000] + "\n...[kisaltildi]"
    return out

def append_tool(msgs, call, output):
    """Arac sonucunu konusma gecmisine dogru protokolle ekle."""
    if call.get("_fence"):
        cmd = call["function"]["arguments"].get("command", "")
        msgs.append({"role": "user", "content": f"Output of `{cmd}`:\n{output}"})
    else:
        m = {"role": "tool", "content": output,
             "tool_name": call.get("function", {}).get("name", "run_bash")}
        msgs.append(m)

# ---- KALICI HAFIZA (oturumlar arasi) ------------------------------------------
MEM_DIR  = os.path.join(os.path.expanduser("~"), ".qwenlite", "memory")
MEM_FILE = os.path.join(MEM_DIR, "engagement.md")
SESS_DIR = os.path.join(os.path.expanduser("~"), ".qwenlite", "sessions")
SESS_JSON = os.path.join(SESS_DIR, "son.json")
SESS_FILE = os.path.join(SESS_DIR, time.strftime("%Y%m%d-%H%M%S") + ".log")

def mem_append(note):
    try:
        os.makedirs(MEM_DIR, exist_ok=True)
        with open(MEM_FILE, "a", encoding="utf-8") as f:
            f.write(f"- [{time.strftime('%Y-%m-%d %H:%M')}] {note.strip()}\n")
        return True
    except Exception:
        return False

def mem_read(query=""):
    try:
        if not os.path.exists(MEM_FILE): return ""
        txt = open(MEM_FILE, encoding="utf-8").read()
    except Exception:
        return ""
    if query:
        hits = [l for l in txt.splitlines() if query.lower() in l.lower()]
        return "\n".join(hits[-60:])
    return txt[-4000:]

def sess_log(line):
    try:
        os.makedirs(SESS_DIR, exist_ok=True)
        with open(SESS_FILE, "a", encoding="utf-8") as f:
            f.write(line.rstrip() + "\n")
    except Exception:
        pass

def save_session(msgs):
    try:
        os.makedirs(SESS_DIR, exist_ok=True)
        keep = [{k: v for k, v in m.items() if k != "images"} for m in msgs if m.get("role") != "system"]
        tmp = SESS_JSON + ".tmp"
        json.dump({"model": MODEL, "zaman": time.strftime("%Y-%m-%d %H:%M"), "msgs": keep},
                  open(tmp, "w", encoding="utf-8"), ensure_ascii=False)
        os.replace(tmp, SESS_JSON)
    except Exception:
        pass

def load_session():
    try:
        d = json.load(open(SESS_JSON, encoding="utf-8")); return d.get("msgs") or [], d.get("zaman", "?")
    except Exception:
        return [], None

# ---- DOSYA + WEB ARACLARI (yalniz python stdlib) -------------------------------
TEXT_LIMIT = 40000
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"
SKIP_DIRS = (".git", "node_modules", ".venv", "__pycache__", "AppData", ".Trash", "$RECYCLE.BIN")

def _path(p):
    return os.path.abspath(os.path.expanduser((p or "").strip() or "."))

def _int(v, d):
    try: return max(int(v), 1)
    except Exception: return d

def _hsize(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024: return f"{n:.0f}{u}"
        n /= 1024
    return f"{n:.1f}TB"

def _confirm(what):
    if AUTO: return True
    a = input(f"{C['y']}> {what} [Enter=evet/h=hayir]:{C['x']} ").strip().lower()
    return a != "h"

def _clip(s, n=TEXT_LIMIT):
    return s if len(s) <= n else s[:n] + f"\n...[kisaltildi; toplam {len(s)} karakter]"

def _pdf_text(path):
    try:
        r = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True, timeout=180)
        return r.stdout
    except FileNotFoundError:
        return None

def _html_text(t):
    t = re.sub(r"(?is)<!--.*?-->", " ", t)
    t = re.sub(r"(?is)<(script|style|nav|header|footer|noscript|svg|form)[^>]*>.*?</\1>", " ", t)
    t = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>|</h\d>|</li>", "\n", t)
    import html as _h
    t = _h.unescape(re.sub(r"<[^>]+>", " ", t)).replace("\xa0", " ")
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t).strip()

def _did_you_mean(p):
    """Olmayan yol icin: en derin VAR OLAN ust klasorde ayni adli dosyayi ara."""
    base = os.path.basename(p.rstrip("\\/"))
    root = os.path.dirname(p)
    while root and not os.path.isdir(root): root = os.path.dirname(root)
    if not base or not root or root in ("/", "\\", os.path.splitdrive(root)[0] + os.sep): return ""
    try:
        hits = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            if base.lower() in [d.lower() for d in dirnames] or base.lower() in [f.lower() for f in filenames]:
                hits.append(os.path.join(dirpath, base))
            if len(hits) >= 5 or len(dirpath.split(os.sep)) > len(root.split(os.sep)) + 6:
                break
    except Exception:
        hits = []
    return (" — bunu mu demek istedin: " + " | ".join(hits)) if hits else ""

def f_read(a):
    p = _path(a.get("path"))
    if not os.path.exists(p): return f"[dosya yok: {p}{_did_you_mean(p)}]"
    if os.path.isdir(p): return f"[bu bir klasor: {p} — list_dir kullan]"
    ext = os.path.splitext(p)[1].lower()
    try:
        if ext == ".pdf":
            txt = _pdf_text(p)
            if txt is None: return "[pdftotext kurulu degil (poppler); metin okunamadi]"
            if not txt.strip(): return "[PDF metin katmani yok (taranmis goruntu olabilir)]"
        elif ext == ".ipynb":
            nb = json.load(open(p, encoding="utf-8"))
            parts = []
            for i, c in enumerate(nb.get("cells", []), 1):
                parts.append(f"# --- hucre {i} [{c.get('cell_type')}] ---\n" + "".join(c.get("source", [])))
                for o in c.get("outputs", [])[:3]:
                    t = "".join(o.get("text", []) or o.get("data", {}).get("text/plain", []))
                    if t: parts.append("# cikti:\n" + t[:2000])
            txt = "\n".join(parts)
        elif ext in (".docx", ".doc", ".rtf", ".odt"):
            if IS_WIN:
                r = _ps(f"(New-Object -ComObject Word.Application).Documents.Open('{p}').Content.Text", 90)
                txt = r if r else "[Word COM ile okunamadi]"
            else:
                try:
                    txt = subprocess.run(["textutil", "-convert", "txt", "-stdout", p],
                                         capture_output=True, text=True, timeout=60).stdout
                except Exception:
                    txt = "[Word okuma araci yok]"
        else:
            with open(p, "rb") as f: raw = f.read(8_000_000)
            if b"\x00" in raw[:8000]:
                return f"[ikili (binary) dosya, metin degil: {p}, {_hsize(os.path.getsize(p))}]"
            txt = raw.decode("utf-8", errors="replace")
    except Exception as e:
        return f"[okunamadi: {e}]"
    lines = txt.splitlines()
    off, lim = _int(a.get("offset"), 1), _int(a.get("limit"), 400)
    part = lines[off - 1: off - 1 + lim]
    body = "\n".join(f"{i:>5}\t{l}" for i, l in enumerate(part, off))
    end = off - 1 + len(part)
    head = f"[{p} — toplam {len(lines)} satir; {off}-{end} arasi]"
    tail = f"\n[... {len(lines) - end} satir daha var: offset={end + 1} ile devam et]" if end < len(lines) else ""
    return head + "\n" + _clip(body) + tail

def f_write(a):
    p = _path(a.get("path")); content = a.get("content")
    if content is None: return "[content eksik — dosyanin tam icerigini ver]"
    if not isinstance(content, str): content = json.dumps(content, ensure_ascii=False, indent=2)
    if not _confirm(f"Dosyaya yaz? {p} ({len(content)} karakter)"): return "Kullanici reddetti."
    try:
        os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
        existed = os.path.exists(p)
        with open(p, "w", encoding="utf-8") as f: f.write(content)
    except Exception as e:
        return f"[yazilamadi: {e}]"
    return f"[{'guncellendi' if existed else 'olusturuldu'}: {p} — {len(content.splitlines())} satir, {_hsize(len(content.encode()))}]"

_LINENO = re.compile(r"^\s*\d+\t")

def _loose_find(txt, old):
    olines = [_LINENO.sub("", l) for l in old.strip("\n").split("\n")]
    key = [l.strip() for l in olines]
    if not any(key): return None
    flines = txt.split("\n"); hits = []
    for i in range(len(flines) - len(key) + 1):
        if [l.strip() for l in flines[i:i + len(key)]] == key: hits.append(i)
    if len(hits) != 1: return None
    i = hits[0]
    return "\n".join(flines[i:i + len(key)])

def f_edit(a):
    p = _path(a.get("path")); old = a.get("old_text") or ""; new = a.get("new_text")
    if not old or new is None: return "[old_text ve new_text gerekli]"
    if not os.path.isfile(p): return f"[dosya yok: {p}{_did_you_mean(p)}]"
    try: txt = open(p, encoding="utf-8").read()
    except Exception as e: return f"[okunamadi: {e}]"
    n = txt.count(old)
    if n == 0:
        real = _loose_find(txt, old)
        if real is None:
            return "[old_text dosyada bulunamadi — once read_file ile oku, satir numarasi OLMADAN metni aynen kopyala]"
        ind = re.match(r"\s*", real).group(0)
        nl = [_LINENO.sub("", l) for l in new.split("\n")]
        if nl and not nl[0].startswith(ind):
            base = re.match(r"\s*", nl[0]).group(0)
            nl = [ind + l[len(base):] if l.startswith(base) else l for l in nl]
        old, new, n = real, "\n".join(nl), 1
    allr = bool(a.get("replace_all"))
    if n > 1 and not allr: return f"[old_text {n} yerde geciyor — daha fazla cevre metin ekle ya da replace_all=true ver]"
    if not _confirm(f"Dosyayi duzenle? {p} ({n if allr else 1} degisiklik)"): return "Kullanici reddetti."
    txt = txt.replace(old, new) if allr else txt.replace(old, new, 1)
    try:
        with open(p, "w", encoding="utf-8") as f: f.write(txt)
    except Exception as e:
        return f"[yazilamadi: {e}]"
    return f"[duzenlendi: {p} — {n if allr else 1} yer degisti]"

def f_list(a):
    p = _path(a.get("path"))
    if not os.path.isdir(p): return f"[klasor yok: {p}{_did_you_mean(p)}]"
    try: names = sorted(os.listdir(p), key=str.lower)
    except Exception as e: return f"[listelenemedi: {e}]"
    rows = []
    for n in names[:400]:
        fp = os.path.join(p, n)
        try:
            st = os.stat(fp); d = os.path.isdir(fp)
            rows.append(f"{n}{'/' if d else ''}\t{'' if d else _hsize(st.st_size)}\t"
                        f"{time.strftime('%Y-%m-%d %H:%M', time.localtime(st.st_mtime))}")
        except Exception:
            rows.append(n)
    more = f"\n[... {len(names) - 400} oge daha]" if len(names) > 400 else ""
    return f"[{p} — {len(names)} oge]\n" + "\n".join(rows) + more

def f_search(a):
    pat = a.get("pattern") or ""
    if not pat: return "[pattern gerekli]"
    p = _path(a.get("path"))
    if IS_WIN:
        # pure-python grep (Windows'ta grep yok; findstr regexleri zayif)
        hits = []
        try:
            for dirpath, dirnames, filenames in os.walk(p):
                dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
                for fn in filenames:
                    if a.get("glob") and not glob.fnmatch.fnmatch(fn.lower(), a["glob"].lower()): continue
                    fp = os.path.join(dirpath, fn)
                    try:
                        if os.path.getsize(fp) > 5_000_000: continue
                        t = open(fp, encoding="utf-8", errors="replace").read()
                        for i, l in enumerate(t.splitlines(), 1):
                            if re.search(pat, l): hits.append(f"{fp}:{i}:{l[:200]}")
                        if len(hits) >= 200: break
                    except Exception: continue
                if len(hits) >= 200: break
        except Exception as e:
            return f"[arama hatasi: {e}]"
    else:
        cmd = ["grep", "-rnIE", "--color=never"]
        for d in SKIP_DIRS: cmd.append(f"--exclude-dir={d}")
        if a.get("glob"): cmd.append(f"--include={a['glob']}")
        cmd += ["-e", pat, p]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        except subprocess.TimeoutExpired:
            return "[arama 90 sn'de bitmedi — daha dar bir klasor ver]"
        hits = r.stdout.splitlines()
    if not hits: return f"[eslesme yok: '{pat}' — {p}]"
    out = "\n".join(l[:300] for l in hits[:200])
    return f"[{len(hits)} eslesme]\n" + out + (f"\n[... {len(hits) - 200} eslesme daha]" if len(hits) > 200 else "")

def f_find(a):
    name = (a.get("name") or "").strip()
    if not name: return "[name gerekli]"
    p = _path(a.get("path") or "~")
    hits = []
    try:
        for dirpath, dirnames, filenames in os.walk(p):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for x in dirnames + filenames:
                if name.lower() in x.lower(): hits.append(os.path.join(dirpath, x))
            if len(hits) >= 150: break
    except Exception as e:
        return f"[arama hatasi: {e}]"
    if not hits: return f"[bulunamadi: {name} — {p}]"
    return f"[{len(hits)} sonuc]\n" + "\n".join(hits[:150]) + (f"\n[... daha fazlasi: daha dar yol ver]" if len(hits) >= 150 else "")

# ---- WEB ---------------------------------------------------------------------
def _http(url, data=None, timeout=40):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept-Language": "tr,en;q=0.8"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(15_000_000), r.headers.get("content-type", "")

def f_web(a):
    q = (a.get("query") or "").strip()
    if not q: return "[query gerekli]"
    import html as _h
    from urllib.parse import urlencode, urlparse, parse_qs, unquote
    try:
        raw, _ = _http("https://html.duckduckgo.com/html/", data=urlencode({"q": q}).encode())
    except Exception as e:
        return f"[arama basarisiz: {e}]"
    t = raw.decode("utf-8", errors="replace"); out = []
    for href, title, rest in re.findall(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>(.*?)(?=class="result__a"|$)', t, re.S):
        href = _h.unescape(href)
        if "duckduckgo.com/l/" in href:
            href = unquote(parse_qs(urlparse(href).query).get("uddg", [href])[0])
        if href.startswith("//"): href = "https:" + href
        if "duckduckgo.com" in href or "ad_domain" in href: continue
        sn = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', rest, re.S)
        clean = lambda s: _h.unescape(re.sub(r"<[^>]+>", "", s)).strip()
        out.append(f"{len(out) + 1}. {clean(title)}\n   {href}\n   {clean(sn.group(1)) if sn else ''}")
        if len(out) >= 8: break
    return ("[web sonuclari: " + q + "]\n" + "\n".join(out)) if out else f"[sonuc yok: {q}]"

def f_fetch(a):
    url = (a.get("url") or "").strip()
    if not re.match(r"^https?://", url): return "[gecerli bir http(s) adresi ver]"
    try:
        raw, ct = _http(url)
    except Exception as e:
        return f"[sayfa acilamadi: {e}]"
    if "pdf" in ct.lower() or raw[:5] == b"%PDF-":
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f: f.write(raw); tmp = f.name
        try: txt = _pdf_text(tmp) or "[PDF metni cikarilamadi]"
        finally:
            try: os.unlink(tmp)
            except Exception: pass
    else:
        m = re.search(rb'charset=["\']?([\w-]+)', raw[:3000]) or re.search(rb"charset=([\w-]+)", ct.encode())
        enc = m.group(1).decode() if m else "utf-8"
        try: txt = raw.decode(enc, errors="replace")
        except LookupError: txt = raw.decode("utf-8", errors="replace")
        txt = _html_text(txt)
    return f"[{url}]\n" + _clip(txt, 20000)

# ---- AGBUL (wifi/scan/net/port: platform'a gore) -------------------------------
def _wifi_scan():
    if IS_WIN:
        return _ps("netsh wlan show networks mode=bssid | Select-String 'SSID|Signal|Channel|BSSID'", 40)
    if IS_MAC:
        # Tahoe'da airport binary kaldirildi; system_profiler ag bloklarini dondurur (SSID'ler redacted gelir)
        return _sh("system_profiler SPAirPortDataType 2>/dev/null | "
                   "sed -n '/Current Network Information/,$p' | grep -vE '^[[:space:]]*$' | head -100", 40)
    return _sh("nmcli dev wifi list 2>/dev/null || iwlist scan 2>/dev/null | grep -E 'SSID|Quality|Channel|Frequency'", 30)

def _net_scan():
    if IS_WIN:
        return _ps("$arp = arp -a | Select-String 'dynamic|statik'; $arp.Line", 60)
    return _sh("arp -a 2>/dev/null | head -40", 30)

def _port_scan_py(ip, full=False):
    """Pure-python connect scanner (std-only, admin gerekmez). Yaygin portlar."""
    ports = list(range(1, 1025)) if full else [21,22,23,25,53,80,110,111,135,139,143,443,445,993,995,1723,3306,3389,5900,8080,8443]
    open_ports = []
    import socket
    socket.setdefaulttimeout(1.0)
    threads = []
    lock = threading.Lock()
    def probe(p):
        try:
            with socket.create_connection((ip, p), timeout=1.0):
                with lock: open_ports.append(p)
        except Exception:
            pass
    for p in ports:
        t = threading.Thread(target=probe, args=(p,), daemon=True)
        threads.append(t); t.start()
        if len(threads) >= 200:
            for t in threads: t.join(2)
            threads = []
    for t in threads: t.join(2)
    open_ports.sort()
    if not open_ports: return f"[{ip} — acik port yok (yaygin {len(ports)} port tarandi)]"
    return f"[{ip} — acik portlar: {', '.join(map(str, open_ports))}]"

def _net_doctor(fix=False):
    """Internet teshisi (platform'a gore) + guvenli onarim."""
    rap = []
    if IS_WIN:
        ip_out = _ps("(Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.IPAddress -notlike '169.*' -and $_.IPAddress -ne '127.0.0.1'} | Select-Object -First 1).IPAddress", 20)
        gw_out = _ps("(Get-NetRoute -DestinationPrefix '0.0.0.0/0' | Sort-Object RouteMetric | Select-Object -First 1).NextHop", 20)
        wl = _ps("netsh wlan show interfaces | Select-String 'State|SSID|Signal'", 20)
        dns_ok = _sh_test("apple.com")
        inet_ok = _sh_test("1.1.1.1")
        web_ok = _http_ok("http://www.msftconnecttest.com/connecttest.txt", "Microsoft Connect Test")
        rap.append(f"WiFi: {wl or '-'}")
        rap.append(f"IP: {ip_out or 'YOK'}  Gateway: {gw_out or 'YOK'}")
        rap.append(f"DNS: {'ok' if dns_ok else 'YOK'}  Internet(1.1.1.1): {'ok' if inet_ok else 'YOK'}  Web: {'ok' if web_ok else 'YOK'}")
        if not inet_ok and fix:
            rap.append("ONARIM: ipconfig /flushdns + winsock reset denenecek (yeni shell gerekebilir).")
            _ps("ipconfig /flushdns", 20)
        return "\n".join(rap)
    dev = _sh("networksetup -listallhardwareports | awk '/Wi-Fi/{getline; print $2; exit}'", 10) or "en0"
    s_ip = _sh(f"ipconfig getifaddr {dev}", 10)
    gw = _sh("route -n get default 2>/dev/null | awk '/gateway:/{print $2}'", 10)
    loss_gw = _loss(gw) if gw else 100.0
    loss_in = _loss("1.1.1.1")
    dns_ok = _sh_test("apple.com")
    web_ok = _http_ok("http://captive.apple.com/hotspot-detect.html", "Success")
    rap.append(f"IP: {s_ip or 'YOK'}  Gateway: {gw or 'YOK'}")
    rap.append(f"modem_kayip=%{loss_gw:.0f} internet_kayip=%{loss_in:.0f} DNS: {'ok' if dns_ok else 'YOK'} Web: {'ok' if web_ok else 'YOK'}")
    if not loss_in < 100 and fix:
        _sh(f"networksetup -setairportpower {dev} off", 15); time.sleep(3)
        _sh(f"networksetup -setairportpower {dev} on", 15)
        rap.append("ONARIM: WiFi kapat-ac yapildi; ~20 sn icinde baglanmayi dene.")
    return "\n".join(rap)

def _loss(host):
    out = _sh(f"ping -c 3 -t 6 {shlex.quote(host)}" if not IS_WIN else f"ping -n 3 -w 6000 {host}", 14)
    m = re.search(r"([\d.]+)% (?:packet )?loss", out)
    return float(m.group(1)) if m else 100.0

def _sh_test(host):
    import socket
    socket.setdefaulttimeout(6)
    try: socket.gethostbyname(host); return True
    except Exception: return False

def _http_ok(url, needle):
    try:
        with urllib.request.urlopen(url, timeout=8) as r:
            return needle in r.read(2000).decode("utf-8", "replace")
    except Exception:
        return False

def _sh(cmd, t=20):
    try: return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=t).stdout.strip()
    except Exception: return ""

# ---- OCR / GORSEL -------------------------------------------------------------
def _look(path, label):
    """OCR metni dondur; model gorebiliyorsa resmi modele ekle (Ollama images)."""
    txt = ""
    seen = ""
    if _has_vision():
        try:
            import base64
            from PIL import Image  # optional; falls back to raw bytes
        except Exception:
            Image = None
        try:
            with open(path, "rb") as f: raw = f.read()
            # buyuk resmi kucult (Ollama limitleri): Pillow varsa kullan, yoksa ham gecir
            if Image and len(raw) > 3_000_000:
                import io
                img = Image.open(io.BytesIO(raw)); img.thumbnail((1600, 1600))
                buf = io.BytesIO(); img.save(buf, format="JPEG", quality=80); raw = buf.getvalue()
            PENDING_IMAGES.append(base64.b64encode(raw).decode()); seen = " Goruntunun kendisi de sana eklendi, ona da bak."
        except Exception:
            pass
    if not txt and not seen:
        return f"[{label}: {path}] (OCR araci kurulu degil; model gorebiliyorsa goruntu eklendi)"
    return f"[{label}: {path}]{seen}\nOKUNAN YAZI (OCR):\n" + (_clip(txt, 12000) if txt else "(yazi bulunamadi)")

PENDING_IMAGES = []
_VISION = None

def _has_vision():
    global _VISION
    if _VISION is None:
        try:
            req = urllib.request.Request(HOST + "/api/show", data=json.dumps({"model": MODEL}).encode(),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                _VISION = "vision" in (json.loads(r.read()).get("capabilities") or [])
        except Exception:
            _VISION = False
    return _VISION

def f_see(a):
    p = _path(a.get("path"))
    if not os.path.isfile(p): return f"[resim yok: {p}{_did_you_mean(p)}]"
    return _look(p, "resim")

# ---- PANo / BILDIRIM ----------------------------------------------------------
def f_clip(a):
    if (a.get("action") or "oku") == "yaz":
        t = a.get("text") or ""
        if IS_WIN:
            subprocess.run(["clip"], input=t, text=True, timeout=10)
        else:
            subprocess.run(["pbcopy"], input=t, text=True, timeout=10)
        return f"[panoya kondu: {len(t)} karakter]"
    ask = (a.get("patron_istegi") or "").strip()
    if len(ask) < 3 or not re.search(r"pano|kopyala|clipboard|yap[ıi][sş]t[ıi]r", ask, re.I):
        return "[pano OKUNMADI: Patron panoyu istemedi.]"
    if IS_WIN:
        t = _ps("Get-Clipboard -TextFormatType Text", 10)
    else:
        t = subprocess.run(["pbpaste"], capture_output=True, text=True, timeout=10).stdout
    return _clip(t, 16000) if t else "[pano bos]"

def f_notify(a):
    m = (a.get("message") or "Tamam Patron").strip()
    if IS_WIN:
        _ps(f"[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null; "
            f"$t = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]::"
            f"GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02); "
            f"$t.GetElementsByTagName('text').Item(0).AppendChild($t.CreateTextNode('QWEN LITE')) | Out-Null; "
            f"$t.GetElementsByTagName('text').Item(1).AppendChild($t.CreateTextNode('{m.replace(chr(39), '')}')) | Out-Null; "
            f"[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('QWEN LITE').Show("
            f"[Windows.UI.Notifications.ToastNotification]::new($t))", 15)
    else:
        subprocess.run(["osascript", "-e", "on run argv", "-e",
                        'display notification (item 1 of argv) with title "QWEN LITE" sound name "Glass"', "-e", "end run", m],
                       capture_output=True, timeout=15)
    return f"[bildirim gonderildi: {m[:80]}]"

# ---- PLAN / BG / PYTHON --------------------------------------------------------
PLAN_FILE = os.path.join(os.path.expanduser("~"), ".qwenlite", "plan.md")

def f_plan(a):
    items = a.get("adimlar") or []
    if isinstance(items, str):
        try: items = json.loads(items)
        except Exception: items = [{"adim": items, "durum": "bekliyor"}]
    mark = {"bitti": "[x]", "suruyor": "[>]", "bekliyor": "[ ]"}
    lines = [f"{mark.get((i.get('durum') or 'bekliyor'), '[ ]')} {i.get('adim', '')}" for i in items if isinstance(i, dict)]
    done = sum(1 for i in items if isinstance(i, dict) and i.get("durum") == "bitti")
    txt = f"PLAN ({done}/{len(lines)} bitti)\n" + "\n".join(lines)
    print(f"{C['c']}{txt}{C['x']}")
    try:
        os.makedirs(os.path.dirname(PLAN_FILE), exist_ok=True)
        open(PLAN_FILE, "w", encoding="utf-8").write(txt + "\n")
    except Exception: pass
    return txt

JOBS_DIR = os.path.join(os.path.expanduser("~"), ".qwenlite", "jobs")

def f_bg_start(a):
    cmd = (a.get("command") or "").strip()
    if not cmd: return "[command gerekli]"
    if not _confirm(f"Arka planda calistir? {cmd[:120]}"): return "Kullanici reddetti."
    os.makedirs(JOBS_DIR, exist_ok=True)
    jid = time.strftime("is-%H%M%S")
    log = os.path.join(JOBS_DIR, jid + ".log")
    if IS_WIN:
        wrapped = f"( {cmd} ) *>&1 | Out-File -FilePath '{log}' -Encoding utf8; \"[CIKIS KODU $LASTEXITCODE]\" | Out-File -Append -FilePath '{log}'"
        pr = subprocess.Popen(["powershell", "-NoProfile", "-Command", wrapped], start_new_session=True,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        wrapped = f"( {cmd} ) > {shlex.quote(log)} 2>&1; echo \"[CIKIS KODU $?]\" >> {shlex.quote(log)}"
        pr = subprocess.Popen(["/bin/bash", "-c", wrapped], start_new_session=True,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    json.dump({"pid": pr.pid, "cmd": cmd, "log": log}, open(os.path.join(JOBS_DIR, jid + ".json"), "w"))
    return f"[arka plan isi baslatildi: id={jid} pid={pr.pid}] durum icin bg_status(id='{jid}')"

def f_bg_status(a):
    jid = (a.get("id") or "").strip()
    metas = sorted(glob.glob(os.path.join(JOBS_DIR, (jid or "*") + ".json")))[-10:]
    if not metas: return "[arka plan isi yok]" if not jid else f"[is bulunamadi: {jid}]"
    out = []
    for mf in metas:
        m = json.load(open(mf)); i = os.path.basename(mf)[:-5]
        try: tail = open(m["log"], errors="replace", encoding="utf-8").read()[-3000:]
        except Exception: tail = ""
        code = re.search(r"\[CIKIS KODU (\d+)\]", tail)
        st = f"BITTI (cikis {code.group(1)})" if code else "SURUYOR"
        out.append(f"== {i} [{st}] {m['cmd'][:100]}\n" + ("\n".join(tail.splitlines()[-25:]) if jid else ""))
    return "\n".join(out)

def f_python(a):
    code = a.get("code") or ""
    if not code.strip(): return "[code gerekli]"
    if not _confirm(f"Python calistir? ({len(code.splitlines())} satir)"): return "Kullanici reddetti."
    os.makedirs(os.path.join(os.path.expanduser("~"), ".qwenlite", "tmp"), exist_ok=True)
    fn = os.path.join(os.path.expanduser("~"), ".qwenlite", "tmp", f"run_{int(time.time() * 1000)}.py")
    open(fn, "w", encoding="utf-8").write(code)
    py = "python" if IS_WIN else "python3"
    try:
        p = subprocess.run([py, fn], capture_output=True, text=True, timeout=600)
        out = (p.stdout + (("\n[stderr]\n" + p.stderr) if p.stderr.strip() else "")).strip()
        return _clip(out or f"(cikti yok, cikis kodu {p.returncode})", 16000)
    except subprocess.TimeoutExpired:
        return "[python 600 sn'de bitmedi]"
    finally:
        try: os.unlink(fn)
        except Exception: pass

def f_net_tool(a):
    return _net_doctor(bool(a.get("fix")))

def f_wifi_scan(a):
    out = _wifi_scan()
    # macOS SSID'leri <redacted> dondurur; modele guvenilir bir sayi ver ki uydurmasin
    nets = sum(1 for l in out.splitlines() if "<redacted>" in l) or \
           sum(1 for l in out.splitlines() if re.search(r"SSID\s*:", l))
    if nets:
        out = f"[wifi_scan: {nets} ag bulundu (asagidaki detay; ag adlari gizli olabilir)]\n" + out
    return out

def f_net_scan(a):
    return _net_scan()

def f_port_scan(a):
    ip = (a.get("ip") or "").strip()
    if not ip: return "[ip gerekli]"
    return _port_scan_py(ip, bool(a.get("full")))

def f_kb_search(args):
    """Yerel playbook aramasi: QWENLITE'in kendi kılavuzlarinda grep (ezbere uydurma yerine)."""
    q = (args.get("query", "") or "").strip()
    if not q: return "[bos sorgu]"
    here = os.path.dirname(os.path.abspath(__file__))
    roots = [os.path.join(here, "..", "docs"), os.path.join(here, "..", "tools")]
    hits, ql_ = [], q.lower().split()
    for root in roots:
        if not os.path.isdir(root): continue
        for dirpath, _dirs, files in os.walk(root):
            for fn in files:
                if not fn.lower().endswith((".md", ".txt", ".html", ".py", ".sh", ".ps1")): continue
                fp = os.path.join(dirpath, fn)
                try:
                    with open(fp, encoding="utf-8", errors="replace") as fh:
                        for i, line in enumerate(fh, 1):
                            low = line.lower()
                            if all(t in low for t in ql_):
                                hits.append(f"{os.path.relpath(fp, here)}:{i}: {line.strip()[:160]}")
                            if len(hits) >= 25: break
                except OSError: pass
                if len(hits) >= 25: break
            if len(hits) >= 25: break
    return "\n".join(hits) if hits else "[eslesme yok — kılavuzda bu konuda kayit yok]"

FILE_WEB_TOOLS = {"read_file": f_read, "write_file": f_write, "edit_file": f_edit, "list_dir": f_list,
                  "search_files": f_search, "find_files": f_find, "web_search": f_web, "fetch_url": f_fetch,
                  "run_python": f_python, "see_image": f_see, "clipboard": f_clip,
                  "notify": f_notify, "net_doctor": f_net_tool, "wifi_scan": f_wifi_scan,
                  "net_scan": f_net_scan, "port_scan": f_port_scan, "plan": f_plan,
                  "bg_start": f_bg_start, "bg_status": f_bg_status, "kb_search": f_kb_search}

def internal_tool(name, args):
    """Kabuk gerektirmeyen araclar (hafiza, dosya, web). Islerse sonuc string'i, yoksa None."""
    if name in FILE_WEB_TOOLS:
        sess_log(f"# {name} {json.dumps(args, ensure_ascii=False)[:300]}")
        try: return FILE_WEB_TOOLS[name](args)
        except Exception as e: return f"[{name} hata: {e}]"
    if name == "remember":
        note = (args.get("note", "") or "").strip()
        if not note: return "[bos not — kaydedilmedi]"
        ok = mem_append(note)
        sess_log(f"# REMEMBER: {note}")
        return f"[hafizaya kaydedildi] {note[:100]}" if ok else "[hafizaya yazilamadi]"
    if name == "recall":
        q = (args.get("query", "") or "").strip()
        r = mem_read(q)
        return r if r else "[hafiza bos — henuz kayit yok]"
    return None

def chat(msgs):
    payload = {"model": MODEL, "messages": msgs, "stream": False, "think": THINK,
               "keep_alive": os.environ.get("QL_KEEPALIVE", "30m"),
               "options": {"num_ctx": int(os.environ.get("QL_CTX", "32768")), "temperature": 0.2, "top_p": 0.9,
                           "num_predict": 4096, "repeat_penalty": 1.0}}
    if not PLAN:
        payload["tools"] = TOOLS
    for attempt in range(2):
        data = json.dumps(payload).encode()
        req = urllib.request.Request(HOST + "/api/chat", data=data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=1200) as r:
                return json.loads(r.read())["message"]
        except urllib.error.HTTPError as e:
            if e.code != 500 or attempt: raise
            payload["options"]["temperature"] = 0.5

def extract(text):
    m = re.search(r"```(?:bash|sh|shell|powershell|ps1)?\s*\n?(.*?)```", text, re.DOTALL)
    if not m: return None
    cmd = m.group(1).strip()
    cmd = "".join(c for c in cmd if c == "\n" or c == "\t" or (c.isprintable()))
    return cmd.strip() or None

_CJK = re.compile(r"[　-〿぀-ヿ㐀-䶿一-鿿豈-﫿＀-￯]+")
def clean_text(text):
    t = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    t = _CJK.sub("", t)
    t = "".join(c for c in t if c == "\n" or c.isprintable())
    t = "\n".join(l for l in t.split("\n") if l.strip())
    return re.sub(r"\n{3,}", "\n\n", t).strip()

def spin(stop):
    if not sys.stdout.isatty(): return
    t0 = time.time()
    frames = itertools.cycle("⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏")
    for ch in frames:
        if stop.is_set(): break
        _s = int(time.time() - t0)
        sys.stdout.write(f"\r{C['m']}↯{C['x']} {C['c']}{ch} dusunuyor {_s}s{C['x']}   ")
        sys.stdout.flush()
        time.sleep(0.1)
    sys.stdout.write("\r\033[K"); sys.stdout.flush()

def think(msgs):
    stop = threading.Event()
    t = threading.Thread(target=spin, args=(stop,), daemon=True); t.start()
    try: return chat(msgs)
    finally: stop.set(); t.join()

def _toks(ms):
    return sum(len(m.get("content") or "") + len(json.dumps(m.get("tool_calls") or "", ensure_ascii=False)) for m in ms) / 3.0

def _plain(messages, n=1200):
    p = {"model": MODEL, "messages": messages, "stream": False, "think": False,
         "options": {"num_ctx": int(os.environ.get("QL_CTX", "32768")), "temperature": 0.2, "num_predict": n}}
    req = urllib.request.Request(HOST + "/api/chat", data=json.dumps(p).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1200) as r:
        return json.loads(r.read())["message"].get("content", "")

def compact(msgs):
    """Konusma pencerenin ~%70'ine gelince eski kismi OZETLE."""
    ctx = int(os.environ.get("QL_CTX", "32768"))
    if _toks(msgs) < ctx * 0.70: return msgs
    head = [m for m in msgs if m.get("role") == "system"]
    body = [m for m in msgs if m.get("role") != "system"]
    keep_from, acc = len(body), 0
    for i in range(len(body) - 1, -1, -1):
        acc += _toks([body[i]])
        if acc > ctx * 0.30: break
        if body[i].get("role") == "user": keep_from = i
    if keep_from >= len(body):
        keep_from = max((i for i, m in enumerate(body) if m.get("role") == "user"), default=0)
    old, recent = body[:keep_from], body[keep_from:]
    for m in recent[:-6]:
        if m.get("role") == "tool" and len(m.get("content") or "") > 1500:
            m["content"] = m["content"][:1500] + "\n...[eski cikti kisaltildi]"
    if not old:
        return head + recent
    dump = "\n".join(f"{m.get('role')}: {(m.get('content') or '')[:1200]}"
                     + (f" [arac: {json.dumps(m.get('tool_calls'), ensure_ascii=False)[:300]}]" if m.get("tool_calls") else "")
                     for m in old)[-60000:]
    print(f"{C['g']}[konusma uzadi — eski kisim ozetleniyor...]{C['x']}")
    try:
        summ = _plain([{"role": "system", "content": "Konusma ozetleyicisisin. Turkce, madde madde, en fazla 350 kelime."},
                       {"role": "user", "content": "Asagidaki konusmayi ozetle: hedefler, yapilanlar, bulunan GERCEKLER "
                        "(dosya yollari, sayilar, komut sonuclari), yarim kalanlar, sonraki adim.\n\n" + dump}])
    except Exception as e:
        summ = f"(ozet alinamadi: {e}) Son konular: " + dump[-2000:]
    return head + [{"role": "user", "content": "[ONCEKI KONUSMANIN OZETI]\n" + summ},
                   {"role": "assistant", "content": "Anladim Patron, ozetten devam ediyorum."}] + recent

# ---- AGENT DONGUSU -------------------------------------------------------------
def _is_intent(content):
    t = (content or "").strip()
    if not t or t.endswith("?"): return False
    last = re.split(r"(?<=[.!?])\s+", t)[-1][-120:]
    return bool(re.search(
        r"(?i)\b(let me|i'll|i will|now i|next,? i|bakiyorum|bakalim|arayalim|arama yap|kontrol ediyorum)\b[^.]*[.:]?\s*$", last))

def _turn(msgs, user):
    """Bir gorev turu: mesaji ekler, 40 adima kadar otonom arac zinciri yurutur."""
    msgs.append({"role": "user", "content": user})
    steps = 0
    nudges = 0
    recent = []
    errstreak = 0
    while steps < 40:
            steps += 1
            msgs[:] = compact(msgs)
            try:
                msg = think(msgs)
            except Exception as e:
                print(f"{C['r']}Baglanti hatasi: {e}{C['x']}"); break
            msgs.append(msg)
            save_session(msgs)
            content = msg.get("content", "") or ""
            calls = msg.get("tool_calls") or []
            if PLAN:
                txt = clean_text(content) or content
                if txt: print(txt)
                break
            if not calls:
                fb = extract(content)
                if fb:
                    calls = [{"_fence": True, "function": {"name": "run_bash", "arguments": {"command": fb}}}]
            if not calls and nudges < 2 and _is_intent(content):
                nudges += 1
                txt = clean_text(content)
                if txt: print(txt)
                msgs.append({"role": "user", "content":
                    "Niyetini yazdin ama ARACI CAGIRMADIN. Soyledigin islemi SIMDI uygun araci cagirarak yap "
                    "(read_file / write_file / edit_file / search_files / web_search / run_bash ...). "
                    "Is zaten tamamen bittiyse sadece kisa sonucu yaz."})
                continue
            if not calls:
                txt = clean_text(content)
                if txt: print(txt)
                break
            intent = clean_text(content)
            if intent: print(intent)
            looped = False; final_echo = False
            for call in calls:
                fn = call.get("function", {}) or {}
                name = fn.get("name", "")
                args = fn.get("arguments", {})
                if isinstance(args, str):
                    try: args = json.loads(args)
                    except Exception: args = {"command": args}
                if not isinstance(args, dict): args = {}
                ires = internal_tool(name, args)
                if ires is not None:
                    arg1 = next((str(v) for v in args.values() if isinstance(v, str)), "")[:80]
                    first = ires.split("\n", 1)[0][:160]
                    print(f"{C['g']}{name} {arg1}  {first}{C['x']}")
                    append_tool(msgs, call, ires); continue
                cmd, is_raw = tool_to_command(name, args)
                if not cmd:
                    print(f"{C['r']}[gecersiz arac cagrisi: {name}]{C['x']}")
                    append_tool(msgs, call, f"[gecersiz/eksik arac cagrisi: {name} {args}]"); continue
                if is_raw:
                    me = re.match(r'^echo\s+(.+)$', cmd.strip()) if not IS_WIN else None
                    if me and not re.search(r'[|>;`&]|\$\(', cmd):
                        print(me.group(1).strip().strip('"').strip("'"))
                        append_tool(msgs, call, "(mesaj kullaniciya yazildi)"); final_echo = True; continue
                    ok, fb = guard_raw(cmd)
                    if not ok:
                        print(f"{C['r']}[guard: komut calistirilmadi, basit komut istendi]{C['x']}")
                        append_tool(msgs, call, fb); continue
                norm = re.sub(r"\s+", " ", cmd).strip()
                sig = norm[:40]
                if recent.count(norm) >= 1 or sum(1 for x in recent if x[:40] == sig) >= 2:
                    print(f"{C['r']}[ayni komutu tekrarliyor — dongu, durduruluyor]{C['x']}")
                    append_tool(msgs, call, "[ayni komut tekrari — atlandi]"); looped = True; continue
                recent.append(norm); recent = recent[-5:]
                if not AUTO:
                    okrun = input(f"{C['y']}> Calistir?{C['x']} {C['b']}{cmd}{C['x']} {C['y']}[Enter=evet/h=hayir]:{C['x']} ").strip().lower() != "h"
                    if not okrun:
                        append_tool(msgs, call, "Kullanici reddetti. Baska yaklasim dene ya da dur."); continue
                print(f"{C['g']}$ {cmd}{C['x']}")
                out = execute(cmd)
                sess_log(f"$ {cmd}\n{out[:800]}")
                if out: print(f"{C['g']}{out}{C['x']}")
                if re.search(r"(syntax error|command not found|illegal|not recognized|No such file|cannot|hata:|is not recognized)", out, re.I):
                    errstreak += 1
                else:
                    errstreak = 0
                append_tool(msgs, call, out if out else "(bos cikti, basarili)")
            if PENDING_IMAGES:
                msgs.append({"role": "user", "content": "(Arac ciktisindaki goruntu ektedir; ona bakarak devam et.)",
                             "images": PENDING_IMAGES[:]})
                PENDING_IMAGES.clear()
            if final_echo: break
            if looped: break
            if errstreak >= 3:
                print(f"{C['r']}[3 komut ust uste hata verdi — ajan takildi, durduruluyor]{C['x']}")
                break
    save_session(msgs)

def main():
    global THINK
    msgs = [{"role": "system", "content": SYSTEM}]
    _mem = mem_read()
    if _mem:
        msgs.append({"role": "system", "content":
            "KALICI HAFIZA — gecmis oturumlarda KENDI remember() ile kaydettigin GERCEK notlar. Bunlari kullan; "
            "zaten bildigini TEKRAR tarama. Yeni bulgu cikarsa yine remember() ile kaydet.\n" + _mem})
    if PLAN:
        msgs.append({"role": "system", "content":
            "PLAN MODU: HICBIR komut/arac CALISTIRMA. Gorevi adim adim coz — numarali liste: her adimda hangi araci "
            "hangi TAM komutla kullanacagin, neden, beklenen cikti. Sadece PLAN, icra YOK."})
    args = sys.argv[1:]
    if args and args[0] in ("devam", "--devam", "-c"):
        old, zaman = load_session()
        if old:
            msgs.extend(old)
            print(f"{C['g']}[son oturum geri yuklendi ({zaman}, {len(old)} mesaj)]{C['x']}")
        else:
            print(f"{C['y']}(kayitli oturum yok, yeni oturum){C['x']}")
        args = args[1:]
    one_shot = " ".join(args).strip() if args else None
    print(f"{C['m']}QWEN LITE{C['x']} — yerel asistan (internetsiz de calisir)  (model: {C['b']}{MODEL}{C['x']}"
          + (f"{C['y']} · PLAN MODU (icra yok){C['x']}" if PLAN else "") + ")")
    if _mem:
        _n = _mem.count("\n- ") + (1 if _mem.lstrip().startswith("- ") else 0)
        print(f"{C['g']}[hafiza yuklendi ({_n} kayit)]{C['x']}")
    print(f"{C['g']}Cikmak: exit  |  /derin = derin dusunme ({'ACIK' if THINK else 'kapali'})  /hizli = normal  |  Tek komut: qwen \"...\"{C['x']}\n")
    while True:
        if one_shot:
            user = one_shot; print(f"{C['c']}> {C['x']}{user}")
        else:
            try: user = input(f"{C['c']}> {C['x']}").strip()
            except (EOFError, KeyboardInterrupt): print(); break
        if user in ("exit", "quit", "/bye"): break
        if user in ("/derin", "/hizli", "/hızlı"):
            THINK = user == "/derin"
            print(f"{C['g']}[derin dusunme {'ACIK' if THINK else 'KAPALI'}]{C['x']}")
            continue
        if not user: continue
        _turn(msgs, user)
        if one_shot: break

if __name__ == "__main__":
    main()






