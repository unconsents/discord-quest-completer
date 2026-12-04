import asyncio,base64,hashlib,importlib,importlib.metadata as _md,json,os,random,re,shutil,subprocess,sys,time,zlib
from datetime import datetime, timezone

def _has(name):
    for n in {name,name.replace(".","-"),name.replace(".","_"),name.replace("-","_")}:
        try:
            _md.version(n);return True
        except _md.PackageNotFoundError:
            continue
    return False

def _pip(*args):
    return subprocess.run([sys.executable,"-m","pip",*args,"--disable-pip-version-check","-q"]).returncode==0

def _bootstrap():
    required=["aiohttp","colour","discord.py-self"]
    conflict=_has("discord.py")
    missing=[p for p in required if not _has(p)]
    if not conflict and not missing:return
    if conflict:
        print("discord.py is installed and conflicts with discord.py-self (both provide the 'discord' module), so it is being removed.")
        if not _pip("uninstall","-y","discord.py"):
            print("Failed to uninstall discord.py, please run: pip uninstall discord.py");sys.exit(1)
        if not _pip("install","--force-reinstall","--no-deps","discord.py-self"):
            print("Failed to install discord.py-self, please run: pip install discord.py-self");sys.exit(1)
    print("Installing required packages: "+", ".join(missing if missing else ["discord.py-self"]))
    if not _pip("install",*required):
        print("Package installation failed, please run: pip install "+" ".join(required));sys.exit(1)
    importlib.invalidate_caches()
    print("Packages ready.\n")

_bootstrap()

import aiohttp,discord
from aiohttp import web
from colour import Color

def _enable_vt():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if os.name=="nt":
        try:
            import ctypes
            k=ctypes.windll.kernel32;h=k.GetStdHandle(-11);m=ctypes.c_ulong()
            k.GetConsoleMode(h,ctypes.byref(m));k.SetConsoleMode(h,m.value|4)
        except Exception:
            pass

_enable_vt()

clr_dim   = "\033[38;2;128;112;165m"
clr_reset = "\033[0m"

grad_stops = [(112,62,214),(147,80,240),(182,110,250),(214,150,255),(240,205,255)]
ok_stops   = [(74,222,128),(34,197,94),(22,163,74)]
warn_stops = [(255,165,0),(235,120,0),(185,75,0)]
err_stops  = [(255,50,50),(215,30,40),(145,15,25)]
grad_acct  = ["\033[38;2;196;148;255m","\033[38;2;132;144;255m","\033[38;2;232;121;249m","\033[38;2;168;110;240m","\033[38;2;255;150;220m","\033[38;2;120;190;255m"]
grad_acct_hex = ["#c494ff","#8490ff","#e879f9","#a86ef0","#ff96dc","#78beff"]

NAME_PAD   = 28
TAG_PAD    = 12
BAR_WIDTH  = 20
NUM_PAD    = 5
STATUS_PAD = 10

_credits = zlib.decompress(base64.b64decode("eNrLTUxJVUiqVMjMS8tJzM1NTMrMySzJTC1WyM9TSMksTs4vSgEA7IkNUg==")).decode()
_key     = hashlib.sha256(_credits.encode()).digest()

def _unseal(data):
    return bytes(b^_key[i%len(_key)] for i,b in enumerate(base64.b64decode(data))).decode()

ansi_re = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
tty     = sys.stdout.isatty()
live_on = False
drawn   = 0
pending = False

def write(s):
    sys.stdout.write(s);sys.stdout.flush()

def ansi(rgb):
    return "\033[38;2;%d;%d;%dm"%rgb

def build_ramp(stops,steps=64):
    ramp=[]
    for a,b in zip(stops,stops[1:]):
        ca=Color(rgb=tuple(v/255 for v in a))
        cb=Color(rgb=tuple(v/255 for v in b))
        seg=[tuple(min(255,max(0,int(round(c*255)))) for c in col.rgb) for col in ca.range_to(cb,steps)]
        ramp.extend(seg if not ramp else seg[1:])
    return ramp

ramp      = build_ramp(grad_stops)
ok_ramp   = build_ramp(ok_stops)
warn_ramp = build_ramp(warn_stops)
err_ramp  = build_ramp(err_stops)

def ramp_at(t,target_ramp=None):
    r=target_ramp or ramp
    t=max(0.,min(t,1.))
    return r[int(t*(len(r)-1)+0.5)]

def grad_text(text,width=None,target_ramp=None):
    n=max((width or len(text))-1,1)
    return "".join(ansi(ramp_at(i/n,target_ramp))+ch if ch!=" " else ch for i,ch in enumerate(text))+clr_reset

def grad_ansi_safe(text,target_ramp):
    plain=ansi_re.sub("",text)
    n=max(len(plain)-1,1)
    res=[];vi=0;i=0;override=False
    while i<len(text):
        m=ansi_re.match(text,i)
        if m:
            seq=m.group();res.append(seq)
            override=(seq!=clr_reset)
            i=m.end();continue
        ch=text[i]
        if override or ch==" ":
            res.append(ch)
        else:
            res.append(ansi(ramp_at(vi/n,target_ramp))+ch)
        vi+=1;i+=1
    return "".join(res)+clr_reset

icon_info = ansi(ramp_at(0.5))
icon_ok   = ansi(ramp_at(0.0,ok_ramp))
icon_warn = ansi(ramp_at(0.0,warn_ramp))
icon_err  = ansi(ramp_at(0.0,err_ramp))
clr_ok    = ansi(ramp_at(0.15,ok_ramp))
clr_warn  = ansi(ramp_at(0.15,warn_ramp))
clr_err   = ansi(ramp_at(0.15,err_ramp))

