import os, json, uuid
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from dotenv import load_dotenv
from . import store
from .tms import TMSClient
from . import agent
load_dotenv(); store.init()
app=FastAPI(title="Dellivery NDR Rescue",version="1.0.0")
EVAL=os.getenv("ENABLE_EVAL","false").lower()=="true"
class Start(BaseModel):
    awb:str
    tms_api_key:str|None=None
class Message(BaseModel): text:str
def client(key=None): return TMSClient(api_key=key)
@app.get("/",response_class=HTMLResponse)
def home(): return (Path(__file__).parent / "static.html").read_text(encoding="utf-8")
@app.get("/style.css",response_class=HTMLResponse)
def style(): return (Path(__file__).parent / "style.css").read_text(encoding="utf-8")
@app.get("/ops",response_class=HTMLResponse)
def ops(): return (Path(__file__).parent / "ops.html").read_text(encoding="utf-8")
@app.get("/health")
def health(): return {"ok":True}
@app.get("/api/ndr")
def ndr():
    try: return client().get_ndr()
    except Exception as e: raise HTTPException(502,str(e))
@app.post("/api/conversations")
def start(body:Start):
    try:
        cid,msg=agent.create(body.awb,client(body.tms_api_key))
        return {"conversation_id":cid,"messages":msg}
    except Exception as e: raise HTTPException(502,str(e))
@app.post("/api/conversations/{cid}/messages")
def send(cid:str,body:Message):
    try: return {"messages":agent.process(cid,body.text,client())}
    except Exception as e: raise HTTPException(502,str(e))
@app.post("/api/eval/conversations")
def eval_start(body:Start):
    if not EVAL: raise HTTPException(404,"Evaluation hooks disabled")
    try:
        cid,msg=agent.create(body.awb,client(body.tms_api_key))
        return {"conversation_id":cid,"messages":msg}
    except Exception as e: raise HTTPException(502,str(e))
@app.post("/api/eval/conversations/{cid}/messages")
def eval_send(cid:str,body:Message):
    if not EVAL: raise HTTPException(404,"Evaluation hooks disabled")
    try: return {"messages":agent.process(cid,body.text,client())}
    except Exception as e: raise HTTPException(502,str(e))
@app.get("/api/ops")
def ops_data():
    rows=store.all("SELECT * FROM conversations ORDER BY updated DESC")
    for r in rows:
        r["messages"]=store.messages(r["id"])
        r["timeline"]=store.all("SELECT * FROM timeline WHERE awb=? ORDER BY id",(r["awb"],))
    total=len(rows); rescued=sum(1 for r in rows if r["status"]=="rescued")
    resolved=sum(1 for r in rows if r["state"]=="resolved")
    durations=[]
    for r in rows:
        if r.get("created") and r.get("updated") and r["state"]=="resolved":
            try:
                from datetime import datetime
                a=datetime.fromisoformat(r["created"]); b=datetime.fromisoformat(r["updated"])
                durations.append(max(0,(b-a).total_seconds()))
            except Exception: pass
    return {"conversations":rows,"metrics":{"contacted":total,"resolved":resolved,"rescued":rescued,
        "rescue_rate":round(rescued/total*100,1) if total else 0,
        "avg_time_to_resolve_seconds":round(sum(durations)/len(durations),1) if durations else None}}
@app.post("/api/ops/{cid}/takeover")
def takeover(cid:str):
    r=store.one("SELECT * FROM conversations WHERE id=?",(cid,))
    if not r: raise HTTPException(404,"Not found")
    store.execute("UPDATE conversations SET human=1,status='human_takeover' WHERE id=?",(cid,))
    store.event(r["awb"],"human_takeover","Ops agent took over")
    return {"ok":True}
@app.post("/api/reminders/run")
def reminders():
    # One reminder max; call from scheduler. No reminder after opt-out, closure or takeover.
    rows=store.all("SELECT * FROM conversations WHERE state!='resolved' AND status='contacted' AND reminder_sent=0 AND opted_out=0 AND human=0")
    sent=0
    for r in rows:
        msg={"en":"Just checking in. Would you still like help with your delivery?","hi":"क्या आपको अभी भी डिलीवरी में मदद चाहिए?","hinglish":"Just checking in — delivery mein help chahiye?","ta":"டெலிவரிக்கு இன்னும் உதவி வேண்டுமா?"}.get(r["language"],"Would you still like help with your delivery?")
        store.add_message(r["id"],"agent",msg)
        store.execute("UPDATE conversations SET reminder_sent=1 WHERE id=?",(r["id"],))
        store.event(r["awb"],"reminder_sent","One reminder")
        sent+=1
    return {"reminders_sent":sent}
@app.post("/api/webhooks/ndr")
async def webhook(req:Request):
    payload=await req.json(); awb=payload.get("awb")
    if awb: store.event(awb,"ndr_webhook_received",json.dumps(payload)[:500])
    return {"accepted":True}
