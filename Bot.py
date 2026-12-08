# EC.LOL — Full app v4.9
# Frida removed. grim.Token.json download fixed for VR/APK.
# v4.9: SECRET_KEY persistence warning + /debug-session admin cmd.
#       OAuth state made more robust (survives cold-start if SECRET_KEY set).
#       v4.8 changes preserved: /stock admin-only, /remove-link per-guild toggle,
#       all command/component/modal replies forced ephemeral, admin commands hidden
#       from regular members via default_member_permissions.
import os,json,time,base64,threading,secrets,re,hashlib,hmac,requests,random,csv,io,math,statistics
from collections import deque,Counter
from functools import wraps
from urllib.parse import urlencode
from flask import Flask,request,redirect,url_for,session,jsonify,flash,Response,get_flashed_messages,make_response
try:
    from nacl.signing import VerifyKey
    from nacl.exceptions import BadSignatureError
    NACL_OK=True
except Exception:
    NACL_OK=False
try:
    import psutil
    PSUTIL_OK=True
except Exception:
    PSUTIL_OK=False

app=Flask(__name__)
_SECRET_FROM_ENV=False
_secret=os.environ.get('SECRET_KEY','').strip()
if _secret and len(_secret)>=32:
    _SECRET_FROM_ENV=True
else:
    _secret=secrets.token_hex(32)
