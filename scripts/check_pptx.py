#!/usr/bin/env python3
"""Check slide count, actual text, size, XML and internal references; WPS checks rendering separately."""
import argparse,collections,json,posixpath,zipfile
from pathlib import Path
from xml.etree import ElementTree as E
from build_pptx import load_input,em

def check(manifest,pptx):
    from pptx import Presentation
    _,_,frames,canvas=load_input(manifest);p=Path(pptx).expanduser().resolve();pres=Presentation(p);issues=[];texts=0;objects=0
    if len(frames)!=len(pres.slides):issues.append({'type':'slide_count','expected':len(frames),'actual':len(pres.slides)})
    if [pres.slide_width,pres.slide_height]!=[em(v) for v in canvas]:issues.append({'type':'canvas_size'})
    for i,(f,slide) in enumerate(zip(frames,pres.slides),1):
        expected=collections.Counter(n['text'] for n in f['elements'] if n['t']=='TEXT' and n['text'])
        actual=collections.Counter(n.text for n in slide.shapes if n.has_text_frame and n.text)
        if expected!=actual:issues.append({'type':'text','page':i,'missing':list((expected-actual).elements()),'added':list((actual-expected).elements())})
        texts+=sum(actual.values());objects+=len(slide.shapes)
    with zipfile.ZipFile(p) as z:
        names=set(z.namelist())
        for name in names:
            if name.endswith('.xml') or name.endswith('.rels'):E.fromstring(z.read(name))
            if name.endswith('.rels'):
                base=posixpath.dirname(posixpath.dirname(name))
                for r in E.fromstring(z.read(name)):
                    if r.get('TargetMode')=='External':continue
                    target=posixpath.normpath(posixpath.join(base,r.get('Target')))
                    if target not in names:issues.append({'type':'missing_resource','relationship':name,'target':target})
    return {'file':str(p),'slides':len(pres.slides),'editableTextboxes':texts,'objects':objects,'issues':issues,'staticPassed':not issues}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',required=True);p.add_argument('--pptx',required=True);a=p.parse_args()
    try:result=check(a.manifest,a.pptx)
    except (OSError,ValueError,ImportError,E.ParseError,zipfile.BadZipFile) as e:p.exit(1,'Check failed: '+str(e)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if result['issues']:raise SystemExit(1)

if __name__=='__main__':main()
