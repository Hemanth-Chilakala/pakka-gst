"""A page on this computer on which a person says which values can be read on the photos (labels.csv).

    python -m bench.photo.label FOLDER            FOLDER holds to_label.csv and images/ from bench/photo/ingest.py; the answers go to FOLDER/labels.csv

It shows the photo and the name of the field, never the true value and never an answer of a model. Every answer is saved at once. Only this computer can open the page.
"""
import argparse
import csv
import io
import json
import re
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

NAMES = {"supplier_name": ("Supplier name", "the business that issued the bill, usually at the top"), "supplier_gstin": ("Supplier GSTIN", "15 letters and digits, near the supplier"),
         "buyer_gstin": ("Buyer GSTIN", "15 letters and digits, near the buyer (Bill to)"), "invoice_no": ("Invoice number", "also: Bill No."),
         "invoice_date": ("Invoice date", ""), "place_of_supply": ("Place of supply", "a state"), "taxable_value": ("Taxable value", "the total before tax"),
         "cgst": ("CGST amount", "central tax, in rupees"), "sgst": ("SGST amount", "state tax, in rupees"), "igst": ("IGST amount", "in rupees"),
         "total": ("Grand total", "the final amount"), "amount_in_words": ("Amount in words", "")}
PAGE = """<!doctype html><meta charset=utf-8><title>Can you read it?</title><style>
*{box-sizing:border-box}body{margin:0;font:16px/1.4 system-ui;display:flex;height:100vh;background:#f4f4ec;color:#16201c}
#v{flex:1;overflow:auto;background:#2b2f2d;cursor:zoom-in}#v.big{cursor:zoom-out}#v img{display:block;margin:auto;transform-origin:center}
aside{width:390px;padding:16px;overflow:auto;background:#fff}h1{font-size:20px;margin:0 0 4px}p{margin:6px 0}small{color:#5b6862}
.f{border:1px solid #d8ddd6;border-radius:8px;padding:8px 10px;margin:8px 0;cursor:pointer}.f.on{border:2px solid #0f6b5a;background:#eaf4f0}
button{font:inherit;padding:6px 14px;border-radius:6px;border:1px solid #9fb0a8;background:#fff;cursor:pointer}button.y{background:#0f6b5a;color:#fff}button.n{background:#a63c12;color:#fff}
.r{display:flex;gap:8px;margin-top:6px}progress{width:100%}kbd{border:1px solid #aaa;border-radius:4px;padding:0 5px;background:#fafafa}</style>
<div id=v><img id=i></div><aside><h1 id=t></h1><progress id=p></progress><p id=c></p>
<p><b>Can you read this value on the photo?</b><br><b>Yes</b>: every letter and digit is readable. In a name or in words, one doubtful letter is fine. If the value is there twice, one readable copy is enough.<br>
<b>No</b>: you would have to guess at least one letter or digit.</p><div id=l></div>
<p class=r><button id=b>&larr; Photo</button><button id=f>Photo &rarr;</button><button id=o>Turn photo</button></p>
<p><small><kbd>Y</kbd> yes &nbsp;<kbd>N</kbd> no &nbsp;<kbd>&uarr;</kbd><kbd>&darr;</kbd> field &nbsp;<kbd>&larr;</kbd><kbd>&rarr;</kbd> photo &nbsp;<kbd>R</kbd> turn &nbsp;click on the photo: zoom.
Answers are saved at once. You can close the page and go on later.</small></p></aside><script>
let D,ph,at=0,k=0,turn={},big=false;const $=x=>document.getElementById(x),say=(p,f)=>D.said[p+'|'+f]||'';
const open=()=>D.rows.filter(r=>!say(r[0],r[1])).length;
function img(){const m=$('i'),v=$('v'),a=turn[ph[at]]||0,s=a%180;m.style.transform='rotate('+a+'deg)';const w=m.naturalWidth,h=m.naturalHeight;if(!w)return;
 const fit=Math.min(v.clientWidth/(s?h:w),v.clientHeight/(s?w:h)),z=big?Math.max(1,fit*2.5):fit;m.style.width=w*z+'px';m.style.height=h*z+'px';
 const d=(w-h)*z/2;m.style.margin=s?(d+'px auto '+d+'px '+(big||v.clientWidth<h*z?-d+'px':'calc(50% - '+w*z/2+'px)')):'auto'}
function show(){const p=ph[at],fs=D.rows.filter(r=>r[0]==p);$('t').textContent='Photo '+p.replace('photo-','')+' ('+(at+1)+' of '+ph.length+')';$('p').max=D.rows.length;$('p').value=D.rows.length-open();
 $('c').textContent=open()?open()+' of '+D.rows.length+' values left':'All done. Thank you! You can close this page.';$('l').innerHTML='';
 fs.forEach((r,j)=>{const n=D.names[r[1]]||[r[1],''],s=say(p,r[1]),e=document.createElement('div');e.className='f'+(j==k?' on':'');e.innerHTML='<b>'+n[0]+'</b> <small>'+n[1]+'</small><div class=r><button class="'+(s=='y'?'y':'')+'">Yes</button><button class="'+(s=='n'?'n':'')+'">No</button></div>';
 e.onclick=()=>{k=j;show()};const b=e.querySelectorAll('button');b[0].onclick=x=>{x.stopPropagation();k=j;put('y')};b[1].onclick=x=>{x.stopPropagation();k=j;put('n')};$('l').append(e)});
 const q='img/'+p.replace('photo-','')+'.jpg';if($('i').getAttribute('src')!=q){$('i').src=q}else img()}
async function put(a){const p=ph[at],fs=D.rows.filter(r=>r[0]==p),f=fs[k][1];const q=await fetch('say',{method:'POST',body:JSON.stringify([p,f,a])}).catch(()=>0);if(!q||!q.ok){alert('Not saved. Is the black window still open?');return}
 D.said[p+'|'+f]=a;let j=fs.findIndex((r,i)=>i>k&&!say(p,r[1]));if(j<0)j=fs.findIndex(r=>!say(p,r[1]));if(j>=0)k=j;else{const x=ph.findIndex((c,i)=>i>at&&D.rows.some(r=>r[0]==c&&!say(c,r[1])));if(x>=0)go(x);else k=Math.min(k+1,fs.length-1)}show()}
function go(x){at=Math.max(0,Math.min(ph.length-1,x));k=0;big=false;$('v').className='';const fs=D.rows.filter(r=>r[0]==ph[at]),j=fs.findIndex(r=>!say(ph[at],r[1]));k=Math.max(0,j);show()}
function rot(){turn[ph[at]]=((turn[ph[at]]||0)+90)%360;img()}
$('i').onload=img;onresize=img;$('v').onclick=e=>{const v=$('v'),x=(e.offsetX||0),r=$('i').getBoundingClientRect(),fx=(e.clientX-r.left)/r.width,fy=(e.clientY-r.top)/r.height;big=!big;v.className=big?'big':'';img();const n=$('i').getBoundingClientRect(),o=v.getBoundingClientRect();v.scrollLeft+=n.left-o.left+fx*n.width-v.clientWidth/2;v.scrollTop+=n.top-o.top+fy*n.height-v.clientHeight/2};
$('b').onclick=()=>{go(at-1);show()};$('f').onclick=()=>{go(at+1);show()};$('o').onclick=rot;
onkeydown=e=>{const c=e.key.toLowerCase(),n=D.rows.filter(r=>r[0]==ph[at]).length;if(c=='y'||c=='n')put(c);else if(c=='r')rot();else if(c=='arrowdown')k=Math.min(n-1,k+1),show();else if(c=='arrowup')k=Math.max(0,k-1),show();else if(c=='arrowright')go(at+1);else if(c=='arrowleft')go(at-1);else return;e.preventDefault()};
fetch('data').then(r=>r.json()).then(d=>{D=d;ph=[...new Set(d.rows.map(r=>r[0]))];const x=ph.findIndex(c=>D.rows.some(r=>r[0]==c&&!say(c,r[1])));go(Math.max(0,x))});
</script>"""