_banner_lines = [
    ".▄▄▄  ▄• ▄▌▄▄▄ ..▄▄ · ▄▄▄▄▄",
    "▐▀•▀█ █▪██▌▀▄.▀·▐█ ▀. •██  ",
    "█▌·.█▌█▌▐█▌▐▀▀▪▄▄▀▀▀█▄ ▐█.▪",
    "▐█▪▄█·▐█▄█▌▐█▄▄▌▐█▄▪▐█ ▐█▌·",
    "·▀▀█.  ▀▀▀  ▀▀▀  ▀▀▀▀  ▀▀▀ ",
]
_banner_width = max(len(l) for l in _banner_lines)
_subtitle     = "Discord Quest Completer"

def centered(text,width,cols):
    return " "*max((cols-width)//2,0)+text

def build_banner():
    cols=shutil.get_terminal_size((120,30)).columns
    art=[centered(grad_text(l,_banner_width),_banner_width,cols) for l in _banner_lines]
    sub=centered(clr_dim+_subtitle+clr_reset,len(_subtitle),cols)
    cred=centered(grad_text(_credits),len(_credits),cols)
    return "\n"+"\n".join(art)+"\n"+sub+"\n"+cred+"\n"

def fmt_name(name):
    return (name[:NAME_PAD-3]+"...") if len(name)>NAME_PAD else name.ljust(NAME_PAD)

def fmt_bar(pct,width=BAR_WIDTH):
    filled=round(pct*width)
    bar="".join(ansi(ramp_at(i/max(width-1,1)))+"#" for i in range(filled))
    return bar+clr_dim+"-"*(width-filled)+clr_reset

def ts(at=None):
    return clr_dim+(at or datetime.now()).strftime("%H:%M:%S")+clr_reset

def pfx(tag,col):
    if not tag:return " "*(TAG_PAD+2)
    return f"{col}[{tag[:TAG_PAD].ljust(TAG_PAD)}]{clr_reset}"

rows       = {}
acct_order = []

status_style = {"done":clr_ok,"failed":clr_err}

def crop(line,cols):
    res=[];vis=0;i=0
    while i<len(line):
        m=ansi_re.match(line,i)
        if m:
            res.append(m.group());i=m.end();continue
        if vis<cols:
            res.append(line[i]);vis+=1
        i+=1
    return "".join(res)+clr_reset

def render_row(r):
    cur,tgt=r["cur"],r["tgt"]
    pct=min(cur/tgt,1.) if tgt else 1.
    status=r["status"]
    if status is None:
        rem=max(0,tgt-cur)
        cell=clr_dim+f"{int(rem//60):>3}:{int(rem%60):02d} left".ljust(STATUS_PAD)+clr_reset
    else:
        cell=status_style.get(status,clr_dim)+status.ljust(STATUS_PAD)+clr_reset
    nums=f"{int(cur):>{NUM_PAD}}/{str(int(tgt))+'s':<{NUM_PAD+1}}"
    return f"{ts(r['at'])}  {pfx(r['tag'],r['col'])}  {r['icon_col']}{r['icon']}{clr_reset}  {fmt_name(r['name'])}  {fmt_bar(pct)}  {clr_dim}{int(pct*100):>3}%  {nums}{clr_reset}  {cell}"

def sorted_rows():
    order={t:i for i,t in enumerate(acct_order)}
    return sorted(list(rows.values()),key=lambda r:order.get(r["tag"],0))

def clear_region():
    global drawn
    if drawn:write(f"\033[{drawn}A\r\033[J")
    drawn=0

def draw_region():
    global drawn
    cols=max(shutil.get_terminal_size((120,30)).columns-1,20)
    lines=[crop(render_row(r),cols) for r in sorted_rows()]
    if lines:write("".join(l+"\n" for l in lines))
    drawn=len(lines)

def out(line=""):
    if live_on and tty:
        clear_region();write(line+clr_reset+"\n");draw_region()
    else:
        write(line+clr_reset+"\n")

def refresh():
    global pending
    pending=False
    if live_on and tty:
        clear_region();draw_region()

def notify(r):
    global pending
    if not tty:
        out(render_row(r));return
    if pending:return
    pending=True
    asyncio.get_running_loop().call_later(0.1,refresh)

def live_start():
    global live_on
    live_on=True
    if tty:
        write("\033[?25l");draw_region()

def live_stop():
    global live_on
    if tty and live_on:
        clear_region();draw_region();write("\033[?25h")
    live_on=False

web_logs          = []
web_log_seq       = 0
ws_clients        = set()
acct_state        = {}
quest_pause_evs   = {}
col_hex_map       = dict(zip(grad_acct, grad_acct_hex))

def broadcast(evt_type,data):
    if not ws_clients:return
    payload=json.dumps({"type":evt_type,"data":data})
    try:
        loop=asyncio.get_running_loop()
    except RuntimeError:
        return
    for ws in list(ws_clients):
        if ws.closed:
            ws_clients.discard(ws);continue
        loop.create_task(_ws_send(ws,payload))

async def _ws_send(ws,payload):
    try:await ws.send_str(payload)
    except Exception:ws_clients.discard(ws)

def emit(icon,icon_col,body,tag="",col="",level="info"):
    global web_log_seq
    out(f"{ts()}  {pfx(tag,col)}  {icon_col}{icon}{clr_reset}  {body}")
    web_log_seq+=1
    entry={
        "id":web_log_seq,
        "time":datetime.now().strftime("%H:%M:%S"),
        "level":level,
        "tag":tag,
        "col":col_hex_map.get(col,"#b66efa") if col else "",
        "msg":ansi_re.sub("",body),
    }
    web_logs.append(entry)
    if len(web_logs)>1000:del web_logs[:len(web_logs)-1000]
    broadcast("log",entry)

def log_info(msg,tag="",col=""):
    emit(">",icon_info,msg,tag,col,"info")

def log_ok(msg,tag="",col=""):
    emit("+",icon_ok,grad_ansi_safe(msg,ok_ramp),tag,col,"ok")

def log_warn(msg,tag="",col=""):
    emit("!",icon_warn,grad_ansi_safe(msg,warn_ramp),tag,col,"warn")

def log_err(msg,tag="",col=""):
    emit("x",icon_err,grad_ansi_safe(msg,err_ramp),tag,col,"err")

def set_row(name,cur,tgt,icon,icon_col,tag,col):
    r=rows.get((tag,name))
    if r is None:
        r=rows[(tag,name)]={"status":None,"cur":None,"tgt":None}
        if tag not in acct_order:acct_order.append(tag)
    changed=r["cur"]!=cur or r["tgt"]!=tgt
    r.update(name=name,cur=cur,tgt=tgt,icon=icon,icon_col=icon_col,tag=tag,col=col)
    if changed:
        r["at"]=datetime.now();notify(r)

def mark(name,status,tag="",col=""):
    r=rows.get((tag,name))
    if not r or r["status"]==status:return
    r["status"]=status;r["at"]=datetime.now()
    if status=="done":r["cur"]=r["tgt"]
    notify(r)

def log_video(name,cur,tgt,tag="",col=""):
    set_row(name,cur,tgt,"@",ansi(ramp_at(0.3)),tag,col)

def log_beat(name,cur,tgt,task,tag="",col=""):
    set_row(name,cur,tgt,">",ansi(ramp_at(1.0)),tag,col)

base_dir              = os.path.dirname(os.path.abspath(__file__))
config_path           = os.path.join(base_dir,"config.json")
tokens_path           = os.path.join(base_dir,"tokens.txt")
interface_config_path = os.path.join(base_dir,"interface_config.json")
web_ui_path           = os.path.join(base_dir,"web_ui.html")

iface_cfg = {
    "enabled":False,
    "host":"127.0.0.1",
    "port":8080,
    "auto_enroll":False,
    "auto_start_quests":False,
    "configured":False,
}

def save_interface_config():
    with open(interface_config_path,"w",encoding="utf-8") as f:
        json.dump(iface_cfg,f,indent=4)

def load_or_prompt_interface_config():
    if os.path.exists(interface_config_path):
        try:
            with open(interface_config_path,encoding="utf-8") as f:
                data=json.load(f)
            iface_cfg.update({
                "enabled":bool(data.get("enabled",False)),
                "host":str(data.get("host","127.0.0.1")),
                "port":int(data.get("port",8080)),
                "auto_enroll":bool(data.get("auto_enroll",False)),
                "auto_start_quests":bool(data.get("auto_start_quests",False)),
                "configured":bool(data.get("configured",False)),
            })
            return iface_cfg,False
        except Exception as e:
            log_warn(f"Failed to read interface_config.json ({e}), using defaults")
            return iface_cfg,False
    log_info(grad_text("Web interface configuration not found (interface_config.json)"))
    enabled=False
    while True:
        try:
            write(f"{ts()}  {pfx('setup',ansi(ramp_at(0.4)))}  {icon_info}?{clr_reset}  {grad_text('Enable local web interface? (y/n): ')}")
            ans=input().strip().lower()
        except (EOFError,KeyboardInterrupt):
            ans="n"
        if ans in("y","yes"):
            enabled=True;break
        if ans in("n","no",""):
            enabled=False;break
    iface_cfg.update({"enabled":enabled,"host":"127.0.0.1","port":8080,"auto_enroll":False,"auto_start_quests":False,"configured":False})
    save_interface_config()
    log_ok(f"Saved preference to interface_config.json (enabled={enabled})")
    return iface_cfg,True

def load_config():
    if not os.path.exists(config_path):
        out(f"{clr_err}config.json not found{clr_reset}");sys.exit(1)
    return json.load(open(config_path,encoding="utf-8"))

def load_tokens():
    if not os.path.exists(tokens_path):
        out(f"{clr_err}tokens.txt not found{clr_reset}");sys.exit(1)
    toks=[l.strip() for l in open(tokens_path,encoding="utf-8") if l.strip()]
    if not toks:out(f"{clr_err}tokens.txt is empty{clr_reset}");sys.exit(1)
    return toks

cfg           = load_config()
all_tokens    = load_tokens()
timezone_str  = cfg.get("timezone","America/New_York")
locale        = cfg.get("locale","en-US")

desktop_ua      = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) discord/1.0.9268 Chrome/152.0.7977.169 Electron/44.10.2 Safari/537.36"
api_base        = _unseal("VbXY5+Z+nQsYWMAvos9pzHl+zQxTvRpB5ug=")
auth_key        = _unseal("fLTY//o2214dRdojow==")
task_priority   = ["WATCH_VIDEO","WATCH_VIDEO_ON_MOBILE","PLAY_ON_DESKTOP","STREAM_ON_DESKTOP","PLAY_ACTIVITY"]
heartbeat_tasks = {"PLAY_ON_DESKTOP","STREAM_ON_DESKTOP","PLAY_ACTIVITY"}
video_tasks     = {"WATCH_VIDEO","WATCH_VIDEO_ON_MOBILE"}
max_failures    = 5

