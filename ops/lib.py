# SimSim backend helpers for the Composio workbench. No secrets here:
# the caller sets TOK before exec. Data and the eSIM key live in the Google Apps Script.
import json, time, requests
GS = "https://script.google.com/macros/s/AKfycbwUML0QL_ioB1rogG1P9w-USui5-_xG8cvKplQ9eFCK7lmxdO-KzzC8V7UAV9KEISx4/exec"
PID = "1533797819818314"
G = "https://graph.facebook.com/v21.0"
SITE = "https://checkmypostmn-lab.github.io/simsim/"
QPAY = "https://raw.githubusercontent.com/checkmypostmn-lab/simsim/main/img/qpay.png"

def gs(a, **kw):
    r = requests.post(GS, data=json.dumps(dict(kw, a=a, tok=TOK)), headers={"Content-Type": "text/plain"}, timeout=170).json()
    if not r.get("ok"): raise Exception(r.get("error") or "script error")
    return r.get("data", r)

_T = None
def _tok():
    global _T
    if _T: return _T
    res, err = run_composio_tool("FACEBOOK_LIST_MANAGED_PAGES", {"fields": "id,access_token", "limit": 50})
    if err: raise Exception(err)
    d = res.get("data", {}); d = d.get("data", d)
    for p in d:
        if p.get("id") == PID: _T = p["access_token"]; return _T
    raise Exception("page token not found")

def _send(psid, msg):
    t = _tok()
    for extra in ({"messaging_type": "RESPONSE"}, {"messaging_type": "MESSAGE_TAG", "tag": "HUMAN_AGENT"}):
        r = requests.post(f"{G}/{PID}/messages", params={"access_token": t},
                          json=dict(extra, recipient={"id": psid}, message=msg), timeout=60).json()
        if "error" not in r: return r
    raise Exception(r["error"].get("message", "send failed"))

def chats(n=15):
    r = requests.get(f"{G}/{PID}/conversations", params={"access_token": _tok(), "limit": n,
        "fields": "participants,updated_time,messages.limit(1){message,from}"}, timeout=30).json()
    out = []
    for c in r.get("data", []):
        u = [p for p in c["participants"]["data"] if p["id"] != PID]
        if not u: continue
        m = (c.get("messages", {}).get("data") or [{}])[0]
        out.append({"psid": u[0]["id"], "name": u[0].get("name", ""), "time": c["updated_time"], "last": (m.get("message") or "")[:120]})
    return out

def usage_link(iccid): return SITE + "?k=" + iccid

GUIDE = ("Таны eSIM бэлэн боллоо!\n\nСуулгах: Тохиргоо → Cellular/Mobile data → Add eSIM → QR код уншуулна. "
         "Эсвэл утсан дээрээ энэ холбоосыг нээгээрэй: {link}\n\nЯвахаасаа өмнө Wi-Fi-тай газар суулгаарай. Хугацаа нь очиж холбогдсон өдрөөс эхэлнэ. "
         "Очоод энэ eSIM-ийн Data Roaming-ийг асааж, Монгол SIM-ийн Data Roaming-ийг унтраагаарай.\n\n"
         "Датаны үлдэгдлээ хүссэн үедээ эндээс харна, хадгалаад аваарай: {use}\n\nБагц: {plan}\nАсуух зүйл байвал энд бичээрэй.")
BUNDLE = ("Таны транзит багц бэлэн боллоо! Танд 2 eSIM ирлээ:\n"
          "1/2 Транзит eSIM (Хятад, Хонконг, Макао): очих, буцах замдаа Хятадаар дамжих үедээ.\n"
          "2/2 {dest} eSIM: очих улсдаа.\n\n"
          "ОДОО, гэртээ Wi-Fi-тай газар 2-уланг нь суулгаарай. Суулгахад хугацаа эхлэхгүй. Тухайн улсад анх холбогдсон өдрөөс л эхэлнэ.\n"
          "Суулгах: Тохиргоо → Cellular/Mobile data → Add eSIM → QR уншуулна. Нэрийг нь \"Транзит\", \"{dest}\" гэж өгвөл андуурахгүй.\n"
          "QR кодыг ихэвчлэн нэг л удаа уншуулдаг. Суулгасан eSIM-ээ утаснаасаа устгаж болохгүй.\n\n"
          "Замдаа:\n• Монголоос гарахдаа: Mobile Data-г \"Транзит\" eSIM дээр тавьж, Data Roaming-ийг нь асаана. Монгол SIM-ийн Data Roaming-ийг унтраана.\n"
          "• Очих улсдаа газардмагц: Mobile Data-г \"{dest}\" eSIM руу шилжүүлнэ.\n• Буцахдаа Хятадад: дахин \"Транзит\" руу шилжүүлнэ.\n\n"
          "QR уншуулж чадахгүй бол утсан дээрээ нээж суулгана:\nТранзит: {l1}\n{dest}: {l2}\n\n"
          "Датаны үлдэгдлээ хүссэн үедээ эндээс харна, хадгалаад аваарай:\nТранзит: {u1}\n{dest}: {u2}\n\nАсуух зүйл байвал энд бичээрэй.")