def rows_of(path: Path) -> list[dict]:
    return list(csv.DictReader(path.read_text(encoding="utf-8").splitlines())) if path.exists() else []


class Answers:
    def __init__(self, folder: Path, todo: str = "to_label.csv", out: str = "labels.csv"):
        self.folder, self.out = folder, folder / out
        self.rows = [(r["id"], r["field"]) for r in rows_of(folder / todo)]
        if not self.rows:
            raise SystemExit(f"nothing to label in {folder / todo}")
        self.said = {(r["id"], r["field"]): r["legible"] for r in rows_of(self.out) if r["legible"] in ("y", "n") and (r["id"], r["field"]) in set(self.rows)}

    def say(self, photo: str, field: str, answer: str) -> bool:
        if (photo, field) not in self.rows or answer not in ("y", "n"):
            return False
        self.said[photo, field] = answer
        text = io.StringIO()
        csv.writer(text, lineterminator="\n").writerows([("id", "field", "legible"), *((*r, self.said.get(r, "")) for r in self.rows)])
        new = self.out.with_suffix(".tmp")
        new.write_text(text.getvalue(), encoding="utf-8", newline="\n")
        new.replace(self.out)
        return True


def server(answers: Answers, port: int) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def reply(self, data: bytes, kind: str, status: int = 200) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/":
                self.reply(PAGE.encode(), "text/html; charset=utf-8")
            elif self.path == "/data":
                self.reply(json.dumps({"rows": answers.rows, "names": NAMES, "said": {"|".join(k): v for k, v in answers.said.items()}}).encode(), "application/json")
            elif (m := re.fullmatch(r"/img/(P\d\d[AB])\.jpg", self.path)) and (f := answers.folder / "images" / f"{m[1]}.jpg").is_file():
                self.reply(f.read_bytes(), "image/jpeg")
            else:
                self.reply(b"", "text/plain", 404)

        def do_POST(self):
            own = self.headers.get("Origin", "") in ("", f"http://{self.headers.get('Host')}")
            try:
                ok = own and self.path == "/say" and answers.say(*json.loads(self.rfile.read(min(1000, int(self.headers.get("Content-Length", 0))))))
            except (ValueError, TypeError):
                ok = False
            self.reply(b"", "text/plain", 200 if ok else 400)

        def log_message(self, *a):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--todo", default="to_label.csv")
    ap.add_argument("--out", default="labels.csv")
    ap.add_argument("--port", type=int, default=8790)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)
    s = server(Answers(a.folder, a.todo, a.out), a.port)
    print(f"Open http://127.0.0.1:{a.port} in the browser. Keep this window open; close it when you are done.", flush=True)
    if not a.no_browser:
        webbrowser.open(f"http://127.0.0.1:{a.port}")
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