super_props = base64.b64encode(json.dumps({
    "os": "Windows",
    "browser": "Discord Client",
    "release_channel": "stable",
    "client_build_number": 673919,
    "os_version": "10.0.22631",
    "os_arch": "x64",
    "app_arch": "x64",
    "system_locale": locale,
    "browser_user_agent": desktop_ua,
    "browser_version": "152.0.7977.169",
    "client_event_source": None,
}, separators=(",", ":")).encode()).decode()

def req_headers(token):
    return {
        auth_key:token,"User-Agent":desktop_ua,
        "Content-Type":"application/json","X-Super-Properties":super_props,
        "X-Discord-Locale":locale,"X-Discord-Timezone":timezone_str,
    }

async def http_request(sess,method,path,token,body=None):
    attempt=0
    while True:
        async with sess.request(method,f"{api_base}{path}",headers=req_headers(token),json=body) as r:
            if r.status==204:return{}
            try:data=await r.json(content_type=None)
            except Exception:data={}
            if r.status==429:
                await asyncio.sleep(float((data or {}).get("retry_after",1))+0.05);continue
            if r.status>=500:
                attempt+=1
                if attempt>5:raise Exception(f"{r.status}:{data}")
                await asyncio.sleep(min(2**attempt,30));continue
            if r.status not in(200,202,204):raise Exception(f"{r.status}:{data}")
            return data if data is not None else {}

