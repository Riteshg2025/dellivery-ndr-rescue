import os, time, random, hashlib, json, threading
from urllib.parse import urljoin
import httpx

class TMSClient:
    def __init__(self, base_url=None, api_key=None, interval=None):
        self.base = (base_url or os.getenv("TMS_BASE_URL","https://d2fx6o52qv8n2b.cloudfront.net")).rstrip("/") + "/"
        self.key = api_key or os.getenv("TMS_API_KEY","")
        self.interval = float(interval or os.getenv("REQUEST_INTERVAL_SECONDS","2.1"))
        self._last = 0.0
        self._lock = threading.Lock()
        self.client = httpx.Client(timeout=18.0)

    def request(self, method, path, *, params=None, body=None, idempotency_key=None):
        headers={"Authorization":f"Bearer {self.key}","Content-Type":"application/json"}
        if idempotency_key: headers["Idempotency-Key"]=idempotency_key
        url=urljoin(self.base, path.lstrip("/"))
        last_error=None
        for attempt in range(5):
            with self._lock:
                wait=self.interval-(time.monotonic()-self._last)
                if wait>0: time.sleep(wait)
                self._last=time.monotonic()
            try:
                r=self.client.request(method,url,params=params,json=body,headers=headers)
                if r.status_code == 429:
                    time.sleep(min(float(r.headers.get("Retry-After","3")),20))
                    continue
                if r.status_code >= 500:
                    time.sleep(min(0.6*(2**attempt)+random.random()*0.25,8))
                    continue
                r.raise_for_status()
                return r.json() if r.content else {}
            except (httpx.TimeoutException,httpx.NetworkError) as e:
                last_error=e
                time.sleep(min(0.6*(2**attempt)+random.random()*0.25,8))
            except httpx.HTTPStatusError:
                raise
        raise RuntimeError(f"TMS request failed after retries: {method} {path}: {last_error}")

    def get_ndr(self, awb=None):
        if awb:
            data=self.request("GET","/v1/ndr",params={"awb":awb})
            if isinstance(data,dict) and "items" in data: return (data["items"] or [None])[0]
            if isinstance(data,list): return (data or [None])[0]
            return data
        page=1; all_items=[]
        while page:
            data=self.request("GET","/v1/ndr",params={"status":"open","page":page,"per_page":50})
            if isinstance(data,list):
                all_items.extend(data); page = page+1 if len(data)==50 else None
            else:
                all_items.extend(data.get("items",data.get("data",[])))
                page=data.get("next_page")
        return all_items

    def shipment(self, awb): return self.request("GET",f"/v1/shipments/{awb}")

    def write(self, awb, action, payload):
        canonical=json.dumps(payload,sort_keys=True,separators=(",",":"))
        digest=hashlib.sha256(f"{awb}:{action}:{canonical}".encode()).hexdigest()
        paths={"reattempt":f"/v1/shipments/{awb}/reattempt","address":f"/v1/shipments/{awb}/address",
               "prepaid":f"/v1/shipments/{awb}/payment-mode","rto":f"/v1/shipments/{awb}/rto","opt_out":f"/v1/shipments/{awb}/opt-out"}
        return self.request("POST",paths[action],body=payload,idempotency_key=f"ndr-{digest}")
    def pincode(self,pincode): return self.request("GET",f"/v1/pincodes/{pincode}")
