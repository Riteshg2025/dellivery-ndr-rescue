import re, uuid, datetime
from . import store
from .tms import TMSClient

OPENINGS={
"unreachable":{"en":"We couldn't reach you for your delivery. Would you like to choose a new delivery date and slot?","hi":"हम आपकी डिलीवरी के लिए संपर्क नहीं कर पाए। क्या आप नई तारीख और समय चुनना चाहेंगे?","hinglish":"Delivery ke liye aapse contact nahi ho paya. Kya aap nayi date aur slot choose karna chahenge?","ta":"டெலிவரிக்காக உங்களைத் தொடர்புகொள்ள முடியவில்லை. புதிய தேதி மற்றும் நேரத்தைத் தேர்வு செய்ய விரும்புகிறீர்களா?"},
"address":{"en":"The delivery address needs clarification. Please share the corrected address, city and 6-digit pincode.","hi":"पते में समस्या है। कृपया सही पता, शहर और 6 अंकों का पिनकोड भेजें।","hinglish":"Address mein issue hai. Please correct address, city aur 6-digit pincode bhejein.","ta":"முகவரியில் தெளிவு தேவை. சரியான முகவரி, நகரம் மற்றும் 6 இலக்க அஞ்சல் குறியீட்டை அனுப்பவும்."},
"refused":{"en":"We understand you may not want this order. Would you like us to mark it for return, or was this a mistake?","hi":"अगर आप ऑर्डर नहीं चाहते हैं, तो बताएं। क्या इसे वापस भेजें या यह गलती थी?","hinglish":"Aap order nahi chahte? Kya RTO mark karein, ya ye galti se hua?","ta":"இந்த ஆர்டர் வேண்டாமா? திருப்பி அனுப்ப வேண்டுமா, அல்லது இது தவறுதலா?"},
"not_ordered":{"en":"You reported that this order was not placed by you. For your safety, should we stop delivery and mark it for return?","hi":"आपने बताया कि यह ऑर्डर आपने नहीं किया। क्या डिलीवरी रोककर रिटर्न करें?","hinglish":"Aapne bola order place nahi kiya. Kya delivery rok kar return mark karein?","ta":"இந்த ஆர்டரை நீங்கள் செய்யவில்லை என்று தெரிவித்தீர்கள். டெலிவரியை நிறுத்தி திருப்பி அனுப்பவா?"}
}
def lang_of(text, fallback="en"):
    t=text.lower()
    if re.search(r'[\u0B80-\u0BFF]',text): return "ta"
    if re.search(r'[\u0900-\u097F]',text): return "hi"
    if any(x in t for x in ["hai","nahi","kal","haan","bhejo","karna","chahiye"]): return "hinglish"
    return fallback if fallback in ("en","hi","hinglish","ta") else "en"
def reason_key(reason):
    r=str(reason or "").lower()
    if "address" in r or "pincode" in r: return "address"
    if "not_order" in r or "not ordered" in r: return "not_ordered"
    if "refus" in r or "reject" in r: return "refused"
    return "unreachable"
def tr(lang, en, hi=None, hinglish=None, ta=None):
    return {"en":en,"hi":hi or en,"hinglish":hinglish or en,"ta":ta or en}.get(lang,en)
def create(awb,tms):
    ndr=tms.get_ndr(awb)
    if not ndr: raise ValueError("No NDR found for AWB")
    reason=ndr.get("reason_code") or ndr.get("reason") or "customer_unreachable"
    lang=ndr.get("language") or "en"; lang=lang if lang in ("en","hi","hinglish","ta") else "en"
    cid=str(uuid.uuid4()); key=reason_key(reason)
    store.execute("INSERT INTO conversations(id,awb,reason,language,state,status,customer) VALUES(?,?,?,?,?,?,?)",
                  (cid,awb,str(reason),lang,"initial","contacted",ndr.get("customer_name","Customer")))
    msg=OPENINGS[key][lang]
    store.add_message(cid,"agent",msg); store.event(awb,"conversation_started",f"reason={key}")
    return cid,[{"text":msg}]