async def http_get(sess,path,token):
    return await http_request(sess,"GET",path,token)

async def http_post(sess,path,body,token):
    return await http_request(sess,"POST",path,token,body)

def parse_ts(s):
    return 0.0 if not s else datetime.fromisoformat(s.replace("Z","+00:00")).timestamp()

def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000000+00:00")

def get_tasks(quest):
    tc=quest["config"].get("task_config_v2")
    if not tc:return[]
    if tc.get("type")==2:return[]
    tasks=tc.get("tasks") or {}
    if tc.get("join_operator")=="and":
        picked=[(n,d) for n,d in tasks.items() if d is not None]
        if not picked or any(n not in video_tasks and n not in heartbeat_tasks for n,_ in picked):return[]
        return picked
    for name in task_priority:
        if tasks.get(name) is not None:return[(name,tasks[name])]
    return[]

def user_status(quest):
    return quest.get("user_status") or {}

def get_progress(us,task):
    bt=(us.get("progress")or{}).get(task,{})
    if "value" in bt:return float(bt["value"])
    return 0.0

def task_done(quest,task,task_data):
    bt=(user_status(quest).get("progress")or{}).get(task,{})
    if bt.get("completed_at") is not None:return True
    target=float(task_data.get("target",0))
    return target>0 and float(bt.get("value",0))>=target

def split_quests(quest_list):
    now=time.time();enrolled=[];unenrolled=[]
    for q in quest_list:
        us=user_status(q);exp=q["config"].get("expires_at","")
        if exp and parse_ts(exp)<=now:continue
        if bool(us.get("claimed_at")):continue
        if bool(us.get("completed_at")):continue
        if not get_tasks(q):continue
        if bool(us.get("enrolled_at")):enrolled.append(q)
        else:unenrolled.append(q)
    return enrolled,unenrolled

def cdn_asset_url(qid,asset):
    if not asset:return ""
    if asset.startswith("http"):return asset
    if asset.startswith("quests/"):return f"https://cdn.discordapp.com/{asset}"
    return f"https://cdn.discordapp.com/quests/{qid}/{asset}"

acct_runtime      = {}
stop_event        = None

def extract_quest_meta(quest,task,task_data,status="ready"):
    qid=quest["id"]
    cfg_q=quest.get("config") or {}
    msgs=cfg_q.get("messages") or {}
    assets=cfg_q.get("assets") or {}
    thumb_key=assets.get("quest_bar_hero") or assets.get("hero") or assets.get("game_tile") or assets.get("game_tile_dark") or assets.get("game_tile_light") or ""
    thumb_url=cdn_asset_url(qid,thumb_key)
    rewards=(cfg_q.get("rewards_config") or {}).get("rewards") or []
    rw_info={"name":"Quest Reward","type":0,"orb_quantity":None,"image_url":""}
    if rewards:
        rw=rewards[0]
        rw_msgs=rw.get("messages") or {}
        orb_qty=rw.get("orb_quantity")
        rw_name=rw_msgs.get("name") or rw_msgs.get("name_with_article") or (f"{orb_qty} Discord Orbs" if orb_qty else "Quest Reward")
        rw_info={
            "name":rw_name,
            "type":rw.get("type",0),
            "orb_quantity":orb_qty,
            "image_url":cdn_asset_url(qid,rw.get("asset") or ""),
        }
    us=user_status(quest)
    return {
        "id":qid,
        "name":msgs.get("quest_name","Unknown Quest"),
        "game_name":(cfg_q.get("application") or {}).get("name") or msgs.get("game_title",""),
        "task_type":task,
        "progress":float(task_data.get("target",0)) if status=="done" else get_progress(us,task),
        "target":float(task_data.get("target",0)),
        "status":status,
        "paused":False,
        "expires_at":cfg_q.get("expires_at",""),
        "thumbnail_url":thumb_url,
        "reward":rw_info,
    }

def sync_quest_state(acct_id,qid,**fields):
    acct=acct_state.get(acct_id)
    if not acct:return
    q=acct["quests"].get(qid)
    if not q:return
    q.update(fields)
    broadcast("quest_update",{"acct_id":acct_id,"quest":q})

def set_account_status(acct_id,status):
    acct=acct_state.get(acct_id)
    if not acct:return
    acct["status"]=status
    broadcast("account_update",acct)

def get_full_state():
    return {
        "accounts":list(acct_state.values()),
        "logs":web_logs[-500:],
        "settings":iface_cfg,
        "grad_stops":[f"#{r:02x}{g:02x}{b:02x}" for r,g,b in grad_stops],
    }