app.secret_key=_secret
app.config.update(SESSION_COOKIE_SECURE=True,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',PERMANENT_SESSION_LIFETIME=3600,MAX_CONTENT_LENGTH=16*1024*1024)

def _env(k,d=''):return os.environ.get(k,d).strip()

BRAND='EC.LOL'
ADMIN_PASSWORD=_env('ADMIN_PASSWORD','ACtokens99')
BOT_OWNER_ID=_env('BOT_OWNER_ID','1363240484818128926')
NAKAMA_SERVER=_env('NAKAMA_SERVER','https://animalcompany.us-east1.nakamacloud.io')
NAKAMA_SERVER_KEY=_env('NAKAMA_SERVER_KEY','6URuTSlDKKfYbuDW')
STOCK_FILE=_env('STOCK_FILE','stock.json');SUBS_FILE=_env('SUBS_FILE','subscribers.json')
STATS_FILE=_env('STATS_FILE','stats.json');NOTES_FILE=_env('NOTES_FILE','notes.json')
GAMES_FILE=_env('GAMES_FILE','games.json');SERVERS_FILE=_env('SERVERS_FILE','servers.json')
GUILDS_FILE=_env('GUILDS_FILE','guilds.json')
USER_INSTALLS_FILE=_env('USER_INSTALLS_FILE','user_installs.json')
DISCORD_BOT_TOKEN=_env('DISCORD_BOT_TOKEN');DISCORD_CLIENT_ID=_env('DISCORD_CLIENT_ID')
DISCORD_CLIENT_SECRET=_env('DISCORD_CLIENT_SECRET');DISCORD_REDIRECT_URI=_env('DISCORD_REDIRECT_URI')
DISCORD_GUILD_ID=_env('DISCORD_GUILD_ID','1546941037031850094')
DISCORD_INVITE_URL=_env('DISCORD_INVITE_URL','https://discord.gg/Qv5Pk7tAx')
DISCORD_GEN_CHANNEL_ID=_env('DISCORD_GEN_CHANNEL_ID','1543391874499477604')
DISCORD_APP_ID=_env('DISCORD_APP_ID');DISCORD_PUBLIC_KEY=_env('DISCORD_PUBLIC_KEY')
DISCORD_ADMIN_ROLE_ID=_env('DISCORD_ADMIN_ROLE_ID','1547112922155843635')
DISCORD_PUBLIC_CHANNEL_ID=_env('DISCORD_PUBLIC_CHANNEL_ID','1548007066751336518')
DISCORD_ALERT_WEBHOOK=_env('DISCORD_ALERT_WEBHOOK') or _env('DISCORD_WEBHOOK_URL')
DISCORD_BOT_PERMISSIONS=_env('DISCORD_BOT_PERMISSIONS','8')
SELF_URL=_env('SELF_URL') or _env('RENDER_EXTERNAL_URL')
WEATHER_CITY=_env('WEATHER_CITY','London')
LIVEKIT_URL=_env('LIVEKIT_URL');LIVEKIT_API_KEY=_env('LIVEKIT_API_KEY');LIVEKIT_API_SECRET=_env('LIVEKIT_API_SECRET')
LIVEKIT_ROOMS=['ec-lol-voice','ec-lol-stage']

LOCK=threading.Lock();_stock_lock=threading.Lock();_subs_lock=threading.Lock();_stats_lock=threading.Lock();_notes_lock=threading.Lock()
_guilds_lock=threading.Lock();_installs_lock=threading.Lock()
BG_INTERVAL=450;KEEPALIVE_INTERVAL=540;DM_COOLDOWN=1800;TOKEN_GRAB_INTERVAL=60;HEALTH_SWEEP_INTERVAL=900
MIN_FALLBACK_TTL_S=300;MIN_BROADCAST_TTL_S=180
GUILD_SWEEP_MAX_PER_CYCLE=200
GUILD_SWEEP_DELAY_S=0.35
BULK_ADD_MAX=25
CHAT_MAX=1000;CHAT_COOLDOWN=1;CHAT_MAX_LEN=500;CHAT_ACTIVE_WINDOW=60
VOICE_MAX=100;VOICE_TIMEOUT=30
GAME_MAX_OFFLINE_S=8*3600
GAME_PRESTIGE_BASE=10**12
GAME_LEVELS=100
CLICK_CPS_LIMIT=14
CLICK_BURST_WINDOW=3.0
CLICK_BURST_MAX=32
CLICK_LONG_WINDOW=10.0
CLICK_MIN_INTERVAL=0.040
CLICK_MIN_INTERVAL_HARD=0.055
CLICK_VARIANCE_MIN=0.016
CLICK_MIN_SAMPLES=14
CLICK_LOCKOUT_S=90
CLICK_STRIKE_LIMIT=3
CLICK_CLIENT_STRIKE_LIMIT=4
CLICK_CLIENT_LOCKOUT_S=180
_click_history={}
_click_strikes={}
_click_lockout={}
_click_client_reports={}

_NUM_SUFFIXES=['','K','M','B','T','Qa','Qi','Sx','Sp','Oc','No','Dc','UDc','DDc','TDc','QaDc','QiDc','SxDc','SpDc','OcDc','NoDc','Vg','UVg','DVg','TVg','QaVg','QiVg','SxVg','SpVg','OcVg','NoVg','Tg']
def _fmt_num(n):
    try:n=float(n)
    except:return str(n)
    if n<0:return '-'+_fmt_num(-n)
    if n<1000:return str(int(n)) if n==int(n) else f'{n:.1f}'
    idx=0
    while n>=1000 and idx<len(_NUM_SUFFIXES)-1:
        n/=1000;idx+=1
    return f'{n:.2f}{_NUM_SUFFIXES[idx]}'

_PREFIX_POOL=['Basic','Sturdy','Reinforced','Advanced','Superior','Elite','Master','Grand','Ancient','Divine','Quantum','Neural','Cosmic','Stellar','Galactic','Void','Prime','Omega','Alpha','Hyper','Ultra','Mega','Giga','Tera','Peta','Exa','Zetta','Yotta','Astral','Celestial','Ethereal','Spectral','Phantom','Mythic','Legendary','Immortal','Eternal','Infinite','Omni','Absolute','Transcendent','Radiant','Arcane','Sacred','Forbidden','Primal','Elder','Runic','Godlike','Titan','Warlord','Sovereign','Paragon','Abyssal','Chrono','Nebular','Quasar','Pulsar','Shroud','Wraith','Revenant','Necro','Voidwalker','Interdimensional','Multiversal','Omniversal','Voidbound','Reality','Conceptual','Abstract','Theoretical','Experimental','Prototype','Prehistoric','Feral','Beast','Titanic','Colossal','Gargantuan','Monumental','Unfathomable','Incomprehensible','Immeasurable','Limitless','Boundless','Endless','Everlasting','Immutable','Unbreakable','Invincible','Indomitable','Unstoppable','Apex','Zenith','Nadir','Pinnacle','Summit','Peak','Crown','Regal','Royal','Imperial','Majestic','Noble','Exalted','Venerable','Revered','Worshipped','Deified','Ascended','Godly','Holy','Blessed','Saintly','Elysian']
_CLICK_SUFFIX=['Clicker','Tapper','Striker','Toucher','Pointer','Presser','Puncher','Impactor','Crusher','Smasher']
_AUTO_SUFFIX=['Bot','Miner','Farm','Rig','Plant','Complex','Array','Network','Cluster','Matrix']
_CLICK_ICONS=['👆','🖱️','✋','👊','💥','⚡','🌀','🌟','💫','🔥']
_AUTO_ICONS=['⚙️','⛏️','🖥️','🏭','🏢','🌐','💎','🚀','🌌','⭐']

def _gen_click_upgrades():
    ups=[]
    for i in range(1120):
        prefix=_PREFIX_POOL[(i//10)%len(_PREFIX_POOL)];suffix=_CLICK_SUFFIX[i%10];tier=i//10
        base=int(10*(1.055**i)*(1+0.14*tier+0.004*tier*tier));power=1.0*(1.045**i)
        ups.append({'id':f'clk_{i}','name':f'{prefix} {suffix}','cat':'click','desc':f'+{_fmt_num(power)} per click','base':base,'mult':1.15,'kind':'click','power':power,'max':GAME_LEVELS,'icon':_CLICK_ICONS[i%10],'tier':tier})
    return ups
def _gen_auto_upgrades():
    ups=[]
    for i in range(1120):
        prefix=_PREFIX_POOL[(i//10)%len(_PREFIX_POOL)];suffix=_AUTO_SUFFIX[i%10];tier=i//10
        base=int(25*(1.058**i)*(1+0.15*tier+0.004*tier*tier));power=0.5*(1.048**i)
        ups.append({'id':f'auto_{i}','name':f'{prefix} {suffix}','cat':'auto','desc':f'+{_fmt_num(power)} / sec','base':base,'mult':1.16,'kind':'cps','power':power,'max':GAME_LEVELS,'icon':_AUTO_ICONS[i%10],'tier':tier})
    return ups
def _gen_boost_upgrades():
    ups=[]
    kinds=[('offline','💤','+{v}% offline rate',0.10),('global','🌍','+{v}% global multiplier',0.15),('prestige','✨','+{v}% prestige earnings',0.20),('crit','🎯','+{v}% crit chance',0.005),('crit_mult','💥','+{v}x crit multiplier',0.20),('offcap','⏰','+{v}h offline cap',0.5),('mega','🌟','×{v} to everything',0.02)]
    for i in range(1120):
        kind,icon,tpl,unit=kinds[i%len(kinds)]
        prefix=_PREFIX_POOL[(i//10)%len(_PREFIX_POOL)];tier=i//10
        val=unit*(1+0.03*tier);base=int(50_000*(1.062**i)*(1+0.16*tier+0.005*tier*tier))
        if kind=='offcap':val=max(0.25,val)
        desc=tpl.replace('{v}',_fmt_num(val*100) if 'x' not in tpl else _fmt_num(val))
        if kind=='crit':desc=tpl.replace('{v}',f'{val*100:.2f}')
        if kind=='crit_mult':desc=tpl.replace('{v}',f'{val:.2f}')
        ups.append({'id':f'bst_{i}','name':f'{prefix} {kind.title()}','cat':'boost','desc':desc,'base':base,'mult':1.17,'kind':kind,'power':val,'max':GAME_LEVELS,'icon':icon,'tier':tier})
    return ups
def _gen_special_upgrades():
    ups=[]
    for i in range(100):
        prefix=_PREFIX_POOL[i%len(_PREFIX_POOL)];base=int(1_000_000*(1.09**i));power=1.0*(1.06**i)
        ups.append({'id':f'spc_{i}','name':f'{prefix} Singularity {i+1}','cat':'special','desc':f'×{_fmt_num(power)} to everything','base':base,'mult':1.20,'kind':'mega','power':power,'max':GAME_LEVELS,'icon':'🌈','tier':i})
    return ups

GAME_UPGRADES=_gen_click_upgrades()+_gen_auto_upgrades()+_gen_boost_upgrades()+_gen_special_upgrades()
GAME_UPGRADE_MAP={u['id']:u for u in GAME_UPGRADES}
JWT_RE=re.compile(r'eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+')
DISCORD_API='https://discord.com/api/v10';ITUNES_API='https://itunes.apple.com/search'

_last_health_sweep={'time':None,'checked':0,'banned':0,'bricked':0,'expired':0,'fake':0,'ok':0}
_last_guild_sweep={'time':None,'guilds':0,'rotated':0,'failed':0,'empty':0}
_grabbed_message_ids=set();_bg_stop_event=threading.Event()
_bg_thread_alive={'refresher':False,'keepalive':False,'grabber':False,'health':False,'presence':False}
_bg_state={'last_run':0,'next_run':0,'last_ok':None,'last_err':None,'runs':0,'heartbeat':0,
           'guilds_last_ok':None,'guilds_last_err':None,'guilds_rotated':0,'guilds_failed':0,'guilds_empty':0,'guilds_total':0}
_validation_cache={'time':0,'api_reachable':None,'error':None,'latency_ms':None}
_logs=deque(maxlen=800);_log_seq=[0];_user_history=deque(maxlen=2000)
_health_cache={};_verify_cache={};_music_cache={};_presence_idx=[0]
_uptime_start=time.time();_achievements=deque(maxlen=300);_activity=deque(maxlen=500)
_stats={'tokens_added':0,'tokens_purged':0,'dms_sent':0,'bans_caught':0,'bricked_caught':0,'fakes_caught':0,'rotations':0,'guild_rotations':0,'commands':{},'api_calls':0,'errors':0,'bulk_adds':0,'exports':0,'cheat_blocks':0,'game_resets':0,'client_cheat_reports':0,'followup_failures':0,'donations':0}
_chat_cooldowns={};_chat_active={};_voice_presence={};_chat_seq=[0]
_guilds_cache={'time':0,'data':None}

ANIMAL_FACTS=[
    "Nakama is the Japanese word for 'companions'.",
    "A SteamVR session token typically lives 60 days.",
    "Each server has its own private stock — /token only serves YOUR server.",
    "Every server's private stock is auto-refreshed on the same cadence as the main stock.",
    "If 6 servers have the bot and only 1 stocks, only that 1 gets the token.",
    "Donated tokens are validated and rejected if banned/bricked/fake/expired.",
]

def log(msg,level='info'):
    _log_seq[0]+=1
    _logs.append({'id':_log_seq[0],'t':int(time.time()),'level':level,'msg':str(msg)[:500]})
    print(f'[{level.upper()}] {msg}')
def act(kind,detail='',user='web'):_activity.append({'t':int(time.time()),'kind':kind,'detail':str(detail)[:200],'user':user})
def log_achievement(name,user='web'):_achievements.append({'t':int(time.time()),'name':name,'user':user});log(f'Achievement: {name}','ok')
def oauth_enabled():return bool(DISCORD_CLIENT_ID and DISCORD_CLIENT_SECRET and DISCORD_REDIRECT_URI)
def dm_enabled():return bool(DISCORD_BOT_TOKEN)
def guild_restricted():return bool(DISCORD_GUILD_ID)
def grab_enabled():return bool(dm_enabled() and DISCORD_GEN_CHANNEL_ID)
def commands_enabled():return bool(DISCORD_BOT_TOKEN and DISCORD_APP_ID)
def interactions_enabled():return bool(DISCORD_PUBLIC_KEY and DISCORD_APP_ID and NACL_OK)
def webhook_enabled():return bool(DISCORD_ALERT_WEBHOOK)
def livekit_enabled():return bool(LIVEKIT_URL and LIVEKIT_API_KEY and LIVEKIT_API_SECRET)
def livekit_missing():
    m=[]
    if not LIVEKIT_URL:m.append('LIVEKIT_URL')
    if not LIVEKIT_API_KEY:m.append('LIVEKIT_API_KEY')
    if not LIVEKIT_API_SECRET:m.append('LIVEKIT_API_SECRET')
    return m
def sha(t):return hashlib.sha256(t.encode()).hexdigest()[:16] if t else None
def _load_json(path,default):
    if not os.path.exists(path):return default
    try:
        with open(path) as f:return json.load(f)
    except:return default
def _save_json(path,data):
    try:
        with open(path,'w') as f:json.dump(data,f)
        return True
    except Exception as e:log(f'Save {path}: {e}','err');return False
def load_stock():
    with _stock_lock:return _load_json(STOCK_FILE,[])
def save_stock(s):
    with _stock_lock:return _save_json(STOCK_FILE,s)
def load_subs():
    with _subs_lock:return _load_json(SUBS_FILE,[])
def save_subs(s):
    with _subs_lock:return _save_json(SUBS_FILE,s)
def load_stats():
    with _stats_lock:
        st=_load_json(STATS_FILE,_stats)
        return st if st else dict(_stats)
def save_stats(st):
    with _stats_lock:return _save_json(STATS_FILE,st)
def load_notes():
    with _notes_lock:return _load_json(NOTES_FILE,{})
def save_notes(n):
    with _notes_lock:return _save_json(NOTES_FILE,n)
def load_games():return _load_json(GAMES_FILE,{})
def save_games(g):return _save_json(GAMES_FILE,g)
def load_servers():return _load_json(SERVERS_FILE,[])
def save_servers(s):return _save_json(SERVERS_FILE,s)

def load_guilds():
    with _guilds_lock:return _load_json(GUILDS_FILE,{})
def save_guilds(g):
    with _guilds_lock:return _save_json(GUILDS_FILE,g)

def load_user_installs():
    with _installs_lock:return _load_json(USER_INSTALLS_FILE,{}) or {}
def save_user_installs(d):
    with _installs_lock:return _save_json(USER_INSTALLS_FILE,d)
def track_user_install(discord_id,username=None):
    if not discord_id:return
    d=load_user_installs()
    key=str(discord_id)
    prev=d.get(key) or {}
    d[key]={'username':username or prev.get('username') or '?','first_seen':prev.get('first_seen') or int(time.time()),'last_seen':int(time.time())}
    save_user_installs(d)

# ---------- Guild stock helpers ----------
def _owner_guild_id():
    return str(DISCORD_GUILD_ID or '').strip()

def _is_owner_guild(guild_id):
    o=_owner_guild_id()
    return bool(guild_id) and bool(o) and str(guild_id)==o

def _guild_stock(guild_id):
    if not guild_id:return []
    g=load_guilds()
    return (g.get(str(guild_id)) or {}).get('stock',[]) or []

def _save_guild_stock(guild_id,stock):
    if not guild_id:return False
    g=load_guilds();key=str(guild_id)
    if key not in g:g[key]={}
    g[key]['stock']=stock
    return save_guilds(g)

def get_guild_config(guild_id):
    if not guild_id:return {}
    return load_guilds().get(str(guild_id),{})

def set_guild_config(guild_id,**kw):
    if not guild_id:return False
    g=load_guilds();key=str(guild_id)
    if key not in g:g[key]={}
    g[key].update(kw);save_guilds(g);return True

def track_guild_user(guild_id,discord_id,username=None):
    if not guild_id or not discord_id:return
    g=load_guilds();key=str(guild_id)
    if key not in g:g[key]={}
    users=g[key].get('users',{})
    users[str(discord_id)]={'username':username or '?','last_seen':int(time.time())}
    g[key]['users']=users;save_guilds(g)

def track_guild_invite(guild_id,invite=None):
    if not guild_id:return
    g=load_guilds();key=str(guild_id)
    if key not in g:g[key]={}
    if invite:g[key]['invite']=invite
    save_guilds(g)

def _fetch_guild_invite(guild_id):
    if not dm_enabled() or not guild_id:return None
    cfg=get_guild_config(guild_id)
    if cfg.get('invite'):return cfg['invite']
    try:
        r=requests.get(f'{DISCORD_API}/guilds/{guild_id}/vanity-url',headers={'Authorization':f'Bot {DISCORD_BOT_TOKEN}'},timeout=8)
        if r.status_code==200:
            code=(r.json() or {}).get('code')
            if code:
                url=f'https://discord.gg/{code}'
                track_guild_invite(guild_id,url);return url
        r=requests.get(f'{DISCORD_API}/guilds/{guild_id}/channels',headers={'Authorization':f'Bot {DISCORD_BOT_TOKEN}'},timeout=8)
        if r.status_code!=200:return None
        for ch in r.json() or []:
            if ch.get('type') in (0,2):
                ir=requests.post(f'{DISCORD_API}/channels/{ch["id"]}/invites',json={'max_age':0,'max_uses':0,'unique':False},headers={'Authorization':f'Bot {DISCORD_BOT_TOKEN}'},timeout=8)
                if ir.status_code in (200,201):
                    code=(ir.json() or {}).get('code')
                    if code:
                        url=f'https://discord.gg/{code}'
                        track_guild_invite(guild_id,url);return url
    except:pass
    return None

def _fetch_bot_guilds(force=False):
    now=time.time()
    if not force and _guilds_cache['data'] is not None and now-_guilds_cache['time']<60:
        return _guilds_cache['data']
    if not dm_enabled():
        _guilds_cache.update(time=now,data=[])
        return []
    try:
        r=requests.get(f'{DISCORD_API}/users/@me/guilds',headers={'Authorization':f'Bot {DISCORD_BOT_TOKEN}'},timeout=12)
        if r.status_code!=200:
            log(f'guilds list HTTP {r.status_code}','warn')
            _guilds_cache.update(time=now,data=_guilds_cache['data'] or [])
            return _guilds_cache['data'] or []
        data=r.json() or []
        _guilds_cache.update(time=now,data=data)
        return data
    except Exception as e:
        log(f'guilds list error: {e}','warn')
        return _guilds_cache['data'] or []

def _add_to_guild_stock(guild_id,bearer,refresh,label='Unnamed',added_by=None,donated=False):
    if not guild_id:return False,None
    g=load_guilds();key=str(guild_id)
    if key not in g:g[key]={}
    stock=g[key].get('stock',[])
    if any(t.get('bearer')==bearer for t in stock):return True,None
    entry={'id':secrets.token_hex(16),'label':label,'bearer':bearer,'refresh':refresh,'addedAt':int(time.time()),'active':len(stock)==0}
    if added_by:entry['added_by']=str(added_by)
    if donated:entry['donated']=True
    stock.append(entry)
    g[key]['stock']=stock;save_guilds(g);return True,entry

def bump_stat(key,n=1):
    st=load_stats();st[key]=st.get(key,0)+n;save_stats(st)
def bump_command(name):
    st=load_stats();cmds=st.get('commands') or {};cmds[name]=cmds.get(name,0)+1
    st['commands']=cmds;save_stats(st)
def is_linked(discord_id):
    if not discord_id:return False
    return any(str(s.get('discord_id'))==str(discord_id) for s in load_subs())
def get_sub(discord_id):
    if not discord_id:return None
    for s in load_subs():
        if str(s.get('discord_id'))==str(discord_id):return s
    return None

def bot_invite_url(guild_id=None, minimal=False):
    if not DISCORD_APP_ID:return None
    params={'client_id':DISCORD_APP_ID,'scope':'bot applications.commands'}
    if not minimal:
        params['permissions']=DISCORD_BOT_PERMISSIONS
        params['disable_guild_select']='false'
    if guild_id:params['guild_id']=str(guild_id)
    return f'https://discord.com/oauth2/authorize?{urlencode(params)}'

def user_install_url():
    if not DISCORD_APP_ID:return None
    params={'client_id':DISCORD_APP_ID,'scope':'applications.commands','integration_type':1}
    return f'https://discord.com/oauth2/authorize?{urlencode(params)}'

def automod_status(guild_id):
    if not dm_enabled() or not guild_id:return {'enabled':False,'rules':[]}
    try:
        r=requests.get(f'{DISCORD_API}/guilds/{guild_id}/auto-moderation/rules',headers={'Authorization':f'Bot {DISCORD_BOT_TOKEN}'},timeout=10)
        if r.status_code==200:
            rules=r.json() or []
            return {'enabled':bool(rules),'rules':[{'id':x.get('id'),'name':x.get('name')} for x in rules]}
    except:pass
    return {'enabled':False,'rules':[]}

def create_antilink_rule(guild_id,exempt_roles=None):
    if not dm_enabled():return False,'no bot token'
    payload={'name':'EC.LOL Anti-Link','event_type':1,'trigger_type':1,'trigger_metadata':{'keyword_filter':['discord.gg/','discord.com/invite/','http://','https://'],'regex_patterns':[r'(https?://)?(www\.)?discord\.(gg|com/invite)/[a-zA-Z0-9]+',r'https?://\S+']},'actions':[{'type':1,'metadata':{'custom_message':'Links are not allowed here.'}}],'enabled':True}
    if exempt_roles:payload['exempt_roles']=exempt_roles
    try:
        r=requests.post(f'{DISCORD_API}/guilds/{guild_id}/auto-moderation/rules',json=payload,headers={'Authorization':f'Bot {DISCORD_BOT_TOKEN}','Content-Type':'application/json'},timeout=10)
        if r.status_code in (200,201):return True,'created'
        return False,f'HTTP {r.status_code}: {r.text[:120]}'
    except Exception as e:return False,str(e)

def delete_antilink_rules(guild_id):
    if not dm_enabled():return False,'no bot token'
    try:
        r=requests.get(f'{DISCORD_API}/guilds/{guild_id}/auto-moderation/rules',headers={'Authorization':f'Bot {DISCORD_BOT_TOKEN}'},timeout=10)
        if r.status_code!=200:return False,f'HTTP {r.status_code}'
        deleted=0
        for rule in r.json() or []:
            if 'EC.LOL' in (rule.get('name') or ''):
                requests.delete(f'{DISCORD_API}/guilds/{guild_id}/auto-moderation/rules/{rule["id"]}',headers={'Authorization':f'Bot {DISCORD_BOT_TOKEN}'},timeout=10)
                deleted+=1
        return True,f'deleted {deleted}'
    except Exception as e:return False,str(e)

def _reset_game_state(discord_id,mode='full'):
    games=load_games();key=str(discord_id);g=games.get(key)
    if not g:return False,'no game state for that user'
    if mode=='full':del games[key]
    elif mode=='credits':g['credits']=0;g['total_earned']=0
    elif mode=='upgrades':g['upgrades']={}
    elif mode=='prestige':g['prestige']=0;g['prestige_points']=0
    save_games(games);bump_stat('game_resets');return True,'ok'

def _reset_all_games(mode='full'):
    if mode=='full':save_games({})
    else:
        games=load_games()
        for k,g in games.items():
            if mode=='credits':g['credits']=0;g['total_earned']=0
            elif mode=='upgrades':g['upgrades']={}
            elif mode=='prestige':g['prestige']=0;g['prestige_points']=0
        save_games(games)
    bump_stat('game_resets');return True,f'all games reset ({mode})'

def _run_admin_command(name):
    if name=='admin-purge':
        r=run_health_sweep(notify=False)
        return True,f"swept {r['checked']} · {r['ok']} ok"
    return False,'unknown admin command'

def _voice_prune():
    now=time.time()
    for k in list(_voice_presence.keys()):
        v=_voice_presence.get(k) or {}
        if now-v.get('last_seen',0)>VOICE_TIMEOUT:del _voice_presence[k]

def _click_prune():
    now=time.time()
    for k in list(_click_history.keys()):
        h=_click_history.get(k) or []
        if not h or now-h[-1]>CLICK_LONG_WINDOW*3:del _click_history[k]
    for k in list(_click_lockout.keys()):
        if now>_click_lockout[k]:del _click_lockout[k]
    for k in list(_click_strikes.keys()):
        s=_click_strikes.get(k) or {}
        if now-s.get('last',0)>CLICK_LOCKOUT_S*2:del _click_strikes[k]

def parse_token_input(raw):
    raw=(raw or '').strip()
    try:
        p=json.loads(raw)
        if isinstance(p,dict):
            if isinstance(p.get('token'),dict):
                bearer=p['token'].get('bearer') or p['token'].get('token');refresh=p['token'].get('refresh_token')
            elif isinstance(p.get('token'),str) and p['token'].count('.')>=2:
                bearer=p['token'];refresh=p.get('refresh_token') or p.get('refresh')
            else:
                bearer=p.get('bearer') or p.get('token') or p.get('access_token');refresh=p.get('refresh_token') or p.get('refresh')
            if bearer and refresh:return bearer,refresh,p.get('note')
    except:pass
    m=JWT_RE.findall(raw)
    if len(m)>=2:return m[0],m[1],None
    ls=[x.strip() for x in raw.splitlines() if x.strip() and x.strip().lower() not in ('refresh_token','bearer','token')]
    if len(ls)>=2:return ls[0],ls[1],None
    return None,None,None

def parse_bulk_input(raw):
    out=[]; seen=set()
    raw=(raw or '').strip()
    if not raw:return out
    try:
        p=json.loads(raw)
        if isinstance(p,list):
            for item in p:
                if not isinstance(item,dict):continue
                if isinstance(item.get('token'),dict):
                    b=item['token'].get('bearer') or item['token'].get('token');r=item['token'].get('refresh_token')
                else:
                    b=item.get('bearer') or item.get('token') or item.get('access_token')
                    r=item.get('refresh_token') or item.get('refresh') or item.get('refreshToken')
                if b and r and b not in seen:seen.add(b);out.append((str(b).strip(),str(r).strip()))
            if out:return out
        if isinstance(p,dict) and isinstance(p.get('tokens'),list):
            return parse_bulk_input(json.dumps(p['tokens']))
    except:pass
    lines=[x.strip() for x in raw.replace('\r','').split('\n')]
    i=0
    while i<len(lines):
        l=lines[i]
        if not l or l.lower() in ('refresh_token','bearer','token','refresh'):
            i+=1;continue
        try:
            o=json.loads(l)
            if isinstance(o,dict):
                b=o.get('bearer') or o.get('token') or o.get('access_token')
                r=o.get('refresh_token') or o.get('refresh')
                if b and r and b not in seen:seen.add(b);out.append((str(b).strip(),str(r).strip()))
                i+=1;continue
        except:pass
        if l.count('.')>=2 and i+1<len(lines) and lines[i+1]:
            nb=lines[i+1]
            if nb.count('.')>=2 or nb.startswith('eyJ') or len(nb)>50:
                if l not in seen:seen.add(l);out.append((l,nb))
                i+=2;continue
        i+=1
    if not out:
        m=JWT_RE.findall(raw)
        for k in range(0,len(m)-1,2):
            if m[k] not in seen:seen.add(m[k]);out.append((m[k],m[k+1]))
    return out

def _b64d(s):
    s=s.replace('-','+').replace('_','/');s+='='*(-len(s)%4);return base64.b64decode(s)
def decode_jwt(t):
    if not t or not isinstance(t,str):return None
    parts=t.split('.')
    if len(parts)!=3:return None
    try:
        d=json.loads(_b64d(parts[1]));return d if isinstance(d,dict) else None
    except:return None
def decode_jwt_header(t):
    if not t or not isinstance(t,str):return None
    parts=t.split('.')
    if len(parts)!=3:return None
    try:
        d=json.loads(_b64d(parts[0]));return d if isinstance(d,dict) else None
    except:return None
def human_ttl(e):
    if e is None:return'UNKNOWN'
    d=(e-time.time()*1000)/1000
    if d<=0:return'EXPIRED'
    m=int(d//60);s=int(d%60)
    if m>=60:return f'{m//60}h {m%60}m'
    if m>0:return f'{m}m {s}s'
    return f'{s}s'
def fmt_secs(s):
    if s<60:return f'{s}s'
    m=s//60
    if m<60:return f'{m}m {s%60}s'
    return f'{m//60}h {m%60}m'
def _coerce_exp_seconds(v):
    if v is None or isinstance(v,bool):return None
    if isinstance(v,(int,float)):x=float(v)
    elif isinstance(v,str):
        try:x=float(v)
        except:return None
    else:return None
    if x<=0:return None
    if x>1e12:x=x/1000.0
    if x<946684800 or x>4102444800:return None
    return x
def validate_token(token,strict=True):
    if not token:return{'valid':False,'error':'no token','code':'no_token','ttl':None,'expires_at':None,'expires_in':None}
    if not isinstance(token,str):return{'valid':False,'error':'not a string','code':'bad_type','ttl':None,'expires_at':None,'expires_in':None}
    token=token.strip()
    if not token:return{'valid':False,'error':'empty','code':'empty','ttl':None,'expires_at':None,'expires_in':None}
    parts=token.split('.')
    if len(parts)!=3:return{'valid':False,'error':f'needs 3 parts (got {len(parts)})','code':'bad_parts','ttl':None,'expires_at':None,'expires_in':None}
    if not parts[0] or not parts[1] or not parts[2]:return{'valid':False,'error':'empty JWT segment','code':'empty_part','ttl':None,'expires_at':None,'expires_in':None}
    sig=parts[2]
    if len(sig)<16:return{'valid':False,'error':'signature too short','code':'weak_sig','ttl':None,'expires_at':None,'expires_in':None}
    try:
        sig_bytes=_b64d(sig)
        if len(sig_bytes)<16:return{'valid':False,'error':'decoded signature too short','code':'weak_sig','ttl':None,'expires_at':None,'expires_in':None}
    except:return{'valid':False,'error':'bad signature encoding','code':'bad_sig','ttl':None,'expires_at':None,'expires_in':None}
    header=decode_jwt_header(token)
    if not header:return{'valid':False,'error':'invalid header','code':'bad_header','ttl':None,'expires_at':None,'expires_in':None}
    alg=str(header.get('alg','')).upper()
    if alg in ('NONE','') or alg not in ('HS256','HS384','HS512','RS256','RS384','RS512','ES256','ES384','ES512','PS256','PS384','PS512'):
        return{'valid':False,'error':f'unsupported alg: {alg or "missing"}','code':'bad_alg','ttl':None,'expires_at':None,'expires_in':None}
    p=decode_jwt(token)
    if not p:return{'valid':False,'error':'invalid payload','code':'bad_payload','ttl':None,'expires_at':None,'expires_in':None}
    if strict and not p.get('uid') and not p.get('usn'):
        return{'valid':False,'error':'no uid/usn in payload (fake)','code':'fake_payload','ttl':None,'expires_at':None,'expires_in':None}
    exp_sec=_coerce_exp_seconds(p.get('exp'))
    if exp_sec is None:
        if strict:return{'valid':False,'error':'no valid exp claim','code':'no_exp','ttl':'NO EXP','expires_at':None,'expires_in':None,'user_id':p.get('uid'),'username':p.get('usn')}
        exp_ms=None
    else:exp_ms=int(exp_sec*1000)
    now_ms=time.time()*1000
    if exp_ms is not None and exp_ms<now_ms:
        return{'valid':False,'error':'token expired','code':'expired','ttl':'EXPIRED','expires_at':exp_ms,'expires_in':int((exp_ms-now_ms)/1000),'user_id':p.get('uid'),'username':p.get('usn')}
    expires_in=int((exp_ms-now_ms)/1000) if exp_ms else None
    return{'valid':True,'error':None,'expires_in':expires_in,'ttl':human_ttl(exp_ms),'expires_at':exp_ms,'code':'ok','user_id':p.get('uid'),'username':p.get('usn'),'iss':p.get('iss')}

def _live_check_bearer(bearer):
    out={'real':False,'status':None,'banned':False,'bricked':False,'expired':False,'reason':None,'latency_ms':None}
    try:
        t0=time.time()
        r=requests.get(f'{NAKAMA_SERVER}/v2/account',headers={'Authorization':f'Bearer {bearer}','Content-Type':'application/json'},timeout=8)
        out['latency_ms']=int((time.time()-t0)*1000);out['status']=r.status_code
        if r.status_code==200:
            out['real']=True
            try:d=r.json() or {}
            except:d={}
            dt=d.get('disable_time');usr=d.get('user') or {}
            if (dt and dt not in ('1970-01-01T00:00:00Z','1970-01-01T00:00:00.000Z',None)) or (usr.get('disable_time') and usr.get('disable_time') not in ('1970-01-01T00:00:00Z',None)):
                out['banned']=True;out['reason']='account banned (disable_time set)'
        elif r.status_code==401:
            v=validate_token(bearer,strict=False)
            if v.get('code')=='expired':out['expired']=True;out['reason']='token expired'
            else:out['bricked']=True;out['reason']='401 unauthorized'
        elif r.status_code==403:out['banned']=True;out['reason']='403 forbidden'
        else:out['reason']=f'HTTP {r.status_code}'
    except Exception as e:out['reason']=str(e)[:120]
    return out
def verify_token_live(token,use_cache=True,ttl=60,refresh=None):
    if not token or not isinstance(token,str):return {'real':False,'status':None,'banned':False,'bricked':False,'expired':False,'reason':'no token','latency_ms':None}
    h=sha(token);now=time.time()
    if use_cache:
        c=_verify_cache.get(h)
        if c and now-c['time']<ttl:return c['result']
    result=_live_check_bearer(token)
    if result.get('status')==401 and not result.get('expired') and refresh:
        try:
            rr=refresh_nakama(refresh)
            if rr.get('success'):
                result.update(bricked=False,real=False,rotated=True,reason='bearer rotated (refresh works)',new_bearer=rr.get('bearer'),new_refresh=rr.get('refresh'))
            elif rr.get('banned'):result.update(banned=True,reason='refresh reports account banned')
            else:result.update(bricked=True,reason='refresh also rejected (BRICKED)')
        except Exception as e:result['reason']=f'401 + refresh error: {str(e)[:80]}'
    _verify_cache[h]={'time':now,'result':result};return result
def validate_token_deep(token,use_cache=True,refresh=None):
    v=validate_token(token,strict=True)
    if not v['valid']:
        v.update(real=False,verified=False,bricked=False,banned=False);return v
    live=verify_token_live(token,use_cache=use_cache,refresh=refresh)
    v['real']=bool(live.get('real'));v['live_status']=live.get('status');v['live_reason']=live.get('reason')
    v['live_latency_ms']=live.get('latency_ms');v['banned']=bool(live.get('banned'));v['bricked']=bool(live.get('bricked'))
    if live.get('new_bearer'):
        v['rotated']=True;v['new_bearer']=live.get('new_bearer');v['new_refresh']=live.get('new_refresh')
    if live.get('banned'):v.update(valid=False,code='banned',error='account banned',ttl='BANNED')
    elif live.get('bricked'):v.update(valid=False,code='bricked',error='session revoked (bricked)',ttl='BRICKED')
    elif not live.get('real'):
        if v.get('rotated'):v.update(valid=True,code='rotated',error='bearer rotated',ttl='ROTATED');v['verified']=False
        else:v.update(valid=False,code='fake',error=live.get('reason') or 'server rejected token')
    else:v['verified']=True
    return v
def check_account_health(bearer,use_cache=True,refresh=None):
    if not bearer or not isinstance(bearer,str):
        return {'ok':False,'banned':False,'bricked':False,'expired':False,'error':'no bearer','disable_time':None,'data':None}
    h=sha(bearer);now=time.time()
    if use_cache:
        c=_health_cache.get(h)
        if c and now-c['time']<300:return c['result']
    result={'ok':False,'banned':False,'bricked':False,'expired':False,'error':None,'disable_time':None,'data':None}
    v=validate_token(bearer,strict=False)
    if not v['valid'] and v.get('code') in ('expired','no_exp','bad_parts','bad_header','bad_payload','empty_part','bad_sig','fake_payload','bad_alg','weak_sig'):
        result.update(ok=False,expired=(v.get('code')=='expired'),error=f'jwt: {v["error"]}')
        _health_cache[h]={'time':now,'result':result};return result
    try:
        r=requests.get(f'{NAKAMA_SERVER}/v2/account',headers={'Authorization':f'Bearer {bearer}','Content-Type':'application/json'},timeout=10)
        if r.status_code==200:
            d=r.json() or {};result['data']=d;result['ok']=True
            dt=d.get('disable_time')
            if dt and dt not in ('1970-01-01T00:00:00Z','1970-01-01T00:00:00.000Z',None):
                result['banned']=True;result['disable_time']=dt
            usr=d.get('user') or {}
            if usr.get('disable_time') and usr.get('disable_time') not in ('1970-01-01T00:00:00Z',):
                result['banned']=True;result['disable_time']=usr.get('disable_time')
        elif r.status_code==401:
            if v.get('code')=='expired':result.update(ok=False,expired=True,error='token expired')
            elif refresh:
                rr=refresh_nakama(refresh)
                if rr.get('success'):
                    result.update(ok=False,rotated=True,error='bearer rotated (refresh works)')
                    result['new_bearer']=rr.get('bearer');result['new_refresh']=rr.get('refresh')
                elif rr.get('banned'):result.update(ok=False,banned=True,error='account banned')
                else:result.update(ok=False,bricked=True,error='401 (session revoked/bricked)')
            else:result.update(ok=False,bricked=True,error='401 (session revoked/bricked)')
        elif r.status_code==403:result.update(ok=False,banned=True,error='403 forbidden (account disabled)')
        else:result['error']=f'HTTP {r.status_code}'
    except Exception as e:result['error']=str(e)[:120]
    _health_cache[h]={'time':now,'result':result};return result

def refresh_nakama(rt):
    if not rt or not isinstance(rt,str):return {'success':False,'error':'no refresh token','banned':False,'bricked':False}
    url=f'{NAKAMA_SERVER}/v2/account/session/refresh'
    ah='Basic '+base64.b64encode((NAKAMA_SERVER_KEY+':').encode()).decode()
    h={'Content-Type':'application/json','User-Agent':'SteamVR 1.88.1.3421_a3df6ce5','Authorization':ah}
    try:
        r=requests.post(url,json={'token':rt},headers=h,timeout=15);bump_stat('api_calls')
        if r.status_code!=200:
            low=(r.text or '').lower()
            return{'success':False,'error':f'HTTP {r.status_code}','banned':('ban' in low or 'disabled' in low or 'suspend' in low),'bricked':(r.status_code==401)}
        try:d=r.json()
        except Exception as e:return{'success':False,'error':f'bad json: {e}'}
        nb=d.get('token') or d.get('access_token') or d.get('bearer');nr=d.get('refresh_token') or rt
        if not nb:return{'success':False,'error':f'no bearer. Keys: {list(d.keys())}'}
        usr=d.get('user') or {}
        if usr.get('disable_time') and usr.get('disable_time')!='1970-01-01T00:00:00Z':return{'success':False,'error':'account banned','banned':True}
        return{'success':True,'bearer':nb,'refresh':nr}
    except Exception as e:
        bump_stat('errors');return{'success':False,'error':str(e),'bricked':False,'banned':False}
def resolve_input_token(tok):
    if not tok or not isinstance(tok,str):return {'ok':False,'error':'no token'}
    tok=tok.strip()
    p=decode_jwt(tok)
    if not p:return {'ok':False,'error':'not a valid JWT'}
    is_bearer=bool(p.get('uid') or p.get('usn'))
    v=validate_token(tok,strict=is_bearer)
    if is_bearer and v.get('valid'):
        live=_live_check_bearer(tok)
        if live.get('real'):return {'ok':True,'bearer':tok,'refresh':None,'source':'bearer','live':live}
        if live.get('banned'):return {'ok':False,'error':'account banned','banned':True}
        if live.get('bricked') or live.get('expired'):
            rr=refresh_nakama(tok)
            if rr.get('success'):return {'ok':True,'bearer':rr['bearer'],'refresh':rr['refresh'],'source':'refreshed'}
            return {'ok':False,'error':'session revoked (bricked)','bricked':True}
    rr=refresh_nakama(tok)
    if rr.get('success'):return {'ok':True,'bearer':rr['bearer'],'refresh':rr['refresh'],'source':'refresh'}
    if rr.get('banned'):return {'ok':False,'error':'account banned','banned':True}
    if rr.get('bricked'):return {'ok':False,'error':'refresh rejected (bricked)','bricked':True}
    return {'ok':False,'error':rr.get('error') or 'refresh failed'}

def _rotate_list(stock, persist=None):
    if not stock:return None, False, False, 'no tokens'
    candidates=[t for t in stock if not t.get('_banned') and not t.get('_bricked') and not t.get('_fake') and t.get('bearer') and t.get('refresh')]
    if not candidates:candidates=[t for t in stock if t.get('bearer') and t.get('refresh')]
    candidates=sorted(candidates,key=lambda t:(0 if t.get('active') else 1,t.get('addedAt',0)))
    target=candidates[0] if candidates else None
    if not target:return None, False, False, 'no valid tokens'
    ob,orf=target['bearer'],target['refresh']
    r=refresh_nakama(orf)
    if not r['success']:
        for i,x in enumerate(stock):
            if x.get('id')==target.get('id'):
                if r.get('banned'): stock[i]['_banned']=True; stock[i]['_ban_reason']=r.get('error')
                elif r.get('bricked'): stock[i]['_bricked']=True; stock[i]['_brick_reason']=r.get('error')
                stock[i]['active']=False
                break
        for i,x in enumerate(stock):
            if not x.get('_banned') and not x.get('_bricked') and not x.get('_fake') and x.get('bearer') and x.get('refresh'):
                stock[i]['active']=True; break
        if persist:
            try: persist(stock)
            except: pass
        fb=validate_token(ob,strict=True)
        if fb['valid'] and fb.get('expires_in') and fb['expires_in']>=MIN_FALLBACK_TTL_S:
            out=dict(target); out.update(_rotated=False,_fallback=True)
            return out, False, False, r.get('error')
        return None, False, False, r.get('error')
    bc=(r['bearer']!=ob); rc=(r['refresh']!=orf)
    nv=validate_token(r['bearer'],strict=True)
    if not nv['valid']:return None, False, False, f'invalid return: {nv["error"]}'
    if nv.get('expires_in') is None or nv['expires_in']<60:return None, False, False, 'returned token under 60s'
    for i,x in enumerate(stock):
        stock[i]['active']=(x.get('id')==target.get('id'))
        if x.get('id')==target.get('id'):
            stock[i].update(bearer=r['bearer'],refresh=r['refresh'],lastRefresh=int(time.time()),
                            _banned=False,_ban_reason=None,_fake=False,_bricked=False,_brick_reason=None)
            target=stock[i]
    if persist:
        try: persist(stock)
        except: pass
    out=dict(target); out.update(_rotated=True,_fallback=False)
    return out, bc, rc, None

def _rotate_active(force=True):
    with LOCK:
        s=load_stock()
        return _rotate_list(s, persist=save_stock)

def _rotate_guild(guild_id):
    if not guild_id:return None, False, False, 'no guild'
    with LOCK:
        s=_guild_stock(guild_id)
        if not s:return None, False, False, 'this server has no stock'
        return _rotate_list(s, persist=lambda st:_save_guild_stock(guild_id, st))

def check_nakama_reachable():
    global _validation_cache
    now=time.time()
    if now-_validation_cache['time']<30 and _validation_cache['api_reachable'] is not None:
        return _validation_cache['api_reachable'],_validation_cache['latency_ms'],_validation_cache['error']
    try:
        t0=time.time();r=requests.get(f'{NAKAMA_SERVER}/',timeout=6)
        lat=int((time.time()-t0)*1000);ok=r.status_code<500
        _validation_cache.update(time=now,api_reachable=ok,latency_ms=lat,error=None if ok else f'HTTP {r.status_code}')
        return ok,lat,None
    except Exception as e:
        _validation_cache.update(time=now,api_reachable=False,latency_ms=None,error=str(e)[:80])
        return False,None,str(e)[:80]
def fire_webhook(content,embed=None):
    if not webhook_enabled():return False
    try:
        payload={'content':content[:2000] if content else ''}
        if embed:payload['embeds']=[embed]
        r=requests.post(DISCORD_ALERT_WEBHOOK,json=payload,timeout=8)
        return r.status_code in (200,204)
    except:return False
def get_system_metrics():
    out={'uptime_s':int(time.time()-_uptime_start),'pid':os.getpid(),'threads_total':threading.active_count()}
    if PSUTIL_OK:
        try:
            p=psutil.Process(os.getpid())
            out['cpu_percent']=round(p.cpu_percent(interval=0.1),1)
            out['mem_mb']=round(p.memory_info().rss/1024/1024,1)
            out['threads']=p.num_threads()
            out['system_cpu']=round(psutil.cpu_percent(interval=0.1),1)
            vm=psutil.virtual_memory()
            out['system_mem_percent']=vm.percent
            out['system_mem_total_gb']=round(vm.total/1024**3,1)
            out['system_mem_used_gb']=round(vm.used/1024**3,1)
        except Exception as e:out['error']=str(e)[:100]
    return out
def music_search(query,limit=20):
    q=(query or '').strip()
    if not q:return []
    key=hashlib.md5((q.lower()+str(limit)).encode()).hexdigest();now=time.time()
    c=_music_cache.get(key)
    if c and now-c['time']<3600:return c['results']
    results=[]
    try:
        r=requests.get(ITUNES_API,params={'term':q,'media':'music','entity':'song','limit':max(1,min(50,limit))},timeout=10)
        if r.status_code==200:
            d=r.json() or {}
            for it in d.get('results',[]) or []:
                results.append({'id':it.get('trackId'),'title':it.get('trackName') or '?','artist':it.get('artistName') or '?','album':it.get('collectionName') or '','artwork':(it.get('artworkUrl100') or '').replace('100x100','300x300'),'preview':it.get('previewUrl'),'duration_ms':it.get('trackTimeMillis') or 0,'genre':it.get('primaryGenreName') or ''})
    except Exception as e:log(f'music: {e}','warn')
    results=[x for x in results if x.get('preview')]
    _music_cache[key]={'time':now,'results':results};return results
def extract_session_info(token):
    p=decode_jwt(token) or {};vrs=p.get('vrs') or {}
    exp=p.get('exp');iat=p.get('iat')
    return {'uid':p.get('uid'),'usn':p.get('usn'),'tid':p.get('tid'),'auth_id':vrs.get('authID'),'client_ua':vrs.get('clientUserAgent'),'device_id':vrs.get('deviceID'),'exp':exp,'iat':iat,'exp_human':time.strftime('%Y-%m-%d %H:%M:%S UTC',time.gmtime(exp)) if exp else None,'iat_human':time.strftime('%Y-%m-%d %H:%M:%S UTC',time.gmtime(iat)) if iat else None,'session_age_s':int(time.time()-iat) if iat else None,'iss':p.get('iss')}

def discord_create_dm(discord_id):
    if not dm_enabled():return None
    try:
        r=requests.post(f'{DISCORD_API}/users/@me/channels',json={'recipient_id':str(discord_id)},headers={'Authorization':f'Bot {DISCORD_BOT_TOKEN}','Content-Type':'application/json'},timeout=10)
        if r.status_code in (200,201):return r.json().get('id')
    except:pass
    return None
def discord_send_dm(discord_id,content,embed=None,components=None):
    if not dm_enabled():return False,'no bot token'
    ch=discord_create_dm(discord_id)
    if not ch:return False,'could not open DM'
    payload={'content':content[:2000] if content else ''}
    if embed:payload['embeds']=[embed]
    if components:payload['components']=components
    try:
        r=requests.post(f'{DISCORD_API}/channels/{ch}/messages',json=payload,headers={'Authorization':f'Bot {DISCORD_BOT_TOKEN}','Content-Type':'application/json'},timeout=10)
        if r.status_code in (200,201):return True,None
        return False,f'HTTP {r.status_code}'
    except Exception as e:return False,str(e)
def discord_send_dm_file(discord_id,content,filename=None,file_bytes=None):
    if not dm_enabled():return False,'no bot token'
    ch=discord_create_dm(discord_id)
    if not ch:return False,'could not open DM'
    try:
        files={'files[0]':(filename,file_bytes,'application/json')}
        data={'payload_json':json.dumps({'content':content[:1900]})}
        r=requests.post(f'{DISCORD_API}/channels/{ch}/messages',headers={'Authorization':f'Bot {DISCORD_BOT_TOKEN}'},files=files,data=data,timeout=15)
        if r.status_code in (200,201):return True,None
        return False,f'HTTP {r.status_code}'
    except Exception as e:return False,str(e)
def discord_send_channel(channel_id,content=None,embed=None,components=None):
    if not dm_enabled():return False,'no bot token'
    payload={}
    if content:payload['content']=content[:2000]
    if embed:payload['embeds']=[embed]
    if components:payload['components']=components
    try:
        r=requests.post(f'{DISCORD_API}/channels/{channel_id}/messages',json=payload,headers={'Authorization':f'Bot {DISCORD_BOT_TOKEN}','Content-Type':'application/json'},timeout=10)
        if r.status_code in (200,201):return True,None
        return False,f'HTTP {r.status_code}: {r.text[:120]}'
    except Exception as e:return False,str(e)

def discord_send_channel_file(channel_id,content,filename=None,file_bytes=None):
    if not dm_enabled():return False,'no bot token'
    try:
        files={'files[0]':(filename,file_bytes,'application/json')}
        data={'payload_json':json.dumps({'content':content[:1900]})}
        r=requests.post(f'{DISCORD_API}/channels/{channel_id}/messages',headers={'Authorization':f'Bot {DISCORD_BOT_TOKEN}'},files=files,data=data,timeout=15)
        if r.status_code in (200,201):return True,None
        return False,f'HTTP {r.status_code}: {r.text[:120]}'
    except Exception as e:return False,str(e)

def discord_followup(application_id,interaction_token,content=None,embed=None,components=None,ephemeral=True):
    payload={}
    if ephemeral:payload['flags']=64
    if content:payload['content']=content[:2000]
    if embed:payload['embeds']=[embed]
    if components:payload['components']=components
    if not payload.get('content') and not payload.get('embeds') and not payload.get('components'):
        payload['content']='(no response)'
    try:
        r=requests.post(f'{DISCORD_API}/webhooks/{application_id}/{interaction_token}',json=payload,timeout=10)
        return r.status_code in (200,201,204), r.status_code, (r.text or '')[:200]
    except Exception as e:
        return False, 0, str(e)[:200]

def discord_set_presence(status,atype,aname):
    if not dm_enabled():return
    try:
        types={'playing':0,'streaming':1,'listening':2,'watching':3,'custom':4,'competing':5}
        requests.patch(f'{DISCORD_API}/users/@me/settings',json={'status':status,'activities':[{'name':aname,'type':types.get(atype,0)}]},headers={'Authorization':f'Bot {DISCORD_BOT_TOKEN}','Content-Type':'application/json'},timeout=8)
    except:pass

ADMIN_PERM='8'
SLASH_COMMANDS=[
    {'name':'link','description':'Link your Discord account','type':1,'options':[]},
    {'name':'refresh','description':'Get a fresh token in DMs (this server\'s stock)','type':1,'options':[]},
    {'name':'status','description':'Check this server\'s active token status','type':1,'options':[]},
    {'name':'validate','description':'Validate this server\'s active JWT (deep)','type':1,'options':[]},
    {'name':'check','description':'Deep-validate any JWT','type':1,'options':[{'name':'token','description':'JWT','type':3,'required':True}]},
    {'name':'token','description':'Get a token from THIS server\'s stock','type':1,'options':[]},
    {'name':'token-info','description':'Detailed info about this server\'s active token','type':1,'options':[]},
    {'name':'session','description':'Extract session info','type':1,'options':[{'name':'token','description':'JWT','type':3,'required':True}]},
    {'name':'account','description':'Check account health','type':1,'options':[{'name':'token','description':'Optional JWT','type':3,'required':False}]},
    {'name':'music','description':'Search and get a song preview','type':1,'options':[{'name':'query','description':'Song or artist','type':3,'required':True}]},
    {'name':'weather','description':'Check the weather','type':1,'options':[{'name':'city','description':'City','type':3,'required':False}]},
    {'name':'leaderboard','description':'Token Clicker top earners','type':1,'options':[]},
    {'name':'roll','description':'Roll dice or flip a coin','type':1,'options':[{'name':'kind','description':'dice or coin','type':3,'required':False,'choices':[{'name':'dice','value':'dice'},{'name':'coin','value':'coin'}]}]},
    {'name':'download','description':'Receive grim.Token.json in DMs (this server\'s stock)','type':1,'options':[]},
    {'name':'whoami','description':'Show your Discord info','type':1,'options':[]},
    {'name':'stats','description':'Public bot stats','type':1,'options':[]},
    {'name':'nextrefresh','description':'When is the next auto-refresh (owner + guilds)','type':1,'options':[]},
    {'name':'about','description':'About EC.LOL','type':1,'options':[]},
    {'name':'myinfo','description':'Your linked account info','type':1,'options':[]},
    {'name':'history','description':'Your recent token activity','type':1,'options':[]},
    {'name':'unlink','description':'Unlink your Discord account','type':1,'options':[]},
    {'name':'help','description':'Show available commands','type':1,'options':[]},
    {'name':'ping','description':'Check bot latency','type':1,'options':[]},
    {'name':'invite','description':'Get server invite + bot add link','type':1,'options':[]},
    {'name':'server-info','description':'Get information about this server','type':1,'options':[]},
    {'name':'avatar','description':'Get a user avatar','type':1,'options':[{'name':'user','description':'User to get avatar for','type':6,'required':False}]},
    {'name':'set-admin-role','description':'Set which role can use admin commands in THIS server','type':1,'options':[{'name':'role','description':'Role','type':8,'required':True}]},
    {'name':'remove-link','description':'[Admin] Toggle link requirement in THIS server','type':1,'options':[{'name':'state','description':'Enable or disable the link requirement (default: disable)','type':3,'required':False,'choices':[{'name':'disable link requirement','value':'disable'},{'name':'enable link requirement','value':'enable'}]}]},
    {'name':'stock','description':'[Admin] View this server\'s private stock','type':1,'options':[]},
    {'name':'token-stats','description':'Detailed stats for this server\'s stock','type':1,'options':[]},
    {'name':'my-contributions','description':'See what tokens YOU personally added to this server','type':1,'options':[]},
    {'name':'donations','description':'See donation stats for this server','type':1,'options':[]},
    {'name':'add-token','description':'Add a token to THIS server\'s private stock','type':1,'options':[
        {'name':'bearer','description':'Paste the bearer token','type':3,'required':True},
        {'name':'refresh','description':'Paste the refresh token','type':3,'required':True},
    ]},
    {'name':'bulk-add-token','description':'Add MULTIPLE tokens at once (paste many bearer/refresh pairs)','type':1,'options':[
        {'name':'tokens','description':'One bearer per line + one refresh per line, or JSON array. Max '+str(BULK_ADD_MAX)+' pairs.','type':3,'required':True},
    ]},
    {'name':'remove-token','description':'Remove a token from THIS server\'s private stock by index','type':1,'options':[{'name':'index','description':'1-based index (see /stock)','type':4,'required':True}]},
    {'name':'export-stock','description':'[Admin] Download this server\'s stock as a JSON file','type':1,'options':[],'default_member_permissions':ADMIN_PERM},
    {'name':'wipe-stock','description':'[Admin] Delete ALL tokens in this server\'s stock','type':1,'options':[{'name':'confirm','description':'Type WIPE to confirm','type':3,'required':True}],'default_member_permissions':ADMIN_PERM},
    {'name':'donation-panel','description':'[Admin] Post a public donation panel with 3 buttons','type':1,'options':[{'name':'channel','description':'Channel to post in (defaults to current)','type':7,'required':False}],'default_member_permissions':ADMIN_PERM},
    {'name':'server-users','description':'[Admin] List users of this bot in this server + invite','type':1,'options':[],'default_member_permissions':ADMIN_PERM},
    {'name':'server-stats','description':'[Admin] List every server the bot is in, its users, and invite/add links','type':1,'options':[],'default_member_permissions':ADMIN_PERM},
    {'name':'gen','description':'Post the public token panel to a channel','type':1,'options':[{'name':'channel','description':'Channel to post in (defaults to current)','type':7,'required':False}],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-link','description':'[Admin] Post a PUBLIC links panel (invite, bot add, website)','type':1,'options':[{'name':'channel','description':'Channel to post in (defaults to current)','type':7,'required':False}],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-refresh','description':'[Admin] Force-rotate owner main stock','type':1,'options':[],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-stock','description':'[Admin] Show owner main stock stats','type':1,'options':[],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-broadcast','description':'[Admin] Broadcast to subscribers','type':1,'options':[],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-post','description':'[Admin] Post token to channel','type':1,'options':[{'name':'channel','description':'Channel','type':7,'required':True}],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-panel','description':'[Admin] Post gen panel (alias of /gen)','type':1,'options':[{'name':'channel','description':'Channel','type':7,'required':False}],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-register','description':'[Admin] Re-register slash commands','type':1,'options':[],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-gen-user','description':'[Admin] Rotate + DM user','type':1,'options':[{'name':'user','description':'User','type':6,'required':True}],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-antilink','description':'[Admin] Toggle anti-link','type':1,'options':[{'name':'mode','description':'on or off','type':3,'required':True,'choices':[{'name':'on','value':'on'},{'name':'off','value':'off'}]}],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-account','description':'[Admin] Account health','type':1,'options':[{'name':'token','description':'JWT','type':3,'required':True}],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-verify','description':'[Admin] Deep-verify JWT','type':1,'options':[{'name':'token','description':'JWT','type':3,'required':True}],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-purge','description':'[Admin] Purge bad tokens (owner main stock)','type':1,'options':[],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-sweep','description':'[Admin] Re-check every owner main-stock token','type':1,'options':[],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-guild-sweep','description':'[Admin] Force-refresh every guild private stock now','type':1,'options':[],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-reload','description':'[Admin] Reload commands + URL','type':1,'options':[],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-webhook','description':'[Admin] Test alert webhook','type':1,'options':[{'name':'message','description':'Message','type':3,'required':False}],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-export','description':'[Admin] Export owner main stock to channel','type':1,'options':[{'name':'channel','description':'Channel','type':7,'required':True}],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-reset-user','description':'[Admin] Reset a user game state','type':1,'options':[{'name':'user','description':'Discord user','type':6,'required':True},{'name':'mode','description':'Reset mode','type':3,'required':False,'choices':[{'name':'full','value':'full'},{'name':'credits','value':'credits'},{'name':'upgrades','value':'upgrades'},{'name':'prestige','value':'prestige'}]}],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-reset-all','description':'[Admin] Reset ALL games','type':1,'options':[{'name':'mode','description':'Reset mode','type':3,'required':False,'choices':[{'name':'full','value':'full'},{'name':'credits','value':'credits'},{'name':'upgrades','value':'upgrades'},{'name':'prestige','value':'prestige'}]}],'default_member_permissions':ADMIN_PERM},
    {'name':'admin-debug-session','description':'[Admin] Show SECRET_KEY source + session health','type':1,'options':[],'default_member_permissions':ADMIN_PERM},
    {'name':'remove-bot','description':'[BOT OWNER] Make the bot leave a server by guild ID','type':1,'options':[{'name':'guild_id','description':'Guild ID to leave','type':3,'required':True}]},
]

PUBLIC_COMMANDS={'link','token','status','validate','check','session','account','music','weather','leaderboard','roll','token-info','whoami','stats','nextrefresh','about','myinfo','history','unlink','help','ping','invite','server-info','avatar','token-stats','my-contributions','donations','add-token','bulk-add-token','remove-token'}
_ADMIN_EXTRA={'refresh','download','gen','set-admin-role','server-users','server-stats','admin-link','export-stock','wipe-stock','donation-panel','stock','remove-link'}
ADMIN_COMMANDS={c['name'] for c in SLASH_COMMANDS if c['name'].startswith('admin-') or c['name'] in _ADMIN_EXTRA}
ADMIN_ONLY_IN_PUBLIC=set(ADMIN_COMMANDS)
SYNC_COMMANDS={'ping','help','about','invite','nextrefresh','stock','token-stats','my-contributions','donations','gen','admin-link','admin-panel','wipe-stock','donation-panel','remove-link','admin-debug-session'}

for _c in SLASH_COMMANDS:
    _is_admin_cmd = _c['name'].startswith('admin-') or _c['name'] in _ADMIN_EXTRA
    _c.setdefault('contexts',[0,1,2])
    if _c['name']=='remove-bot':
        _c['integration_types']=[0]
        _c['default_member_permissions']=ADMIN_PERM
    elif _is_admin_cmd:
        _c['integration_types']=[0]
        _c.setdefault('default_member_permissions',ADMIN_PERM)
    else:
        _c['integration_types']=[0,1]

def discord_register_commands():
    if not commands_enabled():return False,'missing config'
    try:
        r=requests.put(f'{DISCORD_API}/applications/{DISCORD_APP_ID}/commands',json=SLASH_COMMANDS,headers={'Authorization':f'Bot {DISCORD_BOT_TOKEN}','Content-Type':'application/json'},timeout=15)
        if r.status_code in (200,201):log(f'Registered {len(SLASH_COMMANDS)} slash commands','ok');return True,None
        return False,f'HTTP {r.status_code}: {r.text[:160]}'
    except Exception as e:return False,str(e)
def discord_set_interactions_url(url):
    if not commands_enabled():return False,'missing config'
    try:
        r=requests.patch(f'{DISCORD_API}/applications/@me',json={'interactions_endpoint_url':url},headers={'Authorization':f'Bot {DISCORD_BOT_TOKEN}','Content-Type':'application/json'},timeout=15)
        if r.status_code==200:return True,None
        return False,f'HTTP {r.status_code}: {r.text[:160]}'
    except Exception as e:return False,str(e)
def discord_get_interactions_url():
    if not commands_enabled():return None
    try:
        r=requests.get(f'{DISCORD_API}/applications/@me',headers={'Authorization':f'Bot {DISCORD_BOT_TOKEN}'},timeout=10)
        if r.status_code==200:return r.json().get('interactions_endpoint_url')
    except:pass
    return None
def verify_discord_signature(body,sig,timestamp):
    if not interactions_enabled():return False
    try:
        vk=VerifyKey(bytes.fromhex(DISCORD_PUBLIC_KEY))
        vk.verify(timestamp.encode()+body,bytes.fromhex(sig));return True
    except BadSignatureError:return False
    except:return False

def _user_is_admin(interaction):
    member=interaction.get('member') or {}
    guild_id=interaction.get('guild_id')
    roles=[str(r) for r in (member.get('roles') or [])]
    if guild_id:
        cfg_role=get_guild_config(guild_id).get('admin_role_id')
        if cfg_role:
            return str(cfg_role) in roles
    if DISCORD_ADMIN_ROLE_ID and str(DISCORD_ADMIN_ROLE_ID) in roles:
        return True
    perms=member.get('permissions')
    if perms is not None:
        try:
            if int(perms)&0x8:return True
        except:pass
    return False

def _user_can_manage_guild(interaction):
    member=interaction.get('member') or {}
    perms=member.get('permissions')
    if perms is not None:
        try:
            p=int(perms)
            if p&0x8 or p&0x20:return True
        except:pass
    return False

def _is_bot_owner(interaction):
    u=(interaction.get('member') or {}).get('user') or interaction.get('user') or {}
    did=str(u.get('id') or '')
    return bool(did) and did==str(BOT_OWNER_ID)

def _reply(content=None,embed=None,components=None,ephemeral=True):
    return{'content':content,'embed':embed,'components':components,'ephemeral':ephemeral}

def _token_embed(bearer,refresh,ttl,username=None,source=None):
    fields=[{'name':'Bearer','value':f'```\n{bearer}\n```','inline':False},{'name':'Refresh','value':f'```\n{refresh}\n```','inline':False},{'name':'TTL','value':f'`{ttl}`','inline':True},{'name':'For','value':f'`{username or "you"}`','inline':True}]
    if source:fields.append({'name':'Source','value':f'`{source}`','inline':True})
    return{'title':f'{BRAND} · Fresh Token','description':f'**Expires in** `{ttl}`','color':0x3b9eff,'fields':fields,'footer':{'text':f'{BRAND} · only you can see this'},'timestamp':time.strftime('%Y-%m-%dT%H:%M:%S.000Z',time.gmtime())}

def _panel_components():
    return[
        {'type':1,'components':[{'type':2,'style':1,'label':'Get Token','custom_id':'panel_refresh'},{'type':2,'style':2,'label':'Validate','custom_id':'panel_validate'},{'type':2,'style':3,'label':'Health','custom_id':'panel_health'}]},
        {'type':1,'components':[{'type':2,'style':3,'label':'Get in DMs','custom_id':'panel_dm'},{'type':2,'style':4,'label':'Download','custom_id':'panel_download'},{'type':2,'style':5,'label':'Website','url':(SELF_URL.rstrip('/') if SELF_URL else 'https://discord.com')}]}
    ]

def _panel_embed():
    return{'title':f'{BRAND} · Token Panel','description':'Press a button below. Responses are **private** — only you see them.','color':0x3b9eff,'fields':[{'name':'🔑 Get Token','value':'Reveal the current active token','inline':True},{'name':'✅ Validate','value':'Deep validate the active session','inline':True},{'name':'🩺 Health','value':'Ban / brick / expiry status','inline':True},{'name':'💾 Get in DMs','value':'Bot DMs you the token','inline':True},{'name':'📦 Download','value':'`grim.Token.json` in your DMs','inline':True},{'name':'🌐 Website','value':'Open the EC.LOL site','inline':True}],'footer':{'text':f'{BRAND} · link first with /link'},'timestamp':time.strftime('%Y-%m-%dT%H:%M:%S.000Z',time.gmtime())}

def _gen_embed():
    return{
        'title':f'{BRAND} · Token Generator',
        'description':'Click a button below to receive a token from **this server\'s** stock.\nResponses are **ephemeral** — only you can see them.',
        'color':0x3b9eff,
        'fields':[
            {'name':'🔑 Get Token','value':'Reveal this server\'s active token privately','inline':True},
            {'name':'💾 Download','value':'Get `grim.Token.json` in your DMs','inline':True},
            {'name':'🩺 Health','value':'Ban / brick / expiry status','inline':True},
            {'name':'✅ Validate','value':'Deep-validate the session','inline':True},
        ],
        'footer':{'text':f'{BRAND} · run /link first · tokens come from THIS server\'s stock only'},
        'timestamp':time.strftime('%Y-%m-%dT%H:%M:%S.000Z',time.gmtime())
    }
def _gen_components():
    return _panel_components()

def _links_embed():
    fields=[]
    if DISCORD_INVITE_URL:
        fields.append({'name':'💬 Discord Server','value':f'**[Join here]({DISCORD_INVITE_URL})**','inline':True})
    bu=bot_invite_url()
    if bu:
        fields.append({'name':'➕ Add Bot to Your Server','value':f'**[Invite EC.LOL]({bu})**','inline':True})
    ui=user_install_url()
    if ui:
        fields.append({'name':'📱 Install as User App','value':f'**[Install]({ui})**','inline':True})
    if SELF_URL:
        site=SELF_URL.rstrip('/')
        fields.append({'name':'🌐 Website','value':f'**[{site}]({site})**','inline':True})
        fields.append({'name':'🧰 Tools','value':f'**[{site}/tools]({site}/tools)**','inline':True})
        fields.append({'name':'📋 Manual','value':f'**[{site}/manual]({site}/manual)**','inline':True})
    if not fields:
        fields.append({'name':'Links','value':'*No links configured.*','inline':False})
    return{'title':f'{BRAND} · Links','description':'All the important links in one place. Click any of them below.','color':0x3b9eff,'fields':fields,'footer':{'text':f'{BRAND} · everyone can see this panel'},'timestamp':time.strftime('%Y-%m-%dT%H:%M:%S.000Z',time.gmtime())}

def _links_components():
    row=[]
    if DISCORD_INVITE_URL:row.append({'type':2,'style':5,'label':'Discord','url':DISCORD_INVITE_URL})
    bu=bot_invite_url()
    if bu:row.append({'type':2,'style':5,'label':'Add Bot','url':bu})
    ui=user_install_url()
    if ui:row.append({'type':2,'style':5,'label':'Install App','url':ui})
    if SELF_URL:row.append({'type':2,'style':5,'label':'Website','url':SELF_URL.rstrip('/')})
    if not row:return None
    return [{'type':1,'components':row[:5]}]

# ---------- DONATION PANEL ----------
def _donation_embed():
    return {
        'title': f'{BRAND} · Donation Panel',
        'description': (
            '**Help keep this server\'s stock fresh!**\n\n'
            'Donate your AC token here. It will be shared **privately within this server only** — '
            'other servers never see it. Every donation is validated against Nakama first.\n\n'
            '> ❌ *Banned, bricked, fake, or expired tokens are automatically rejected.*'
        ),
        'color': 0xffd700,
        'fields': [
            {'name': '🎁 Donate Token', 'value': 'Opens a form to paste your bearer + refresh', 'inline': True},
            {'name': '📊 Donation Stats', 'value': 'See how many tokens this server has received', 'inline': True},
            {'name': '📜 My Donations', 'value': 'See exactly what you\'ve contributed', 'inline': True},
        ],
        'footer': {'text': f'{BRAND} · donations stay private to THIS server'},
        'timestamp': time.strftime('%Y-%m-%dT%H:%M:%S.000Z', time.gmtime()),
    }

def _donation_components():
    return [{
        'type': 1,
        'components': [
            {'type': 2, 'style': 1, 'label': '🎁 Donate Token', 'custom_id': 'donate_token', 'emoji': {'name': '🎁'}},
            {'type': 2, 'style': 2, 'label': 'Donation Stats', 'custom_id': 'donation_stats', 'emoji': {'name': '📊'}},
            {'type': 2, 'style': 2, 'label': 'My Donations', 'custom_id': 'my_donations', 'emoji': {'name': '📜'}},
        ]
    }]

def _donation_modal():
    return {
        'type': 9,
        'data': {
            'custom_id': 'donate_modal_v1',
            'title': f'Donate to {BRAND}',
            'components': [
                {'type': 1, 'components': [
                    {'type': 4, 'custom_id': 'bearer_input', 'label': 'Bearer Token', 'style': 2, 'required': True, 'max_length': 4000, 'placeholder': 'Paste your bearer (starts with eyJ...)'}
                ]},
                {'type': 1, 'components': [
                    {'type': 4, 'custom_id': 'refresh_input', 'label': 'Refresh Token', 'style': 2, 'required': True, 'max_length': 4000, 'placeholder': 'Paste your refresh token'}
                ]},
            ]
        }
    }

def _cmd_donation_panel(i):
    if not _user_is_admin(i):return _reply('Admin only.',ephemeral=True)
    ch=None
    for o in i.get('data',{}).get('options',[]) or []:
        if o.get('name')=='channel':ch=str(o.get('value') or '')
    ch=ch or i.get('channel_id') or ''
    if not ch:return _reply('Could not determine channel.',ephemeral=True)
    ok,e=discord_send_channel(ch,embed=_donation_embed(),components=_donation_components())
    return _reply(f'✅ Donation panel posted in <#{ch}> (visible to everyone)' if ok else f'Fail: `{e}`',ephemeral=True)

def _handle_donation_modal(data):
    cid=(data.get('data') or {}).get('custom_id','')
    if cid!='donate_modal_v1':
        return _reply('Unknown modal.',ephemeral=True)
    bearer=None;refresh=None
    for row in (data.get('data') or {}).get('components',[]) or []:
        for comp in row.get('components',[]) or []:
            if comp.get('custom_id')=='bearer_input':bearer=str(comp.get('value') or '').strip()
            elif comp.get('custom_id')=='refresh_input':refresh=str(comp.get('value') or '').strip()
    if not bearer or not refresh:
        return _reply(embed={'title':'❌ Both fields required','description':'Paste both bearer and refresh.','color':0xef4444},ephemeral=True)
    if bearer.startswith('{') or bearer.startswith('['):
        pb,pr,_=parse_token_input(bearer)
        if pb and pr:bearer=pb;refresh=pr
    v=validate_token(bearer,strict=True)
    if not v['valid']:
        return _reply(embed={'title':'❌ Donation rejected','description':f'`{v.get("code")}` · {v.get("error")}','color':0xef4444},ephemeral=True)
    live=verify_token_live(bearer,use_cache=False,refresh=refresh)
    if live.get('banned'):
        return _reply(embed={'title':'❌ Donation rejected · BANNED','description':'This token\'s account is banned. Not added.','color':0xef4444},ephemeral=True)
    if live.get('bricked'):
        return _reply(embed={'title':'❌ Donation rejected · BRICKED','description':'This session is revoked. Not added.','color':0xef4444},ephemeral=True)
    if live.get('expired'):
        return _reply(embed={'title':'❌ Donation rejected · EXPIRED','description':'This token is expired. Not added.','color':0xef4444},ephemeral=True)
    if not live.get('real'):
        return _reply(embed={'title':'❌ Donation rejected · FAKE','description':'Nakama rejected this token. Not added.','color':0xef4444},ephemeral=True)
    guild_id=data.get('guild_id')
    if not guild_id:
        return _reply(embed={'title':'Server only','description':'Donations only work inside a server.','color':0xef4444},ephemeral=True)
    u=(data.get('member') or {}).get('user') or data.get('user') or {}
    did=str(u.get('id') or '')
    uname=u.get('username') or '?'
    label=f'{uname} donation'
    if _is_owner_guild(guild_id):
        s=load_stock()
        if any(t.get('bearer')==bearer for t in s):
            return _reply(embed={'title':'🤝 Already donated','description':'This token is already in the owner main stock.','color':0xfbbf24},ephemeral=True)
        entry={'id':secrets.token_hex(16),'label':label,'bearer':bearer,'refresh':refresh,'addedAt':int(time.time()),'active':len(s)==0,'donated':True}
        if did:entry['added_by']=did
        s.append(entry);save_stock(s)
    else:
        ok,entry=_add_to_guild_stock(guild_id,bearer,refresh,label,added_by=did,donated=True)
        if ok and entry is None:
            return _reply(embed={'title':'🤝 Already donated','description':'This token is already in this server\'s stock.','color':0xfbbf24},ephemeral=True)
    bump_stat('tokens_added');bump_stat('donations')
    log(f'Donation accepted · {uname} ({did}) · guild={guild_id} · TTL {v.get("ttl")}','ok')
    return _reply(embed={
        'title':'✅ Donation Accepted!',
        'description':f'Thanks, **{uname}**! Your token was added to this server\'s private stock.',
        'color':0x22c55e,
        'fields':[
            {'name':'TTL','value':f'`{v["ttl"]}`','inline':True},
            {'name':'Auto-refresh','value':f'every `{BG_INTERVAL}s`','inline':True},
            {'name':'Note','value':'Only THIS server can use this token. Other servers never see it.','inline':False},
        ],
        'footer':{'text':f'{BRAND} · thank you for supporting this server'},
        'timestamp':time.strftime('%Y-%m-%dT%H:%M:%S.000Z',time.gmtime()),
    },ephemeral=True)

def _donate_stats(i):
    guild_id=i.get('guild_id')
    if not guild_id:
        return _reply('Use this inside a server.',ephemeral=True)
    stock=_stock_for_caller(guild_id)[0]
    donated=[t for t in stock if t.get('donated')]
    unique=set(str(t.get('added_by') or '') for t in donated if t.get('added_by'))
    unique.discard('')
    valid=banned=bricked=fake=0
    for t in donated:
        if t.get('_banned'):banned+=1
        elif t.get('_bricked'):bricked+=1
        elif t.get('_fake'):fake+=1
        elif validate_token(t.get('bearer',''),strict=True)['valid']:valid+=1
    return _reply(embed={
        'title':f'{BRAND} · Donation Stats',
        'description':'Donations made to **this server\'s private stock**.',
        'color':0xffd700,
        'fields':[
            {'name':'Total donations','value':f'`{len(donated)}`','inline':True},
            {'name':'Unique donors','value':f'`{len(unique)}`','inline':True},
            {'name':'Now valid','value':f'`{valid}`','inline':True},
            {'name':'Banned','value':f'`{banned}`','inline':True},
            {'name':'Bricked','value':f'`{bricked}`','inline':True},
            {'name':'Fake','value':f'`{fake}`','inline':True},
        ],
        'footer':{'text':f'{BRAND} · donations stay private to this server'},
    },ephemeral=True)

def _donate_mine(i):
    guild_id=i.get('guild_id')
    if not guild_id:
        return _reply('Use this inside a server.',ephemeral=True)
    u=(i.get('member') or {}).get('user') or i.get('user') or {}
    did=str(u.get('id') or '')
    if not did:return _reply('Could not read your ID.',ephemeral=True)
    stock=_stock_for_caller(guild_id)[0]
    mine=[t for t in stock if str(t.get('added_by') or '')==did]
    donations=[t for t in mine if t.get('donated')]
    if not mine:
        return _reply(embed={
            'title':'No donations yet',
            'description':'You haven\'t donated any tokens to this server.\nClick **🎁 Donate Token** on the panel to donate one!',
            'color':0xfbbf24,
        },ephemeral=True)
    lines=[]
    for idx,t in enumerate(donations[:15],1):
        status='OK'
        if t.get('_banned'):status='BANNED'
        elif t.get('_bricked'):status='BRICKED'
        elif t.get('_fake'):status='FAKE'
        active=' ⭐' if t.get('active') else ''
        lines.append(f'`{idx}.` `{(t.get("label") or "?")[:20]}` · {status}{active}')
    total_donations=len(donations)
    return _reply(embed={
        'title':f'{BRAND} · Your Donations',
        'description':f'You donated **{total_donations}** token(s) to this server. Thank you!',
        'color':0x22c55e,
        'fields':[{'name':'Your donated tokens','value':'\n'.join(lines) if lines else '*(none yet)*','inline':False}],
        'footer':{'text':f'{BRAND} · use the donation panel to donate more'},
    },ephemeral=True)

def _requires_link_reply():
    url=SELF_URL.rstrip('/')+'/auth/discord/start' if SELF_URL else ''
    msg='## Account not linked\nYou need to link first.\n\n'
    if url:msg+=f'**[Click here to link]({url})**'
    return _reply(msg,ephemeral=True)

# ---------- per-guild link requirement ----------
def _link_required_in_guild(guild_id):
    if not guild_id:return True
    cfg=get_guild_config(guild_id)
    return bool(cfg.get('link_required',True))

def _needs_link(i):
    gid=i.get('guild_id')
    if gid and not _link_required_in_guild(gid):
        return False
    u=(i.get('member') or {}).get('user') or i.get('user') or {}
    did=str(u.get('id') or '')
    return not is_linked(did)

def _log_history(did,action,detail=None):_user_history.append({'t':int(time.time()),'did':str(did),'action':action,'detail':detail})

# ---------- Token source resolver ----------
def _resolve_source_for_caller(guild_id):
    if guild_id:
        if _is_owner_guild(guild_id):
            return 'owner', str(guild_id), None
        return 'guild', str(guild_id), None
    return 'owner', None, None

def _rotate_for_caller(guild_id):
    kind, sid, err = _resolve_source_for_caller(guild_id)
    if kind=='owner':
        t,bc,rc,e=_rotate_active(force=True)
        return t,bc,rc,e,'owner main stock'
    if kind=='guild':
        stock=_guild_stock(sid)
        if not stock:
            return None, False, False, 'no tokens in this server\'s stock', 'guild'
        t,bc,rc,e=_rotate_guild(sid)
        return t,bc,rc,e,f'guild {sid}'
    return None, False, False, 'no source', 'none'

def _active_for_caller(guild_id):
    kind, sid, _ = _resolve_source_for_caller(guild_id)
    if kind=='owner':stock=load_stock()
    elif kind=='guild':stock=_guild_stock(sid)
    else:stock=[]
    act=None
    for t in sorted(stock or [],key=lambda x:(0 if x.get('active') else 1,x.get('addedAt',0))):
        if t.get('bearer') and t.get('refresh'):act=t;break
    return act, kind

def _stock_for_caller(guild_id):
    kind, sid, _ = _resolve_source_for_caller(guild_id)
    if kind=='owner': return load_stock(), kind
    if kind=='guild': return _guild_stock(sid), kind
    return [], kind

# ---------- Command handlers ----------
def _cmd_link(i):
    u=i.get('member',{}).get('user') or i.get('user') or {};did=str(u.get('id') or '')
    if not oauth_enabled():return _reply('OAuth not configured.',ephemeral=True)
    if is_linked(did):return _reply('Already linked!',ephemeral=True)
    url=SELF_URL.rstrip('/')+'/auth/discord/start' if SELF_URL else ''
    if not url:return _reply('Server misconfigured.',ephemeral=True)
    return _reply(embed={'title':f'Link to {BRAND}','description':'Click the button.','color':0x5865F2},components=[{'type':1,'components':[{'type':2,'style':5,'label':'Link Account','url':url}]}],ephemeral=True)

def _cmd_refresh(i):
    u=i.get('member',{}).get('user') or i.get('user') or {};did=str(u.get('id') or '')
    if _needs_link(i):return _requires_link_reply()
    gid=i.get('guild_id')
    t,bc,rc,err,src=_rotate_for_caller(gid)
    if not t:return _reply(f'No tokens: `{err}`',ephemeral=True)
    v=validate_token(t['bearer'],strict=True)
    if not v['valid']:return _reply(f'Invalid: `{v["error"]}`',ephemeral=True)
    ok,e=discord_send_dm(did,'Your fresh token:',embed=_token_embed(t['bearer'],t['refresh'],v['ttl'],u.get('username'),src),components=_panel_components())
    _log_history(did,'refresh',v['ttl'])
    return _reply(f'Sent · TTL `{v["ttl"]}` · source `{src}`' if ok else f'DM fail: `{e}`',ephemeral=True)

def _cmd_status(i):
    u=i.get('member',{}).get('user') or i.get('user') or {};did=str(u.get('id') or '')
    if _needs_link(i):return _requires_link_reply()
    gid=i.get('guild_id')
    stock,kind=_stock_for_caller(gid)
    act=None
    for t in sorted(stock or [],key=lambda x:(0 if x.get('active') else 1,x.get('addedAt',0))):
        if t.get('bearer') and t.get('refresh'):act=t;break
    api_ok,lat,api_err=check_nakama_reachable();fields=[]
    src_label={'owner':'home-guild (main stock)','guild':'this server'}.get(kind,kind)
    fields.append({'name':'Source','value':f'`{src_label}`','inline':True})
    if act:
        v=validate_token(act['bearer'],strict=True)
        fields.append({'name':'Token','value':('Valid' if v['valid'] else f'`{v["error"]}`'),'inline':True})
        fields.append({'name':'TTL','value':f'`{v.get("ttl") or "none"}`','inline':True})
    else:fields.append({'name':'Token','value':'none in this source','inline':True})
    fields.append({'name':'API','value':f'`{lat}ms`' if api_ok else f'`{api_err or "down"}`','inline':True})
    fields.append({'name':'Source size','value':f'`{len(stock or [])}`','inline':True})
    return _reply(embed={'title':f'{BRAND} · Status','color':0x22c55e if api_ok else 0xef4444,'fields':fields},ephemeral=True)

def _cmd_validate(i):
    u=i.get('member',{}).get('user') or i.get('user') or {};did=str(u.get('id') or '')
    if _needs_link(i):return _requires_link_reply()
    gid=i.get('guild_id')
    act,kind=_active_for_caller(gid)
    if not act:return _reply('No active token in this source.',ephemeral=True)
    v=validate_token_deep(act['bearer'],use_cache=True,refresh=act.get('refresh'))
    fields=[{'name':'Deep','value':('REAL' if v.get('verified') else f'`{v.get("code")}`'),'inline':True},{'name':'TTL','value':f'`{v.get("ttl") or "none"}`','inline':True},{'name':'Live','value':f'`{v.get("live_status") or "none"}`','inline':True}]
    color=0x22c55e if v.get('verified') else (0xfbbf24 if v.get('rotated') else 0xef4444)
    return _reply(embed={'title':'Deep Validation','color':color,'fields':fields},ephemeral=True)

def _cmd_check(i):
    token=None
    for o in i.get('data',{}).get('options',[]) or []:
        if o.get('name')=='token':token=str(o.get('value') or '').strip()
    if not token:return _reply('No token.',ephemeral=True)
    v=validate_token_deep(token,use_cache=False);p=decode_jwt(token) or {}
    result='REAL & VALID'
    if v.get('banned'):result='BANNED'
    elif v.get('bricked'):result='BRICKED'
    elif v.get('rotated'):result='ROTATED'
    elif not v.get('verified'):result=f'INVALID: {v.get("error")}'
    fields=[{'name':'Result','value':result,'inline':False},{'name':'Code','value':f'`{v.get("code")}`','inline':True},{'name':'TTL','value':f'`{v.get("ttl") or "none"}`','inline':True}]
    if p.get('uid'):fields.append({'name':'UID','value':f'`{p["uid"]}`','inline':True})
    color=0x22c55e if v.get('verified') else (0xfbbf24 if v.get('rotated') else 0xef4444)
    return _reply(embed={'title':'Token Check','color':color,'fields':fields},ephemeral=True)

def _cmd_session(i):
    token=None
    for o in i.get('data',{}).get('options',[]) or []:
        if o.get('name')=='token':token=str(o.get('value') or '').strip()
    if not token:return _reply('No token.',ephemeral=True)
    info=extract_session_info(token)
    fields=[{'name':'UID','value':f'`{info.get("uid") or "-"}`','inline':True},{'name':'Username','value':f'`{info.get("usn") or "-"}`','inline':True},{'name':'Device','value':f'`{info.get("device_id") or "-"}`','inline':False},{'name':'Client','value':f'`{info.get("client_ua") or "-"}`','inline':False},{'name':'Issued','value':f'`{info.get("iat_human") or "-"}`','inline':True},{'name':'Expires','value':f'`{info.get("exp_human") or "-"}`','inline':True}]
    return _reply(embed={'title':'Session Info','color':0x3b9eff,'fields':fields},ephemeral=True)

def _cmd_account(i):
    token=None
    for o in i.get('data',{}).get('options',[]) or []:
        if o.get('name')=='token':token=str(o.get('value') or '').strip()
    if not token:
        act,_=_active_for_caller(i.get('guild_id'))
        if not act:return _reply('No active token.',ephemeral=True)
        token=act['bearer']
    v=validate_token(token,strict=True);h=check_account_health(token,use_cache=False)
    fields=[{'name':'JWT','value':'valid' if v['valid'] else f'`{v["error"]}`','inline':True},{'name':'Reachable','value':'yes' if h.get('ok') else 'no','inline':True},{'name':'Banned','value':'YES' if h.get('banned') else 'no','inline':True},{'name':'Bricked','value':'YES' if h.get('bricked') else 'no','inline':True},{'name':'Expired','value':'YES' if h.get('expired') else 'no','inline':True}]
    bad=h.get('banned') or h.get('bricked') or h.get('expired') or not h.get('ok')
    return _reply(embed={'title':'Account Health','color':0xef4444 if bad else 0x22c55e,'fields':fields},ephemeral=True)

def _cmd_music(i):
    q=None
    for o in i.get('data',{}).get('options',[]) or []:
        if o.get('name')=='query':q=str(o.get('value') or '').strip()
    if not q:return _reply('Provide a query.',ephemeral=True)
    results=music_search(q,limit=5)
    if not results:return _reply(f'No results for `{q}`.',ephemeral=True)
    lines=[]
    for idx,r in enumerate(results,1):
        mins=r['duration_ms']//60000 if r['duration_ms'] else 0;secs=(r['duration_ms']//1000)%60 if r['duration_ms'] else 0
        lines.append(f"**{idx}.** [{r['title']}]({r['preview']}) - `{r['artist']}` - {mins}:{secs:02d}")
    url=(SELF_URL.rstrip('/')+'/tools') if SELF_URL else 'https://discord.com'
    return _reply(embed={'title':f'Results for "{q}"','description':'\n'.join(lines),'color':0x3b9eff},components=[{'type':1,'components':[{'type':2,'style':5,'label':'Open Player','url':url}]}],ephemeral=True)

def _cmd_weather(i):
    city=None
    for o in i.get('data',{}).get('options',[]) or []:
        if o.get('name')=='city':city=str(o.get('value') or '').strip()
    city=city or WEATHER_CITY
    try:
        r=requests.get(f'https://wttr.in/{city}?format=j1',timeout=8)
        if r.status_code!=200:return _reply('Weather unavailable.',ephemeral=True)
        d=r.json() or {};cur=(d.get('current_condition') or [{}])[0]
        area=(d.get('nearest_area') or [{}])[0];place=area.get('areaName',[{}])[0].get('value') or city
        fields=[{'name':'Temp','value':f'`{cur.get("temp_C","?")}C`','inline':True},{'name':'Cond','value':f'`{(cur.get("weatherDesc") or [{}])[0].get("value","?")}`','inline':True},{'name':'Humidity','value':f'`{cur.get("humidity","?")}%`','inline':True},{'name':'Wind','value':f'`{cur.get("windspeedKmph","?")} km/h`','inline':True}]
        return _reply(embed={'title':f'{place}','color':0x3b9eff,'fields':fields},ephemeral=True)
    except Exception as e:return _reply(f'Weather error: `{str(e)[:100]}`',ephemeral=True)

def _cmd_leaderboard(i):
    games=load_games()
    top=sorted(games.values(),key=lambda x:-float(x.get('total_earned',0) or 0))[:10]
    fields=[]
    if top:
        lines=[f'{idx+1}. `{g.get("username","?")}` - {_fmt_num(g.get("total_earned",0))}' for idx,g in enumerate(top)]
        fields.append({'name':'Top Earners','value':'\n'.join(lines),'inline':False})
    fields.append({'name':'Play','value':f'`{(SELF_URL.rstrip("/")+"/games") if SELF_URL else "/games"}`','inline':False})
    return _reply(embed={'title':f'{BRAND} · Token Clicker','color':0xfbbf24,'fields':fields},ephemeral=True)

def _cmd_roll(i):
    kind='dice'
    for o in i.get('data',{}).get('options',[]) or []:
        if o.get('name')=='kind':kind=str(o.get('value') or 'dice')
    if kind=='coin':return _reply(f'Coin: **{random.choice(["Heads","Tails"])}**',ephemeral=True)
    return _reply(f'Dice: **{random.randint(1,6)}**',ephemeral=True)

def _cmd_token(i):
    u=i.get('member',{}).get('user') or i.get('user') or {};did=str(u.get('id') or '')
    if _needs_link(i):return _requires_link_reply()
    gid=i.get('guild_id')
    t,bc,rc,err,src=_rotate_for_caller(gid)
    if not t:
        if gid and not _is_owner_guild(gid):
            return _reply(embed={'title':'No tokens in this server\'s stock','description':'Ask a server admin to run `/add-token` here.\n\nOr use the **donation panel** to donate one!','color':0xef4444},ephemeral=True)
        return _reply(f'No tokens: `{err}`',ephemeral=True)
    v=validate_token(t['bearer'],strict=True)
    if not v['valid']:return _reply(f'Invalid: `{v["error"]}`',ephemeral=True)
    _log_history(did,'token',src)
    return _reply(embed=_token_embed(t['bearer'],t['refresh'],v['ttl'],u.get('username'),src),components=_panel_components(),ephemeral=True)

def _cmd_token_info(i):
    u=i.get('member',{}).get('user') or i.get('user') or {};did=str(u.get('id') or '')
    if _needs_link(i):return _requires_link_reply()
    act,kind=_active_for_caller(i.get('guild_id'))
    if not act:return _reply('No active token in this source.',ephemeral=True)
    p=decode_jwt(act['bearer']) or {};v=validate_token(act['bearer'],strict=True)
    src_label={'owner':'home-guild (main stock)','guild':'this server'}.get(kind,kind)
    fields=[{'name':'Source','value':f'`{src_label}`','inline':True},{'name':'ID','value':f'`{(act.get("id") or "")[:8]}`','inline':True},{'name':'Label','value':f'`{act.get("label","?")}`','inline':True},{'name':'TTL','value':f'`{v.get("ttl") or "none"}`','inline':True}]
    if p.get('uid'):fields.append({'name':'UID','value':f'`{p["uid"]}`','inline':True})
    return _reply(embed={'title':'Token Info','color':0x3b9eff,'fields':fields},ephemeral=True)

def _cmd_download(i):
    u=i.get('member',{}).get('user') or i.get('user') or {};did=str(u.get('id') or '')
    if _needs_link(i):return _requires_link_reply()
    gid=i.get('guild_id')
    t,bc,rc,err,src=_rotate_for_caller(gid)
    if not t:return _reply(f'No tokens: `{err}`',ephemeral=True)
    v=validate_token(t['bearer'],strict=True)
    if not v['valid']:return _reply(f'Invalid: `{v["error"]}`',ephemeral=True)
    body=json.dumps({'token':t['bearer'],'refresh_token':t['refresh']},indent=2).encode()
    ok,e=discord_send_dm_file(did,f'{BRAND} · grim.Token.json ({src})',filename='grim.Token.json',file_bytes=body)
    _log_history(did,'download',src)
    return _reply('Sent grim.Token.json!' if ok else f'Send failed: `{e}`',ephemeral=True)

def _cmd_whoami(i):
    u=i.get('member',{}).get('user') or i.get('user') or {};did=str(u.get('id') or '');sub=get_sub(did)
    fields=[{'name':'Discord ID','value':f'`{did}`','inline':True},{'name':'Username','value':f'`{u.get("username","?")}`','inline':True},{'name':'Linked','value':'Yes' if sub else 'No','inline':True}]
    if sub:fields.append({'name':'Tokens received','value':f'`{sub.get("sent_count",0)}`','inline':True})
    if did==str(BOT_OWNER_ID):fields.append({'name':'Role','value':'`BOT OWNER`','inline':True})
    return _reply(embed={'title':'You','color':0x5865F2,'fields':fields},ephemeral=True)

def _cmd_stats(i):
    s=load_stock();valid=banned=bricked=fake=0
    for t in s:
        if t.get('_banned'):banned+=1
        elif t.get('_bricked'):bricked+=1
        elif t.get('_fake'):fake+=1
        elif validate_token(t.get('bearer',''),strict=True)['valid']:valid+=1
    api_ok,lat,api_err=check_nakama_reachable()
    gs=load_guilds()
    stocking=sum(1 for g in gs.values() if isinstance(g,dict) and g.get('stock'))
    st=load_stats()
    fields=[{'name':'Owner stock','value':f'`{len(s)}` · `{valid}` valid','inline':True},{'name':'Banned','value':f'`{banned}`','inline':True},{'name':'Bricked','value':f'`{bricked}`','inline':True},{'name':'Servers stocking','value':f'`{stocking}`','inline':True},{'name':'Donations','value':f'`{st.get("donations",0)}`','inline':True},{'name':'Subs','value':f'`{len(load_subs())}`','inline':True},{'name':'API','value':f'`{lat}ms`' if api_ok else 'down','inline':True}]
    return _reply(embed={'title':f'{BRAND} · Stats','color':0x22c55e,'fields':fields},ephemeral=True)

def _cmd_nextrefresh(i):
    nxt=max(0,_bg_state['next_run']-int(time.time()))
    last_g=_bg_state.get('guilds_last_ok')
    return _reply(embed={'title':'Next Refresh','description':f'Owner main stock: `{fmt_secs(nxt)}`\nGuild sweep: `{fmt_secs(nxt)}` (same tick)','color':0x3b9eff,'fields':[{'name':'Guilds rotated last cycle','value':f'`{_bg_state.get("guilds_rotated",0)}`','inline':True},{'name':'Guilds failed','value':f'`{_bg_state.get("guilds_failed",0)}`','inline':True},{'name':'Last guild sweep','value':f'<t:{last_g}:R>' if last_g else '`never`','inline':True}]},ephemeral=True)

def _cmd_about(i):return _reply(embed={'title':f'About {BRAND}','description':'All-in-one Animal Company token station.','color':0x3b9eff,'fields':[{'name':'Auto-refresh','value':f'Every `{BG_INTERVAL}s` — owner main stock AND every guild\'s private stock','inline':False},{'name':'Isolation','value':'One server stocking does NOT give tokens to other servers. Every guild has its own private stock.','inline':False},{'name':'Donations','value':'Use the donation panel to donate tokens — banned/bricked/fake/expired are auto-rejected.','inline':False}]},ephemeral=True)

def _cmd_myinfo(i):
    u=i.get('member',{}).get('user') or i.get('user') or {};did=str(u.get('id') or '')
    if _needs_link(i):return _requires_link_reply()
    sub=get_sub(did) or {};last=sub.get('last_sent') or 0;nxt=DM_COOLDOWN-(int(time.time())-last) if last else 0
    fields=[{'name':'Username','value':f'`{sub.get("username") or "?"}`','inline':True},{'name':'Received','value':f'`{sub.get("sent_count",0)}`','inline':True},{'name':'Next DM','value':f'`{fmt_secs(nxt)}`' if nxt>0 else '`ready`','inline':True}]
    return _reply(embed={'title':'My Info','color':0x3b9eff,'fields':fields},ephemeral=True)

def _cmd_history(i):
    u=i.get('member',{}).get('user') or i.get('user') or {};did=str(u.get('id') or '')
    if _needs_link(i):return _requires_link_reply()
    mine=[h for h in _user_history if h['did']==did][-10:]
    if not mine:return _reply('No history yet.',ephemeral=True)
    lines=[f'<t:{h["t"]}:t> - `{h["action"]}`' for h in reversed(mine)]
    return _reply(embed={'title':'Recent Activity','description':'\n'.join(lines),'color':0x3b9eff},ephemeral=True)

def _cmd_unlink(i):
    u=i.get('member',{}).get('user') or i.get('user') or {};did=str(u.get('id') or '')
    if not is_linked(did):return _reply('Not linked.',ephemeral=True)
    subs=[s for s in load_subs() if str(s.get('discord_id'))!=did];save_subs(subs)
    return _reply('Unlinked.',ephemeral=True)

def _cmd_help(i):
    is_admin=_user_is_admin(i);is_owner=_is_bot_owner(i)
    fields=[{'name':'Public','value':'`/link` `/token` `/status` `/validate` `/check` `/session` `/account` `/music` `/weather` `/leaderboard` `/roll` `/token-info` `/whoami` `/stats` `/nextrefresh` `/about` `/myinfo` `/history` `/unlink` `/help` `/ping` `/invite` `/server-info` `/avatar` `/token-stats` `/my-contributions` `/donations` `/add-token` `/bulk-add-token` `/remove-token`','inline':False}]
    if is_admin:fields.append({'name':'Admin','value':'`/gen` `/refresh` `/download` `/set-admin-role` `/remove-link` `/stock` `/server-users` `/server-stats` `/admin-link` `/export-stock` `/wipe-stock` `/donation-panel` `/admin-debug-session` `/admin-guild-sweep` `/admin-*`','inline':False})
    if is_owner:fields.append({'name':'Bot Owner','value':'`/remove-bot`','inline':False})
    return _reply(embed={'title':f'{BRAND} · Commands','color':0x3b9eff,'fields':fields},ephemeral=True)

def _cmd_ping(i):return _reply(f'Pong! `{int(time.time()*1000)%200}ms`',ephemeral=True)

def _cmd_invite(i):
    parts=[]
    if DISCORD_INVITE_URL:parts.append(f'**Server:** {DISCORD_INVITE_URL}')
    bu=bot_invite_url()
    if bu:parts.append(f'**Add the bot to your server:** [Click here]({bu})')
    if not parts:parts.append('Invites are not configured.')
    return _reply('\n'.join(parts),ephemeral=True)

def _cmd_server_info(i):
    if not dm_enabled(): return _reply('Server info not available.',ephemeral=True)
    guild_id=i.get('guild_id') or DISCORD_GUILD_ID
    try:
        r=requests.get(f'{DISCORD_API}/guilds/{guild_id}?with_counts=true',headers={'Authorization':f'Bot {DISCORD_BOT_TOKEN}'},timeout=10)
        if r.status_code==200:
            d=r.json()
            cfg=get_guild_config(guild_id)
            invite=cfg.get('invite') or _fetch_guild_invite(guild_id)
            users=cfg.get('users',{}) or {}
            gstock=cfg.get('stock',[]) or []
            donations=sum(1 for t in gstock if isinstance(t,dict) and t.get('donated'))
            link_req=cfg.get('link_required',True)
            fields=[{'name':'Name','value':d.get('name','Unknown'),'inline':True},{'name':'Members','value':str(d.get('approximate_member_count',0)),'inline':True},{'name':'Online','value':str(d.get('approximate_presence_count',0)),'inline':True},{'name':'Bot Users Here','value':f'`{len(users)}`','inline':True},{'name':'Stock','value':f'`{len(gstock)}` token(s)','inline':True},{'name':'Donations','value':f'`{donations}`','inline':True},{'name':'Link Requirement','value':('ON 🔒' if link_req else 'OFF 🔓'),'inline':True},{'name':'Invite','value':invite or '*(unavailable)*','inline':False}]
            return _reply(embed={'title':'Server Info','color':0x5865F2,'fields':fields},ephemeral=True)
    except:pass
    return _reply('Failed to fetch server info.',ephemeral=True)

def _cmd_avatar(i):
    uid = None
    for o in i.get('data',{}).get('options',[]) or []:
        if o.get('name')=='user': uid = str(o.get('value') or '').strip()
    if not uid:
        u = i.get('member',{}).get('user') or i.get('user') or {}
        uid = str(u.get('id') or '')
    if not uid: return _reply('User not found.', ephemeral=True)
    try:
        r = requests.get(f'{DISCORD_API}/users/{uid}', headers={'Authorization': f'Bot {DISCORD_BOT_TOKEN}'}, timeout=10)
        if r.status_code == 200:
            d = r.json()
            avatar = d.get('avatar')
            if avatar:
                url = f"https://cdn.discordapp.com/avatars/{uid}/{avatar}.png?size=256"
                return _reply(embed={'title': f"{d.get('username')}'s Avatar", 'image': {'url': url}, 'color': 0x5865F2}, ephemeral=True)
            return _reply(f"{d.get('username')} has no avatar set.", ephemeral=True)
    except: pass
    return _reply('Failed to fetch avatar.', ephemeral=True)

def _cmd_gen(i):
    if not _user_is_admin(i):return _reply('Admin only.',ephemeral=True)
    ch=None
    for o in i.get('data',{}).get('options',[]) or []:
        if o.get('name')=='channel':ch=str(o.get('value') or '')
    ch=ch or i.get('channel_id') or ''
    if not ch:return _reply('Could not determine channel.',ephemeral=True)
    ok,e=discord_send_channel(ch,embed=_gen_embed(),components=_gen_components())
    return _reply(f'✅ Public gen panel posted in <#{ch}>' if ok else f'Fail: `{e}`',ephemeral=True)

def _cmd_admin_link(i):
    if not _user_is_admin(i):return _reply('Admin only.',ephemeral=True)
    ch=None
    for o in i.get('data',{}).get('options',[]) or []:
        if o.get('name')=='channel':ch=str(o.get('value') or '')
    ch=ch or i.get('channel_id') or ''
    if not ch:return _reply('Could not determine channel.',ephemeral=True)
    ok,e=discord_send_channel(ch,embed=_links_embed(),components=_links_components())
    return _reply(f'✅ Public links panel posted in <#{ch}> (visible to everyone)' if ok else f'Fail: `{e}`',ephemeral=True)

def _cmd_set_admin_role(i):
    guild_id=i.get('guild_id')
    if not guild_id:return _reply('This command only works inside a server.',ephemeral=True)
    if not _user_can_manage_guild(i):return _reply('You need **Manage Server** permission to change this.',ephemeral=True)
    role_id=None
    for o in i.get('data',{}).get('options',[]) or []:
        if o.get('name')=='role':role_id=str(o.get('value') or '')
    if not role_id:return _reply('No role provided.',ephemeral=True)
    u=i.get('member',{}).get('user') or i.get('user') or {}
    set_guild_config(guild_id,admin_role_id=role_id,admin_role_set_by=str(u.get('id') or ''),admin_role_set_at=int(time.time()))
    return _reply(embed={'title':'✅ Admin role configured','description':f'Only members with <@&{role_id}> can use **admin commands** in this server.\n\nGlobal home-guild admin and Server Administrator still apply.','color':0x22c55e},ephemeral=True)

def _cmd_remove_link(i):
    if not _user_is_admin(i):return _reply('Admin only.',ephemeral=True)
    guild_id=i.get('guild_id')
    if not guild_id:return _reply('This command only works inside a server.',ephemeral=True)
    state='disable'
    for o in i.get('data',{}).get('options',[]) or []:
        if o.get('name')=='state':state=str(o.get('value') or 'disable').lower()
    u=i.get('member',{}).get('user') or i.get('user') or {}
    uname=u.get('username') or '?'
    if state=='enable':
        set_guild_config(guild_id,link_required=True,link_required_set_by=str(u.get('id') or ''),link_required_set_at=int(time.time()))
        log(f'[{guild_id}] Link requirement ENABLED by {uname}','ok')
        return _reply(embed={
            'title':'🔒 Link requirement ENABLED',
            'description':'Users in **THIS server** must now `/link` before using link-gated commands.\n\nOther servers are unaffected.',
            'color':0xef4444,
        },ephemeral=True)
    set_guild_config(guild_id,link_required=False,link_required_set_by=str(u.get('id') or ''),link_required_set_at=int(time.time()))
    log(f'[{guild_id}] Link requirement REMOVED by {uname}','ok')
    return _reply(embed={
        'title':'🔓 Link requirement removed',
        'description':'Users in **THIS server** can now use link-gated commands **without** linking.\n\nOther servers are unaffected.',
        'color':0x22c55e,
        'fields':[
            {'name':'Guild','value':f'`{guild_id}`','inline':True},
            {'name':'Scope','value':'This server only','inline':True},
        ],
    },ephemeral=True)

def _cmd_stock(i):
    if not _user_is_admin(i):return _reply('Admin only.',ephemeral=True)
    guild_id=i.get('guild_id')
    if not guild_id:return _reply('Use this inside a server — it shows that server\'s private stock.',ephemeral=True)
    cfg=get_guild_config(guild_id)
    guild_stock=cfg.get('stock',[])
    def counts(lst):
        v=b=bk=f=0
        for t in lst:
            if t.get('_banned'):b+=1
            elif t.get('_bricked'):bk+=1
            elif t.get('_fake'):f+=1
            elif validate_token(t.get('bearer',''),strict=True)['valid']:v+=1
        return v,b,bk,f
    gv,gb,gbk,gf=counts(guild_stock)
    donated=sum(1 for t in guild_stock if isinstance(t,dict) and t.get('donated'))
    src_label='OWNER MAIN STOCK' if _is_owner_guild(guild_id) else 'THIS SERVER (private)'
    fields=[
        {'name':src_label,'value':f'`{len(guild_stock)}` total · `{gv}` valid','inline':True},
        {'name':'Banned','value':f'`{gb}`','inline':True},
        {'name':'Bricked','value':f'`{gbk}`','inline':True},
        {'name':'Fake','value':f'`{gf}`','inline':True},
        {'name':'Donations','value':f'`{donated}`','inline':True},
        {'name':'Auto-refresh','value':f'every `{BG_INTERVAL}s`','inline':True},
        {'name':'Link Requirement','value':('ON 🔒' if _link_required_in_guild(guild_id) else 'OFF 🔓'),'inline':True},
    ]
    lines=[]
    for idx,t in enumerate(guild_stock[:10],1):
        status='OK'
        if t.get('_banned'):status='BANNED'
        elif t.get('_bricked'):status='BRICKED'
        elif t.get('_fake'):status='FAKE'
        active=' ⭐' if t.get('active') else ''
        d=' 🎁' if t.get('donated') else ''
        lines.append(f'`{idx}.` `{t.get("label","?")[:18]}` · {status}{active}{d}')
    if lines:fields.append({'name':'Tokens (first 10)','value':'\n'.join(lines),'inline':False})
    return _reply(embed={'title':f'{BRAND} · Stock','color':0x3b9eff,'fields':fields,'footer':{'text':'Admin only · private per-guild · auto-refreshed'}},ephemeral=True)

def _cmd_token_stats(i):
    guild_id=i.get('guild_id')
    if not guild_id:return _reply('Use this inside a server.',ephemeral=True)
    stock=_stock_for_caller(guild_id)[0]
    total=len(stock)
    valid=banned=bricked=fake=rotated=0
    fresh_24h=old=0;donations=0
    now=time.time()
    for t in stock:
        if t.get('donated'):donations+=1
        if t.get('_banned'):banned+=1
        elif t.get('_bricked'):bricked+=1
        elif t.get('_fake'):fake+=1
        elif t.get('_rotated'):rotated+=1
        elif validate_token(t.get('bearer',''),strict=True)['valid']:valid+=1
        added=t.get('addedAt') or 0
        if added and (now-added)<=86400:fresh_24h+=1
        else:old+=1
    src_label='OWNER MAIN' if _is_owner_guild(guild_id) else 'THIS SERVER'
    fields=[
        {'name':f'{src_label} Total','value':f'`{total}`','inline':True},
        {'name':'Donations','value':f'`{donations}`','inline':True},
       
