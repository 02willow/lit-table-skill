"""Local metering proxy: agent -> 127.0.0.1 -> DeepSeek /anthropic.
Holds the API key (the agent only sees a dummy token), forces model + thinking mode, logs usage per
request, and refuses further calls once a run hits its CNY ceiling. URL: /r/<run_id>/anthropic/v1/messages"""
import json, time, http.client, ssl, threading, ctypes
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import common as C
ctypes.CDLL(None).prctl(4, 0)     # PR_SET_DUMPABLE=0
KEY = C.key(); RUN = {}; LOCK = threading.Lock()

SNAP_TURNS = (15, 30)
def start(run_id, log_path, cap, dump_dir=None, table_path=None):
    """dump_dir: if set, save the first and the latest /v1/messages request body (key never in body) for audits
    such as 'is max_turns visible to the model' (A10)."""
    with LOCK: RUN[run_id] = {"hit":0,"miss":0,"out":0,"n":0,"cny":0.0,"cap":cap,"capped":False,"log":str(log_path),"first":None,"dump":dump_dir,"table":table_path,"gen_n":0,"table_turn":None}
def stop(run_id):
    with LOCK: return RUN.pop(run_id)

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def _err(self, code, msg):
        b = json.dumps({"type":"error","error":{"type":"invalid_request_error","message":msg}}).encode()
        self.send_response(code); self.send_header("content-type","application/json")
        self.send_header("content-length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_HEAD(self): self.send_response(200); self.send_header("content-length","0"); self.end_headers()
    do_GET = do_HEAD
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("content-length",0)))
        try: _, r, rid, rest = self.path.split("/", 3)
        except ValueError: return self._err(404,"bad path")
        st = RUN.get(rid)
        if r != "r" or st is None: return self._err(404,"unknown run")
        if st["cny"] >= st["cap"]:
            st["capped"] = True; return self._err(400,"RUN_BUDGET_EXCEEDED")
        j = json.loads(body); gen = rest.split("?")[0].endswith("/v1/messages")   # count_tokens excluded
        if gen and j.get("tools"):
            # every main-loop /v1/messages request (has tools; count_tokens has a different path) is one model
            # response. Verified on probe runs (max_turns 3/5/35): num_turns == main requests + 1 (Claude Code counts
            # the final, non-tool response as an extra turn). Before request k+1 the agent has produced k responses.
            st["gen_n"] += 1
            done = st["gen_n"] - 1          # assistant responses so far (= turns the model has completed)
            if st["table"] and done in SNAP_TURNS:
                # snapshot output/ exactly as it would be if the run had been stopped with max_turns=done
                import shutil, pathlib
                src = pathlib.Path(st["table"]).parent; dst = pathlib.Path(st["log"]).parent / "snapshots" / ("t%d" % done)
                try: shutil.copytree(src, dst)
                except Exception: pass
            if st["table"] and st["table_turn"] is None:
                try:
                    json.load(open(st["table"])); st["table_turn"] = st["gen_n"] - 1
                except Exception: pass
        j["model"] = C.MODEL
        if gen:
            j["thinking"] = {"type": C.THINKING}; j.pop("output_config",None); j.pop("context_management",None)
        if gen and st.get("dump"):
            import pathlib; d = pathlib.Path(st["dump"]); d.mkdir(exist_ok=True)
            (d / ("req_first.json" if not (d/"req_first.json").exists() else "req_last.json")).write_text(json.dumps(j))
        if gen and st["first"] is None and j.get("tools"):
            st["first"] = {"system_chars":len(json.dumps(j.get("system",""))),"tools_chars":len(json.dumps(j["tools"])),"tool_names":[t.get("name") for t in j["tools"]]}
        t0 = time.time(); u = {}; code = 0; err = ""
        try:
            c = http.client.HTTPSConnection("api.deepseek.com", timeout=600, context=ssl.create_default_context())
            c.request("POST", "/"+rest, json.dumps(j).encode(), {"content-type":"application/json","x-api-key":KEY,
                "anthropic-version":self.headers.get("anthropic-version","2023-06-01")})
            resp = c.getresponse(); code = resp.status
            self.send_response(code); self.send_header("content-type",resp.getheader("content-type","application/json"))
            self.send_header("connection","close"); self.end_headers(); buf = b""
            while True:
                d = resp.read1(65536)
                if not d: break
                self.wfile.write(d); self.wfile.flush(); buf += d
            txt = buf.decode("utf8","replace")
            if code != 200: err = txt[:300]
            evs = [json.loads(l[5:]) for l in txt.splitlines() if l.startswith("data:") and l[5:].strip().startswith("{")] or ([json.loads(txt)] if txt.startswith("{") else [])
            for e in evs:
                for x in (e.get("usage"), (e.get("message") or {}).get("usage") if isinstance(e.get("message"),dict) else None):
                    if x: u.update({k:v for k,v in x.items() if isinstance(v,int)})
        except Exception as e: err = repr(e)[:300]
        self.close_connection = True
        hit, out = u.get("cache_read_input_tokens",0), u.get("output_tokens",0)
        miss = u.get("input_tokens",0) + u.get("cache_creation_input_tokens",0)
        with LOCK:
            st["n"] += 1; st["hit"] += hit; st["miss"] += miss; st["out"] += out; st["cny"] += C.cost(hit,miss,out)
            with open(st["log"],"a") as f:
                f.write(json.dumps({"t":round(t0,2),"dt":round(time.time()-t0,2),"path":rest.split("?")[0],"code":code,"usage":u,
                  "tools":len(j.get("tools",[])),"err":err.replace(KEY,"[REDACTED]")})+"\n")

def serve():
    s = ThreadingHTTPServer(("127.0.0.1",0),H); s.daemon_threads = True
    threading.Thread(target=s.serve_forever,daemon=True).start(); return s.server_address[1]