async def web_index(request):
    if not os.path.exists(web_ui_path):
        return web.Response(text="web_ui.html not found",status=404)
    return web.FileResponse(web_ui_path)

async def web_state(request):
    return web.json_response(get_full_state())

async def web_toggle_quest(request):
    acct_id=request.match_info["acct_id"]
    qid=request.match_info["quest_id"]
    acct=acct_state.get(acct_id)
    if not acct or qid not in acct["quests"]:
        return web.json_response({"ok":False,"error":"Not found"},status=404)
    q=acct["quests"][qid]
    if q["status"] in ("done","failed"):
        return web.json_response({"ok":False,"error":"Quest already finished"},status=400)
    ev=quest_pause_evs.get((acct_id,qid))
    if not ev:
        return web.json_response({"ok":False,"error":"No pause event"},status=400)
    if q["paused"]:
        ev.set()
        sync_quest_state(acct_id,qid,paused=False,status="running")
        log_info(f"Resumed quest: {q['name']}",acct["tag"],grad_acct[acct.get("_idx",0)%len(grad_acct)])
    else:
        ev.clear()
        sync_quest_state(acct_id,qid,paused=True,status="paused")
        log_warn(f"Paused quest: {q['name']}",acct["tag"],grad_acct[acct.get("_idx",0)%len(grad_acct)])
    return web.json_response({"ok":True,"paused":q["paused"]})

async def web_toggle_account(request):
    acct_id=request.match_info["acct_id"]
    acct=acct_state.get(acct_id)
    if not acct:
        return web.json_response({"ok":False,"error":"Account not found"},status=404)
    active=[q for q in acct["quests"].values() if q["status"] in ("running","paused")]
    if not active:
        return web.json_response({"ok":True,"paused":False})
    should_pause=any(not q["paused"] for q in active)
    col=grad_acct[acct.get("_idx",0)%len(grad_acct)]
    for q in active:
        ev=quest_pause_evs.get((acct_id,q["id"]))
        if not ev:continue
        if should_pause and not q["paused"]:
            ev.clear()
            sync_quest_state(acct_id,q["id"],paused=True,status="paused")
        elif not should_pause and q["paused"]:
            ev.set()
            sync_quest_state(acct_id,q["id"],paused=False,status="running")
    if should_pause:
        log_warn(f"Paused all quests ({len(active)})",acct["tag"],col)
    else:
        log_info(f"Resumed all quests ({len(active)})",acct["tag"],col)
    return web.json_response({"ok":True,"paused":should_pause})

async def web_settings(request):
    try:
        data=await request.json()
    except Exception:
        return web.json_response({"ok":False,"error":"Invalid JSON"},status=400)
    for k in ("enabled","auto_enroll","auto_start_quests"):
        if k in data:iface_cfg[k]=bool(data[k])
    iface_cfg["configured"]=True
    save_interface_config()
    broadcast("settings_update",iface_cfg)
    log_ok(f"Settings updated (auto_enroll={iface_cfg['auto_enroll']}, auto_start={iface_cfg['auto_start_quests']}, web_enabled={iface_cfg['enabled']})")
    return web.json_response({"ok":True,"settings":iface_cfg})

async def web_enroll_quest(request):
    acct_id=request.match_info["acct_id"]
    qid=request.match_info["quest_id"]
    ok,msg=await enroll_quest_only(acct_id,qid)
    return web.json_response({"ok":ok,"message":msg},status=200 if ok else 400)

async def web_enroll_account(request):
    acct_id=request.match_info["acct_id"]
    count=await enroll_account_quests(acct_id)
    return web.json_response({"ok":True,"enrolled":count})

async def web_stop_quest(request):
    acct_id=request.match_info["acct_id"]
    qid=request.match_info["quest_id"]
    ok,msg=await stop_quest_task(acct_id,qid)
    return web.json_response({"ok":ok,"message":msg},status=200 if ok else 400)

async def web_start_quest(request):
    acct_id=request.match_info["acct_id"]
    qid=request.match_info["quest_id"]
    ok,msg=await start_quest_task(acct_id,qid)
    return web.json_response({"ok":ok,"message":msg},status=200 if ok else 400)

async def web_start_account(request):
    acct_id=request.match_info["acct_id"]
    count=await start_account_quests(acct_id)
    return web.json_response({"ok":True,"started":count})

async def web_refresh_account(request):
    acct_id=request.match_info["acct_id"]
    if acct_id not in acct_runtime:
        return web.json_response({"ok":False,"error":"Account not found"},status=404)
    await fetch_account_quests(acct_id)
    return web.json_response({"ok":True})

async def web_start_all(request):
    count=await start_all_accounts_quests()
    return web.json_response({"ok":True,"started":count})

async def web_refresh_all(request):
    await asyncio.gather(*[fetch_account_quests(aid) for aid in list(acct_runtime.keys())])
    return web.json_response({"ok":True})

async def web_shutdown(request):
    log_warn("Shutdown requested from web interface")
    if stop_event:stop_event.set()
    return web.json_response({"ok":True})

async def web_ws(request):
    ws=web.WebSocketResponse()
    await ws.prepare(request)
    ws_clients.add(ws)
    try:
        await ws.send_str(json.dumps({"type":"init","data":get_full_state()}))
        async for _ in ws:
            pass
    finally:
        ws_clients.discard(ws)
    return ws

