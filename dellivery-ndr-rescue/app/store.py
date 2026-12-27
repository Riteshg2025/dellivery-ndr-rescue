import os, sqlite3, json, threading, re
DB=os.getenv("DATABASE_URL","sqlite:///./dellivery.db").replace("sqlite:///","")
if not os.path.isabs(DB): DB=os.path.abspath(DB)
_lock=threading.Lock()
def conn():
    c=sqlite3.connect(DB,check_same_thread=False); c.row_factory=sqlite3.Row; return c
def init():
    os.makedirs(os.path.dirname(DB) or ".",exist_ok=True)
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS conversations(id TEXT PRIMARY KEY,awb TEXT,reason TEXT,language TEXT,state TEXT,status TEXT,customer TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP,updated TEXT DEFAULT CURRENT_TIMESTAMP,reminder_sent INTEGER DEFAULT 0,human INTEGER DEFAULT 0,opted_out INTEGER DEFAULT 0,outcome TEXT);
        CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT,conversation_id TEXT,role TEXT,text TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS timeline(id INTEGER PRIMARY KEY AUTOINCREMENT,awb TEXT,event TEXT,detail TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS actions(idempotency_key TEXT PRIMARY KEY,awb TEXT,action TEXT,payload TEXT,status TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
        """)
def execute(sql,args=()):
    with _lock,conn() as c: cur=c.execute(sql,args); return cur.lastrowid
def one(sql,args=()):
    with conn() as c: r=c.execute(sql,args).fetchone(); return dict(r) if r else None
def all(sql,args=()):
    with conn() as c: return [dict(x) for x in c.execute(sql,args).fetchall()]
def event(awb,event,detail=""): execute("INSERT INTO timeline(awb,event,detail) VALUES(?,?,?)",(awb,event,detail))
def add_message(cid,role,text): execute("INSERT INTO messages(conversation_id,role,text) VALUES(?,?,?)",(cid,role,text))
def messages(cid): return all("SELECT role,text,created FROM messages WHERE conversation_id=? ORDER BY id",(cid,))
def mask_pii(s):
    s=re.sub(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', '[EMAIL]', str(s))
    s=re.sub(r'(?<!\d)(?:\+?91[- ]?)?[6-9]\d{9}(?!\d)', '[PHONE]', s)
    s=re.sub(r'\b\d{6}\b','[PINCODE]',s)
    return s
