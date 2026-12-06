"""Exercise the mobile editor using a disposable Chromium profile and local test data."""
import functools, http.server, pathlib, shutil, subprocess, tempfile, threading

ROOT = pathlib.Path(__file__).resolve().parents[2]
PAGE = r"""<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#27323b;color:white;font:14px sans-serif}iframe{border:none;vertical-align:top;margin-right:8px}pre{white-space:pre-wrap}</style>
<pre id="result">Testing RoutineFit 1.7.6...</pre>
<script>
const report=document.getElementById('result');
const frame=async width=>{let el=document.createElement('iframe');el.width=width;el.height=806;el.src='index.html';await new Promise(res=>{el.onload=res;document.body.append(el)});await new Promise(r=>setTimeout(r,260));return el.contentWindow}
async function qa(){
 const w=await frame(384),d=w.document,debug=w.RoutineFitDebug,S=debug.getState;
 const assert=(c,m)=>{if(!c)throw Error(m);report.textContent+=' · '+m};
 const click=(a,f='')=>{const el=d.querySelector('[data-action="'+a+'"]'+f);if(!el||el.disabled)throw Error(a+f);el.click()};
 const choose=id=>{const input=d.querySelector('#catalog-search');input.value=debug.byId(id).name;input.dispatchEvent(new w.Event('input',{bubbles:true}));click('choose-workout-exercise','[data-ex="'+id+'"]')};
 const weekday=i=>click('start-day','[data-day="'+i+'"]');
 const checks=()=>{for(const width of [320,360,384,430]){w.frameElement.width=width;assert(d.documentElement.scrollWidth<=width,'width '+width);for(const el of d.querySelectorAll('.exercise-step strong, .plan-row-actions, .plan-inputs, .workout-live-edit-actions button'))if(el.scrollWidth>el.clientWidth+1||el.scrollHeight>el.clientHeight+1)throw Error('overflow '+el.outerHTML.slice(0,100))}w.frameElement.width=384};
 w.confirm=()=>true;S().active=null;S().sessions=[];S().timer=null;S().settings.sound=false;S().settings.vibration=false;
 const plan=(id)=>({exerciseId:id,targetSets:5,restSec:60});
 const monday=['ex12-a85b8af8057f2','ex-ef032fe7278211','incline-dumbbell-press','cable-crossover','barbell-bench','chest-press','push-up','plank'].map(plan);
 monday.sort((a,b)=>debug.byId(b.exerciseId).name.length-debug.byId(a.exerciseId).name.length);
 S().routines[0]=monday.slice();S().routines[6]=[];S().routines[1]=['barbell-bench','incline-dumbbell-press','push-up'].map(plan);
 debug.setTab('workout');weekday(1);click('plan-edit');checks();
 click('plan-replace');choose('chest-press');click('plan-move','[data-dir="1"]');click('plan-delete','[data-i="2"]');click('plan-add');choose('plank');
 const input=d.querySelector('[data-plan-field=restSec]');input.value=0;input.dispatchEvent(new w.Event('change',{bubbles:true}));
 assert(S().routines[1][0].exerciseId==='barbell-bench','draft isolation');w.confirm=()=>false;weekday(0);assert(!!d.querySelector('.plan-item'),'protect changes');w.confirm=()=>true;
 click('plan-save');assert(S().routines[1].map(e=>e.exerciseId).join()==='incline-dumbbell-press,chest-press,plank'&&S().routines[1][0].restSec===0,'weekday save');
 weekday(6);click('plan-edit');click('plan-add');choose('plank');click('plan-cancel');assert(!S().routines[6].length,'cancel');
 weekday(1);click('start-workout');click('add-set');click('live-remove');
 assert(S().active.removedEntries[0].sets.length===1&&S().active.entries.length===2,'retain sets');
 click('open-workout-picker','[data-mode=add]');choose('incline-dumbbell-press');assert(!S().active.removedEntries.length&&S().active.entries[1].sets.length===1,'restore');
 click('open-workout-picker','[data-mode=replace]');choose('barbell-bench');click('rf-live-move','[data-dir="-1"]');
 w.confirm=()=>false;click('live-save');assert(S().routines[1][0].exerciseId==='incline-dumbbell-press','cancel save');w.confirm=()=>true;click('live-save');
 assert(S().routines[1][0].exerciseId==='barbell-bench'&&S().active&&S().routines[1].length===3,'live save');
 click('live-remove');click('live-remove');click('live-remove');assert(!S().active.entries.length,'empty');
 click('open-workout-picker','[data-mode=add]');choose('push-up');assert(S().active.currentExerciseIndex===0,'first add');
 click('finish-workout');assert(S().sessions[0].entries.flatMap(e=>e.sets).length===1,'report');
 assert(S().routines[0].length===8&&JSON.parse(localStorage.routinefit_v1_store).routines[1][0].exerciseId==='barbell-bench','persist');
 debug.setTab('workout');weekday(0);click('plan-edit');checks();w.scrollTo(0,0);
 const live=await frame(374);const l=live.document;live.RoutineFitDebug.setTab('workout');l.querySelector('[data-action=start-day][data-day="0"]').click();l.querySelector('[data-action=start-workout]').click();
 for(const width of [320,360,374,430]){live.frameElement.width=width;assert(l.documentElement.scrollWidth<=width&&[...l.querySelectorAll('.exercise-step strong,.workout-live-edit-actions button')].every(el=>el.scrollWidth<=el.clientWidth+1&&el.scrollHeight<=el.clientHeight+1),'live '+width)}
 live.frameElement.width=374;live.scrollTo(0,0);
 await l.querySelector('.step-photo').decode();assert(l.querySelector('.step-photo').naturalWidth>0,'image loaded');
 report.textContent='PASS '+report.textContent;
}
qa().catch(e=>report.textContent+=' FAIL '+e.message+' '+e.stack);
</script>
"""
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != '/editor-test':
            return super().do_GET()
        body = PAGE.encode()
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

chrome = shutil.which('google-chrome') or shutil.which('chromium')
if not chrome:
    raise RuntimeError('Chrome or Chromium required')
with tempfile.TemporaryDirectory() as profile, http.server.ThreadingHTTPServer(
    ('127.0.0.1', 0), functools.partial(Handler, directory=str(ROOT))
) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        run = subprocess.run([
            chrome, '--headless', '--disable-gpu', '--disable-dev-shm-usage',
            '--no-first-run', '--user-data-dir='+profile, '--window-size=920,1000',
            '--virtual-time-budget=11000', '--dump-dom',
            f'http://127.0.0.1:{server.server_port}/editor-test'
        ], capture_output=True, text=True, timeout=90)
        if '<pre id="result">PASS ' not in run.stdout:
            print(run.stdout.split('</pre>')[0][:1600], run.stderr[-900:])
            raise SystemExit('Mobile editor check failed')
        print(run.stdout.split('<pre id="result">')[1].split('</pre>')[0])
    finally:
        server.shutdown()