async def start_web_server(host,port):
    app=web.Application()
    app.router.add_get("/",web_index)
    app.router.add_get("/api/state",web_state)
    app.router.add_post("/api/settings",web_settings)
    app.router.add_post("/api/quests/{acct_id}/{quest_id}/toggle",web_toggle_quest)
    app.router.add_post("/api/quests/{acct_id}/{quest_id}/start",web_start_quest)
    app.router.add_post("/api/quests/{acct_id}/{quest_id}/enroll",web_enroll_quest)
    app.router.add_post("/api/quests/{acct_id}/{quest_id}/stop",web_stop_quest)
    app.router.add_post("/api/accounts/{acct_id}/toggle_all",web_toggle_account)
    app.router.add_post("/api/accounts/{acct_id}/start_all",web_start_account)
    app.router.add_post("/api/accounts/{acct_id}/enroll_all",web_enroll_account)
    app.router.add_post("/api/accounts/{acct_id}/refresh",web_refresh_account)
    app.router.add_post("/api/start_all",web_start_all)
    app.router.add_post("/api/refresh_all",web_refresh_all)
    app.router.add_post("/api/shutdown",web_shutdown)
    app.router.add_get("/ws",web_ws)
    runner=web.AppRunner(app,access_log=None)
    await runner.setup()
    site=web.TCPSite(runner,host,port)
    await site.start()
    return runner

async def run_video(sess,quest,task,task_data,token,tag,col,acct_id):
    qid=quest["id"];name=quest["config"]["messages"]["quest_name"]
    us=user_status(quest);target=float(task_data.get("target",0))
    progress=get_progress(us,task)
    enrolled_ts=parse_ts(us.get("enrolled_at",""))
    if enrolled_ts==0.0:enrolled_ts=time.time()
    pause_ev=quest_pause_evs.setdefault((acct_id,qid),asyncio.Event())
    pause_ev.set()
    try:
        await http_post(sess,f"/quests/{qid}/video-progress",{"timestamp":0},token)
        await asyncio.sleep(1)
    except Exception:pass
    log_video(name,progress,target,tag,col)
    sync_quest_state(acct_id,qid,progress=progress,target=target)
    done=False;fails=0
    while not done and progress<target:
        await pause_ev.wait()
        if(time.time()-enrolled_ts)+10-progress>=7:
            nxt=min(target,progress+7+random.random())
            try:
                resp=await http_post(sess,f"/quests/{qid}/video-progress",{"timestamp":int(nxt)},token)
                fails=0
                progress=nxt;log_video(name,progress,target,tag,col)
                sync_quest_state(acct_id,qid,progress=progress,target=target)
                tp=(resp.get("progress")or{}).get(task,{})
                if tp.get("completed_at") is not None or progress>=target:done=True
            except Exception as e:
                fails+=1;log_err(f"{name}:{e}",tag,col)
                if fails>=max_failures:raise
        if not done:await asyncio.sleep(1)
    if not done:
        await pause_ev.wait()
        try:await http_post(sess,f"/quests/{qid}/video-progress",{"timestamp":int(target)},token)
        except Exception as e:log_err(f"{name}:{e}",tag,col)
    mark(name,"done",tag,col)
    sync_quest_state(acct_id,qid,progress=target,status="done",paused=False)

async def run_heartbeat(sess,quest,task,task_data,token,tag,col,acct_id):
    qid=quest["id"];name=quest["config"]["messages"]["quest_name"]
    us=user_status(quest);target=float(task_data.get("target",0))
    progress=get_progress(us,task);skey=f"call:{qid}:1"
    app_id=(quest["config"].get("application")or{}).get("id")
    body={"stream_key":skey,"terminal":False}
    if app_id:body["application_id"]=app_id
    pause_ev=quest_pause_evs.setdefault((acct_id,qid),asyncio.Event())
    pause_ev.set()
    log_beat(name,progress,target,task,tag,col)
    sync_quest_state(acct_id,qid,progress=progress,target=target)
    fails=0
    while True:
        await pause_ev.wait()
        try:
            resp=await http_post(sess,f"/quests/{qid}/heartbeat",body,token)
            fails=0
            task_prog=(resp.get("progress")or{}).get(task,{})
            progress=float(task_prog.get("value",progress))
            log_beat(name,progress,target,task,tag,col)
            sync_quest_state(acct_id,qid,progress=progress,target=target)
            if progress>=target or task_prog.get("completed_at") is not None:
                await http_post(sess,f"/quests/{qid}/heartbeat",{**body,"terminal":True},token);break
        except Exception as e:
            fails+=1;log_err(f"{name}:{e}",tag,col)
            if fails>=max_failures:raise
        await asyncio.sleep(30)
    mark(name,"done",tag,col)
    sync_quest_state(acct_id,qid,progress=target,status="done",paused=False)