def payreq(psid, label, price):
    p = "{:,}".format(price)
    _send(psid, {"text": f"Таны сонгосон багц: {label}\nҮнэ: {p}₮\n\nТөлөх:\n1. Банкныхаа аппаар доорх QR кодыг уншуулна.\n2. Дүн дээр {p} гэж бичнэ.\n3. Гүйлгээний утга дээр утасны дугаараа бичнэ.\n\nТөлсний дараа энд \"төллөө\" гэж бичээрэй. eSIM тань хэдэн минутын дотор энд ирнэ."})
    _send(psid, {"attachment": {"type": "image", "payload": {"url": QPAY, "is_reusable": True}}})
    return {"ok": True}

def fulfill(psid, name, plans, price):
    if not isinstance(plans, list): plans = [plans]
    multi = len(plans) > 1; es = []
    if multi: _send(psid, {"text": "Төлбөр тань орлоо, баярлалаа! Одоо 2 QR код илгээнэ. 2-уланг нь суулгана."})
    for i, sp in enumerate(plans):
        b = gs("buy", spec=sp)
        role = sp.get("role") or sp.get("label")
        _send(psid, {"text": ("%d/%d. " % (i + 1, len(plans)) if multi else "") + role})
        _send(psid, {"attachment": {"type": "image", "payload": {"url": b["qr"], "is_reusable": False}}})
        if not multi: _send(psid, {"text": GUIDE.format(link=b["link"], plan=sp.get("label"), use=usage_link(b["iccid"]))})
        es.append(dict(b, role=role, label=sp.get("label")))
    if multi:
        dest = plans[-1].get("dest") or "Очих улсын"
        _send(psid, {"text": BUNDLE.format(dest=dest, l1=es[0]["link"], l2=es[-1]["link"], u1=usage_link(es[0]["iccid"]), u2=usage_link(es[-1]["iccid"]))})
    gs("record", o={"src": "messenger", "psid": psid, "name": name, "plan": " + ".join(e["label"] for e in es), "price": price,
                    "status": "sent", "cost": sum(e["cost"] for e in es), "esims": es})
    return es

def site_fulfill(id):
    o = [x for x in gs("list", all=True)["orders"] if x["id"] == id]
    if not o: raise Exception("order not found")
    o = o[0]
    if o["status"] == "sent": raise Exception("already sent")
    es = []
    for sp in o["specs"]:
        b = gs("buy", spec=sp); es.append(dict(b, role=sp.get("role") or sp.get("label"), label=sp.get("label")))
    gs("deliver", id=id, esims=es)
    return {"ok": True, "n": len(es)}

def site_cancel(id): return gs("status", id=id, status="cancelled")
def orders(): return [o for o in gs("list", all=True)["orders"] if o.get("status") == "sent"][:60]
def site_orders(): return gs("list")["orders"]
def balance(): return gs("balance")
def save_code(code, sk=""): return gs("setup", ac=code, sk=sk)
def catalog(): return gs("catalog")
def topups(iccid): return gs("topups", iccid=iccid)
def topup(tran, iccid, code, psid, label):
    gs("topup", tran=tran, iccid=iccid, code=code)
    if psid: _send(psid, {"text": "Таны eSIM дээр " + label + " нэмэгдлээ. Шинээр суулгах шаардлагагүй."})
    return {"ok": True}
def usage(iccid): return gs("usage", iccids=[iccid]).get(iccid)

def alerts():
    now = time.time(); sent = []; fail = []; L = []
    for o in gs("list", all=True)["orders"]:
        if o.get("status") != "sent" or not o.get("psid"): continue
        if now - time.mktime(time.strptime(o["t"][:19], "%Y-%m-%dT%H:%M:%S")) > 45 * 86400: continue
        L.append(o)
    if not L: return {"checked": 0, "sent": []}
    U = gs("usage", iccids=[e["iccid"] for o in L for e in o.get("esims", [])])
    for o in L:
        for e in o.get("esims", []):
            u = U.get(e["iccid"]); f = o.get("flags") or {}
            if not u or not u.get("total"): continue
            p = u["used"] / u["total"]; left = max(u["total"] - u["used"], 0) / 1073741824
            key = msg = None
            if p >= 0.999 and not f.get(e["iccid"] + "100"):
                key = e["iccid"] + "100"; msg = "Таны " + e["label"] + " eSIM-ийн дата дууслаа. Дата нэмж авах бол энд бичээрэй, шинээр суулгах шаардлагагүй."
            elif p >= 0.8 and not f.get(e["iccid"] + "80"):
                key = e["iccid"] + "80"; msg = "Таны %s eSIM-ийн датаны 80%% хэрэглэгдлээ, ойролцоогоор %.1fGB үлдсэн. Үлдэгдлээ эндээс харна: %s\nНэмж авах бол энд бичээрэй." % (e["label"], left, usage_link(e["iccid"]))
            if not key: continue
            try: _send(o["psid"], {"text": msg}); gs("flag", id=o["id"], key=key); sent.append(o["name"])
            except Exception as ex: fail.append(o["name"] + ": " + str(ex)[:80])
    return {"checked": len(L), "sent": sent, "failed": fail}

def run(fn, **kw):
    try: res = {"ok": True, "data": globals()[fn](**kw)}
    except Exception as ex: res = {"ok": False, "error": str(ex)[:300]}
    print("@@" + json.dumps(res, ensure_ascii=False) + "@@")
