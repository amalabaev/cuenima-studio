"""Superviseur local RTX. Aucun réglage matériel ou système.
Lance un seul script Python local dans le dossier du projet. Les limites sont
des choix prudents de cette expérience et peuvent interrompre un calcul.
"""
from __future__ import annotations
import os,sys,subprocess as sp,datetime as dt,ctypes,shutil,csv,time,json,math,re
from pathlib import Path
ROOT=Path(__file__).resolve().parent
LOG=ROOT/'logs';LOG.mkdir(exist_ok=True)
TMP=ROOT/'temp';TMP.mkdir(exist_ok=True)
STOP=ROOT/'STOP'
SLOW=ROOT/'PAUSE_GPU'
def env():
    targets={'TEMP':'.','TMP':'.','TMPDIR':'.','HF_HOME':'hf','CUDA_CACHE_PATH':'cuda','TORCH_HOME':'torch','NUMBA_CACHE_DIR':'numba','PIP_CACHE_DIR':'pip','TRITON_CACHE_DIR':'triton','MPLCONFIGDIR':'mpl'}
    for k,folder in targets.items():
        p=TMP/folder;p.mkdir(exist_ok=True);os.environ[k]=str(p)
    os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='2',NUMEXPR_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false',PYTHONIOENCODING='utf-8',PYTHONUTF8='1',HF_HUB_DISABLE_TELEMETRY='1',TRANSFORMERS_OFFLINE='1',HF_HUB_OFFLINE='1',PYTHONDONTWRITEBYTECODE='1',CUDA_VISIBLE_DEVICES='0')
    if os.environ.get('CUENIMA_LEGER')=='1':
        os.environ.update(OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
class Phys(ctypes.Structure):
    _fields_=[('dwLength',ctypes.c_uint32),('dwMemoryLoad',ctypes.c_uint32)]+[(k,ctypes.c_uint64) for k in ('tot','avail','pf','apf','v','av','ext')]
def available():
    if os.name=='nt':
        s=Phys();s.dwLength=ctypes.sizeof(s)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)):raise RuntimeError('mémoire indisponible')
        return int(s.avail//1048576)
    return int(os.sysconf('SC_PAGE_SIZE')*os.sysconf('SC_AVPHYS_PAGES')//1048576)
def stamp():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
def readgpu():
    cmd=['nvidia-smi','-i','0','--query-gpu=temperature.gpu,memory.used,memory.total,utilization.gpu,power.draw,power.limit,fan.speed','--format=csv,noheader,nounits']
    s=sp.check_output(cmd,text=True,timeout=5,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
    a=s.strip().splitlines()[0].split(',')
    v=[float(x.strip()) for x in a[:6]]
    if not all(math.isfinite(z) for z in v):raise ValueError(a)
    if not (5<v[0]<110 and 0<=v[1]<=v[2] and v[2]>0 and v[5]>0):raise ValueError(a)
    try:fan=float(a[6].strip())
    except (ValueError,IndexError):fan=-1
    return (*v,fan,available())
def log(*args):print(stamp(),*args,flush=True)
def stopfile(p,msg):
    p.write_text(msg+' '+stamp(),'utf8')
def lock():
    l=(TMP/'gpu.lock').open('a+b')
    try:
        if os.name=='nt':
            import msvcrt
            l.seek(0);msvcrt.locking(l.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(l,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError:raise SystemExit("Un calcul du studio est déjà en cours.")
    return l
def run(tag,script,args,needed=6200,minutes=42):
    env()
    if not re.fullmatch('[A-Za-z0-9_\\-]{1,60}',tag):raise ValueError('nom de journal')
    s=(ROOT/script).resolve()
    if s.suffix!='.py' or ROOT not in s.parents or not s.is_file():raise ValueError('script absent')
    if STOP.exists():raise SystemExit('STOP présent. Aucun lancement.')
    handle=lock()
    if SLOW.exists():SLOW.unlink()
    if shutil.disk_usage(ROOT).free<4*1024**3:raise SystemExit('volume de travail presque plein')
    t,used,tot,util,p,pmax,fan,ram=readgpu()
    log('Départ',tag,t,'°C, mémoire vidéo libre',tot-used,'Mio, RAM libre',ram,'Mio')
    if tot-used<needed or t>=68 or ram<1680:raise SystemExit('Marges insuffisantes pour ce lot.')
    start=time.monotonic();failures=0;slow=False;pausetime=0;stop0=None;reason='';high=0
    initused=used;peak=t;maxused=used;peakwatts=p;minram=ram;maxutil=util
    prefix=dt.datetime.now().strftime('%Y%m%d-%H%M%S-')+tag
    flags=getattr(sp,'CREATE_NO_WINDOW',0)|getattr(sp,'BELOW_NORMAL_PRIORITY_CLASS',0)
    with (LOG/(prefix+'.csv')).open('w',encoding='utf8',newline='') as fd:
        w=csv.writer(fd);w.writerow(['utc','temp_C','vram_MiB','total_MiB','util_pct','W','limit_W','fan_pct','free_RAM_MiB'])
        w.writerow([stamp(),t,used,tot,util,p,pmax,fan,ram]);fd.flush()
        proc=sp.Popen([sys.executable,'-B','-u',str(s),*args],cwd=str(ROOT),creationflags=flags,stdin=sp.DEVNULL)
        try:
            while proc.poll() is None:
                now=time.monotonic()
                try:
                    row=readgpu();failures=0
                    t,used,tot,util,p,pmax,fan,ram=row;w.writerow([stamp(),*row]);fd.flush()
                    peak=max(peak,t);maxused=max(used,maxused);minram=min(minram,ram);peakwatts=max(p,peakwatts);maxutil=max(maxutil,util)
                except Exception as ex:failures+=1;log('télémétrie',failures,type(ex).__name__)
                high=(high+1 if p>=pmax*.975 else 0)
                if t>=76 or ram<520 or tot-used<220 or failures>=3 or high>=6:
                    reason='arrêt de précaution immédiat';log(reason,'°C',t,'RAM',ram,'libre vidéo',tot-used);proc.terminate();break
                if t>=73.5 or ram<770 or tot-used<430 or STOP.exists() or now-start>minutes*60 or (slow and now-pausetime>120):
                    if stop0 is None:
                        stop0=now;reason='limite de travail ou demande d’arrêt';log(reason)
                        if not STOP.exists():stopfile(STOP,reason)
                    elif now-stop0>8:proc.terminate();break
                if not slow and (t>=69.5 or high>=3):
                    stopfile(SLOW,'Attendre');slow=True;pausetime=now;log('Pause après la prise',t)
                elif slow and t<63 and high==0:
                    if SLOW.exists():SLOW.unlink()
                    slow=False;log('Reprise',t)
                try:proc.wait(timeout=1.6)
                except sp.TimeoutExpired:pass
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=4)
                except sp.TimeoutExpired:proc.kill();proc.wait(timeout=3)
            if SLOW.exists():SLOW.unlink()
            handle.close()
    stats=dict(name=tag,sec=round(time.monotonic()-start,2),exit=proc.returncode,maxTemp=peak,gpuTotalMib=tot,maxUsedGpuMib=maxused,initialUsedGpuMib=initused,peakW=peakwatts,minRamMib=minram,maxUtil=maxutil,why=reason)
    (LOG/(prefix+'.info.json')).write_text(json.dumps(stats,ensure_ascii=False,indent=1),'utf8')
    log('Bilan',stats)
    return proc.returncode or (5 if reason else 0)
def checkpoint():
    if STOP.exists():raise SystemExit('Arrêt demandé')
    while SLOW.exists():
        if STOP.exists():raise SystemExit('Arrêt demandé')
        time.sleep(.8)
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--min',type=int,default=6200)
    parser.add_argument('--duree',type=float,default=42)
    parser.add_argument('tag');parser.add_argument('script');parser.add_argument('args',nargs=argparse.REMAINDER)
    a=parser.parse_args()
    sys.exit(run(a.tag,a.script,a.args,a.min,a.duree))