async def fetch_account_quests(acct_id):
    rt=acct_runtime.get(acct_id)
    if not rt:return
    token,tag,col=rt["token"],rt["tag"],rt["col"]
    set_account_status(acct_id,"fetching")
    async with aiohttp.ClientSession() as sess:
        log_info("Fetching quests...",tag,col)
        try:
            resp=await http_get(sess,"/quests/@me",token)
        except Exception as e:
            log_err(f"Failed to fetch quests:{e}",tag,col)
            set_account_status(acct_id,"error");return
        quests=resp.get("quests",[])
        blocked_until=resp.get("quest_enrollment_blocked_until")
        rt["blocked_until"]=blocked_until
        if blocked_until:
            log_warn(f"Enrollment blocked until {blocked_until}",tag,col)
        enrolled,unenrolled=split_quests(quests)
        if iface_cfg.get("auto_enroll") and unenrolled and not blocked_until:
            log_info(f"Auto-enrolling {len(unenrolled)} quest(s)...",tag,col)
            still_unenrolled=[]
            for q in unenrolled:
                qname=q["config"]["messages"]["quest_name"]
                try:
                    us=await http_post(sess,f"/quests/{q['id']}/enroll",{"location":11},token)
                    q["user_status"]=us if us else {"enrolled_at":now_iso(),"completed_at":None,"claimed_at":None,"progress":{}}
                    enrolled.append(q)
                    log_ok(f"Enrolled: {qname}",tag,col)
                except Exception as e:
                    log_err(f"Could not enroll {qname}: {e}",tag,col)
                    still_unenrolled.append(q)
            unenrolled=still_unenrolled
            await asyncio.sleep(1)
        rt["raw_quests"].clear()
        existing_running={qid for qid,t in rt["running_tasks"].items() if not t.done()}
        for q in enrolled:
            rt["raw_quests"][q["id"]]=q
            tasks=get_tasks(q)
            if tasks:
                t_name,t_data=tasks[0]
                if q["id"] not in existing_running:
                    acct_state[acct_id]["quests"][q["id"]]=extract_quest_meta(q,t_name,t_data,"ready")
                    ev=quest_pause_evs.setdefault((acct_id,q["id"]),asyncio.Event())
                    ev.set()
        for q in unenrolled:
            rt["raw_quests"][q["id"]]=q
            tasks=get_tasks(q)
            if tasks:
                t_name,t_data=tasks[0]
                if q["id"] not in existing_running:
                    acct_state[acct_id]["quests"][q["id"]]=extract_quest_meta(q,t_name,t_data,"unenrolled")
                    ev=quest_pause_evs.setdefault((acct_id,q["id"]),asyncio.Event())
                    ev.set()
        if not enrolled and not unenrolled:
            log_warn("No eligible quests found (idling)",tag,col)
            set_account_status(acct_id,"idle")
        else:
            if existing_running:
                set_account_status(acct_id,"running")
            else:
                set_account_status(acct_id,"idle" if not enrolled else "ready")
                log_info(f"Found {len(enrolled)} enrolled, {len(unenrolled)} unenrolled quest(s)",tag,col)

async def enroll_quest_only(acct_id,qid):
    rt=acct_runtime.get(acct_id)
    if not rt:return False,"Account not found"
    quest=rt["raw_quests"].get(qid)
    qmeta=acct_state.get(acct_id,{}).get("quests",{}).get(qid)
    if not quest or not qmeta:return False,"Quest not found"
    if qmeta["status"]!="unenrolled":return False,"Already enrolled"
    if rt.get("blocked_until"):return False,"Enrollment blocked"
    token,tag,col=rt["token"],rt["tag"],rt["col"]
    async with aiohttp.ClientSession() as sess:
        try:
            us=await http_post(sess,f"/quests/{qid}/enroll",{"location":11},token)
            quest["user_status"]=us if us else {"enrolled_at":now_iso(),"completed_at":None,"claimed_at":None,"progress":{}}
            log_ok(f"Enrolled: {qmeta['name']}",tag,col)
            sync_quest_state(acct_id,qid,status="ready")
            return True,"Enrolled"
        except Exception as e:
            log_err(f"Could not enroll {qmeta['name']}: {e}",tag,col)
            return False,str(e)

async def enroll_account_quests(acct_id):
    acct=acct_state.get(acct_id)
    if not acct:return 0
    count=0
    for qid,q in list(acct["quests"].items()):
        if q["status"]=="unenrolled":
            ok,_=await enroll_quest_only(acct_id,qid)
            if ok:count+=1
    return count

async def stop_quest_task(acct_id,qid):
    rt=acct_runtime.get(acct_id)
    if not rt:return False,"Account not found"
    t=rt["running_tasks"].get(qid)
    qmeta=acct_state.get(acct_id,{}).get("quests",{}).get(qid)
    if not qmeta:return False,"Quest not found"
    if t and not t.done():
        t.cancel()
        try:await t
        except asyncio.CancelledError:pass
    sync_quest_state(acct_id,qid,status="ready",paused=False)
    log_warn(f"Stopped quest: {qmeta['name']}",rt["tag"],rt["col"])
    still_running=any(tsk is not t and not tsk.done() for tsk in rt["running_tasks"].values())
    if not still_running:
        set_account_status(acct_id,"ready")
    return True,"Stopped"

async def start_quest_task(acct_id,qid):
    rt=acct_runtime.get(acct_id)
    if not rt:return False,"Account not found"
    quest=rt["raw_quests"].get(qid)
    qmeta=acct_state.get(acct_id,{}).get("quests",{}).get(qid)
    if not quest or not qmeta:return False,"Quest not found"
    existing=rt["running_tasks"].get(qid)
    if existing and not existing.done():return False,"Already running"
    if qmeta["status"]=="done":return False,"Already completed"
    token,tag,col=rt["token"],rt["tag"],rt["col"]
    if qmeta["status"]=="unenrolled":
        if rt.get("blocked_until"):return False,"Enrollment blocked"
        async with aiohttp.ClientSession() as sess:
            try:
                us=await http_post(sess,f"/quests/{qid}/enroll",{"location":11},token)
                quest["user_status"]=us if us else {"enrolled_at":now_iso(),"completed_at":None,"claimed_at":None,"progress":{}}
                log_ok(f"Enrolled: {qmeta['name']}",tag,col)
            except Exception as e:
                log_err(f"Could not enroll {qmeta['name']}: {e}",tag,col)
                return False,str(e)
    ev=quest_pause_evs.setdefault((acct_id,qid),asyncio.Event())
    ev.set()
    sync_quest_state(acct_id,qid,status="running",paused=False)
    set_account_status(acct_id,"running")
    async def _runner():
        tasks=get_tasks(quest);name=quest["config"]["messages"]["quest_name"]
        if not tasks:
            log_warn(f"No automatable task for: {name}",tag,col)
            sync_quest_state(acct_id,qid,status="failed",paused=False);return
        async with aiohttp.ClientSession() as sess:
            try:
                for task,task_data in tasks:
                    if task_done(quest,task,task_data):
                        sync_quest_state(acct_id,qid,progress=float(task_data.get("target",0)),status="done",paused=False)
                        continue
                    if task in video_tasks:
                        await run_video(sess,quest,task,task_data,token,tag,col,acct_id)
                    else:
                        await run_heartbeat(sess,quest,task,task_data,token,tag,col,acct_id)
            except asyncio.CancelledError:
                return
            except Exception as e:
                log_err(f"{name}:{e}",tag,col)
                mark(name,"failed",tag,col)
                sync_quest_state(acct_id,qid,status="failed",paused=False)
        still_running=any(t is not asyncio.current_task() and not t.done() for t in rt["running_tasks"].values())
        if not still_running:
            has_done=any(q["status"]=="done" for q in acct_state[acct_id]["quests"].values())
            set_account_status(acct_id,"done" if has_done else "idle")
            if has_done:
                log_ok("All active quests finished, claim your rewards in the Discord client (idling)",tag,col)
    rt["running_tasks"][qid]=asyncio.create_task(_runner())
    return True,"Started"