def process(cid,text,tms):
    c=store.one("SELECT * FROM conversations WHERE id=?",(cid,))
    if not c: raise ValueError("Unknown conversation")
    if c["opted_out"]: return [{"text":"You are opted out. We will not message you again."}]
    if c["human"]:
        return [{"text":"A support specialist has taken over this conversation. Please wait for their response."}]
    lang=lang_of(text,c["language"]); store.add_message(cid,"customer",store.mask_pii(text))
    low=text.strip().lower()
    if low in ("stop","unsubscribe","stop messages","रोकें","बंद","நிறுத்து"):
        tms.write(c["awb"],"opt_out",{})
        store.execute("UPDATE conversations SET opted_out=1,status='opted_out',state='closed',updated=CURRENT_TIMESTAMP WHERE id=?",(cid,))
        store.event(c["awb"],"opt_out","Customer requested STOP")
        reply=tr(lang,"You are opted out. We will not send further messages.","आपको संदेशों से बाहर कर दिया गया है।","Aap opt out ho gaye hain. Ab messages nahi bhejenge.","நீங்கள் விலகியுள்ளீர்கள். இனி செய்தி அனுப்பமாட்டோம்.")
        store.add_message(cid,"agent",reply); return [{"text":reply}]
    if any(w in low for w in ["idiot","stupid","abuse","fuck","bastard","madarchod","చెత్త"]):
        store.execute("UPDATE conversations SET status='abusive',state='closed' WHERE id=?",(cid,))
        reply=tr(lang,"I’m sorry this has been frustrating. I’ll close this chat and flag it for our support team.")
        store.add_message(cid,"agent",reply); store.event(c["awb"],"abusive_closed","")
        return [{"text":reply}]
    if any(w in low for w in ["no longer want","don't want","dont want","return it","cancel","nahi chahiye","नहीं चाहिए","வேண்டாம்"]):
        tms.write(c["awb"],"rto",{"reason":"Customer refused delivery"})
        store.execute("UPDATE conversations SET status='rto_confirmed',state='closed',outcome='rto' WHERE id=?",(cid,))
        store.event(c["awb"],"rto_confirmed","Customer refused")
        reply=tr(lang,"Understood. We’ve recorded your refusal and updated the shipment for return. Thank you.")
        store.add_message(cid,"agent",reply); return [{"text":reply}]
    state=c["state"]
    if state in ("initial","ask_slot") and re.search(r'\b(today|tomorrow|mon|tue|wed|thu|fri|sat|sun|\d{4}-\d{2}-\d{2}|morning|afternoon|evening|कल|आज)\b',low):
        date_match=re.search(r'\d{4}-\d{2}-\d{2}',low)
        date=date_match.group(0) if date_match else (datetime.date.today()+datetime.timedelta(days=1)).isoformat()
        slot=next((x for x in ["morning","afternoon","evening"] if x in low), "afternoon")
        d=datetime.date.fromisoformat(date)
        if d < datetime.date.today() or d > datetime.date.today()+datetime.timedelta(days=3) or d.weekday()==6:
            reply=tr(lang,"Please choose a date within the next 3 days (not Sunday) and a morning, afternoon or evening slot.")
        else:
            tms.write(c["awb"],"reattempt",{"date":date,"slot":slot,"note":"Customer confirmed via NDR rescue chat"})
            store.execute("UPDATE conversations SET status='rescued',state='resolved',outcome=? WHERE id=?",(json.dumps({"date":date,"slot":slot}),cid))
            store.event(c["awb"],"reattempt_scheduled",f"{date} {slot}")
            reply=tr(lang,f"Thank you. Your re-attempt is scheduled for {date} ({slot}). We cannot guarantee an exact arrival time.")
        store.add_message(cid,"agent",reply); return [{"text":reply}]
    if state=="initial" and c["reason"] and reason_key(c["reason"])=="address":
        # Expected format: address | landmark | city | pincode
        parts=[p.strip() for p in re.split(r'[|,]',text)]
        pin=next((p for p in parts if re.fullmatch(r'\d{6}',p)),None)
        if pin:
            check=tms.pincode(pin)
            ok=bool(check.get("serviceable",check.get("is_serviceable",False)))
            if not ok:
                reply=tr(lang,"That pincode is not serviceable. Please check it or ask our support team for help.")
            else:
                addr={"line1":parts[0],"landmark":parts[1] if len(parts)>3 else "","city":parts[-2] if len(parts)>2 else "","pincode":pin}
                tms.write(c["awb"],"address",addr)
                store.execute("UPDATE conversations SET status='rescued',state='resolved',outcome=? WHERE id=?",(json.dumps(addr),cid))
                store.event(c["awb"],"address_updated",f"pincode={pin}")
                reply=tr(lang,"Thanks. Your corrected address has been updated. We’ll use it for the delivery re-attempt.")
        else:
            reply=tr(lang,"Please send: street address | landmark | city | 6-digit pincode.")
        store.add_message(cid,"agent",reply); return [{"text":reply}]
    if any(w in low for w in ["prepaid","pay online","online payment","ऑनलाइन","முன்பணம்"]):
        tms.write(c["awb"],"prepaid",{"mode":"prepaid"})
        store.execute("UPDATE conversations SET status='rescued',state='resolved',outcome='prepaid' WHERE id=?",(cid,))
        store.event(c["awb"],"payment_mode_changed","prepaid")
        reply=tr(lang,"Your request to switch this shipment to prepaid has been recorded.")
        store.add_message(cid,"agent",reply); return [{"text":reply}]
    if any(w in low for w in ["yes","haan","हाँ","ஆம்","ok","okay"]):
        reply=tr(lang,"Please share a date (YYYY-MM-DD) and slot: morning, afternoon or evening.")
        store.execute("UPDATE conversations SET state='ask_slot',language=? WHERE id=?",(lang,cid))
    else:
        reply=tr(lang,"I can help with a new delivery slot, corrected address, prepaid switch, or return. What would you prefer?",
                 "मैं नई डिलीवरी तारीख, सही पता, प्रीपेड या रिटर्न में मदद कर सकता हूँ।","Main new delivery slot, corrected address, prepaid ya return mein help kar sakta hoon.","புதிய டெலிவரி நேரம், முகவரி திருத்தம், முன்பணம் அல்லது திரும்ப அனுப்ப உதவ முடியும்.")
    store.add_message(cid,"agent",reply); return [{"text":reply}]
