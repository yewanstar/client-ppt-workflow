#!/usr/bin/env python3
"""Read native WPS process context or observe stability after a positively verified close.

This does not open/close documents, validate visual quality, or turn an auto-QA
failure into success. Closure must be positively verified using the correct app.
"""
import argparse,hashlib,json,subprocess,time
from pathlib import Path

def native_pids():
    run=subprocess.run(['/usr/bin/pgrep','-x','wpsoffice'],text=True,capture_output=True)
    if run.returncode==1 and not run.stderr.strip():return []
    if run.returncode:raise ValueError('进程读取受限或失败，不能推断没有WPS；在允许范围核查实际实例。')
    return sorted(run.stdout.split())

def inspect():
    pids=native_pids();apps=[]
    for pid in pids:
        line=subprocess.check_output(['/bin/ps','-p',pid,'-o','comm='],text=True).strip()
        apps.append({'pid':pid,'executable':line,'appPath':line.split('/Contents/MacOS/')[0]if'/Contents/MacOS/'in line else None})
    return {'instances':apps,'multipleNativeInstances':len(apps)>1,'automaticTargetNeedsInstanceCheck':len(apps)>1,'documentStateNotInferred':True}

def observe(read_pids=native_pids,now=time.monotonic,sleep=time.sleep):
    first=read_pids()
    if not first:raise ValueError('未确认WPS原生进程，不能报告稳定。')
    start=now()
    while now()-start<45:
        sleep(min(3,45-(now()-start)))
        if read_pids()!=first:raise ValueError('WPS进程退出或重启，45秒稳定性不通过。')
    return {'nativePids':first,'postCloseStableMs':round((now()-start)*1000),'stabilityPassed':True,'documentClosureNotVerifiedByThisScript':True}

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--inspect',action='store_true');p.add_argument('--source',type=Path);p.add_argument('--qa-copy',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
    try:
        if a.inspect:result=inspect()
        else:
            if not a.source or not a.qa_copy:raise ValueError('稳定性补验需要交付文件和实际QA副本。')
            before=sha(a.source)
            if before!=sha(a.qa_copy):raise ValueError('交付文件与实际QA副本不一致。')
            result=observe()
            if sha(a.source)!=before:raise ValueError('观察期间交付文件变化。')
            result.update(sourceEqualsQaCopy=True,sourceUnchangedDuringObservation=True,sourceSha256=before)
        if a.output:a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
        print(json.dumps(result,ensure_ascii=False))
    except (OSError,ValueError,subprocess.SubprocessError)as e:p.exit(1,str(e)+'\n')