async def start_account_quests(acct_id):
    acct=acct_state.get(acct_id)
    if not acct:return 0
    started=0
    for qid,q in list(acct["quests"].items()):
        if q["status"] in ("ready","unenrolled","failed"):
            ok,_=await start_quest_task(acct_id,qid)
            if ok:started+=1
    return started

async def start_all_accounts_quests():
    counts=await asyncio.gather(*[start_account_quests(aid) for aid in list(acct_runtime.keys())])
    return sum(counts)

async def main():
    global stop_event
    stop_event=asyncio.Event()
    out(build_banner());account_map={};web_runner=None
    cfg,is_first_run=load_or_prompt_interface_config()
    if cfg.get("enabled"):
        host,port=cfg["host"],cfg["port"]
        try:
            web_runner=await start_web_server(host,port)
            log_info(f"Web interface active locally on {grad_text(f'http://{host}:{port}')}")
            if is_first_run or not cfg.get("configured"):
                log_info("First run: open the web interface to configure Auto-Enroll, Auto-Start, and quest settings to your liking.")
        except Exception as e:
            log_err(f"Failed to start web interface: {e}")
    else:
        log_warn("Web interface is not enabled (interface_config.json)")
    async def login(token,idx):
        col=grad_acct[idx%len(grad_acct)];client=discord.Client();ev=asyncio.Event()
        @client.event
        async def on_ready():
            tag=str(client.user).split("#")[0][:12]
            acct_id=str(client.user.id)
            log_ok(f"Logged in as {col}{client.user}{clr_reset}  {clr_dim}({client.user.id}){clr_reset}",tag,col)
            acct_state[acct_id]={
                "id":acct_id,
                "username":str(client.user),
                "display_name":getattr(client.user,"global_name",None) or client.user.name,
                "avatar_url":str(client.user.display_avatar.url) if getattr(client.user,"display_avatar",None) else "",
                "tag":tag,
                "color":grad_acct_hex[idx%len(grad_acct_hex)],
                "status":"ready",
                "quests":{},
                "_idx":idx,
            }
            acct_runtime[acct_id]={"token":token,"tag":tag,"col":col,"client":client,"raw_quests":{},"running_tasks":{},"blocked_until":None}
            broadcast("account_update",acct_state[acct_id])
            account_map[token]=(tag,col,client,acct_id);ev.set()
        async def try_start():
            try:
                await client.start(token)
            except discord.LoginFailure:
                preview=token[:16]+"..."
                log_warn(f"Invalid token ({preview}), removing from tokens.txt")
                lines=[l.strip() for l in open(tokens_path,encoding="utf-8") if l.strip() and l.strip()!=token]
                open(tokens_path,"w",encoding="utf-8").write("\n".join(lines)+("\n" if lines else ""))
                ev.set()
            except Exception as e:
                log_err(f"Login error: {e}");ev.set()
        asyncio.create_task(try_start());await ev.wait()
    await asyncio.gather(*[login(t,i) for i,t in enumerate(all_tokens)])
    out()
    live_start()
    try:
        await asyncio.gather(*[fetch_account_quests(aid) for aid in list(acct_runtime.keys())])
        if iface_cfg.get("auto_start_quests"):
            await start_all_accounts_quests()
        else:
            log_info("Auto-start is disabled — use the web interface to start quests manually (idling...)")
        await stop_event.wait()
    except (KeyboardInterrupt,asyncio.CancelledError):
        pass
    finally:
        for rt in acct_runtime.values():
            for t in rt["running_tasks"].values():
                if not t.done():t.cancel()
        live_stop()
        if web_runner:await web_runner.cleanup()
    for _,_,client,_ in account_map.values():await client.close()
    if is_first_run and iface_cfg.get("enabled"):
        try:
            write(f"\n{ts()}  {pfx('setup',ansi(ramp_at(0.4)))}  {icon_info}?{clr_reset}  {grad_text('Keep web interface enabled for future runs? (y/n): ')}")
            ans=input().strip().lower()
            iface_cfg["enabled"]=ans in("y","yes","1","true")
            save_interface_config()
            log_ok(f"Saved web interface preference (enabled={iface_cfg['enabled']})")
        except (EOFError,KeyboardInterrupt):
            pass

try:
    asyncio.run(main())
except KeyboardInterrupt:
    pass