#!/usr/bin/env python3
"""Rebuild serialized Figma Design objects as editable PPTX. No Office application is launched."""
from pathlib import Path
import json,math,re,zipfile,copy,argparse,io,posixpath
import xml.etree.ElementTree as E
ROOT=Path(__file__).resolve().parent
SKILL=ROOT.parent
NS={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships','rel':'http://schemas.openxmlformats.org/package/2006/relationships','ct':'http://schemas.openxmlformats.org/package/2006/content-types'}
for k,v in NS.items():E.register_namespace(k,v)
def tag(k):a,b=k.split(':');return '{'+NS[a]+'}'+b
def sub(p,k,**at):return E.SubElement(p,tag(k),{a:str(b) for a,b in at.items()})
def xml(p):return E.tostring(p,encoding='utf-8',xml_declaration=True)
EMU=9525
def em(v):return int(round(v*EMU))
def color(p,c,alpha=1):
    if isinstance(c,list):c=''.join(f'{max(0,min(255,round(v*255))):02X}' for v in c)
    q=sub(p,'a:srgbClr',val=c)
    if alpha<.9999:sub(q,'a:alpha',val=max(0,round(alpha*100000)))
    return q
def fill(parent,paints,opacity=1):
    if not paints:sub(parent,'a:noFill');return
    p=paints[0];a=p.get('a',1)*opacity
    if p['t']=='s':color(sub(parent,'a:solidFill'),p['c'],a)
    elif p['t']=='g':
        g=sub(parent,'a:gradFill',rotWithShape=1);lst=sub(g,'a:gsLst')
        for s in p['stops']:color(sub(lst,'a:gs',pos=round(s['p']*100000)),s['c'],s.get('a',1)*a)
        m=p['transform'];angle=(math.degrees(math.atan2(m[0][1],m[0][0]))+360)%360
        sub(g,'a:lin',ang=round(angle*60000),scaled=1)
    else:sub(parent,'a:noFill')
def line(parent,z):
    l=sub(parent,'a:ln',w=max(1,em(z.get('sw',1))),cap={'NONE':'flat','ROUND':'rnd','SQUARE':'sq'}.get(z.get('cap'),'flat'),cmpd='sng',algn='ctr')
    fill(l,z.get('stroke',[]),z.get('o',1));sub(l,'a:round')
    if z.get('dash'):
        ds=sub(l,'a:custDash');v=z['dash'];v=v if len(v)%2==0 else v+v
        for j in range(0,len(v),2):sub(ds,'a:ds',d=round(v[j]/max(z.get('sw',1),.1)*100000),sp=round(v[j+1]/max(z.get('sw',1),.1)*100000))
def effects(parent,fx,opacity=1):
    if not fx:return
    l=sub(parent,'a:effectLst')
    for e in fx:
        dx=e.get('dx',e.get('offset',{}).get('x',0));dy=e.get('dy',e.get('offset',{}).get('y',0));rad=e.get('r',e.get('radius',0));c=e.get('c',e.get('color',{}))
        q=sub(l,'a:outerShdw',blurRad=max(0,em(rad)),dist=max(0,em(math.hypot(dx,dy))),dir=round((math.degrees(math.atan2(dy,dx))+360)%360*60000),algn='ctr',rotWithShape=0)
        color(q,[c.get('r',0),c.get('g',0),c.get('b',0)],c.get('a',1)*opacity)
def xform(parent,x,y,w,h,rot=0):
    q=sub(parent,'a:xfrm',**({'rot':round(rot*60000)} if abs(rot)>.001 else {}));sub(q,'a:off',x=em(x),y=em(y));sub(q,'a:ext',cx=max(1,em(w)),cy=max(1,em(h)))
def move(path,k,*pts):
    q=sub(path,'a:'+k)
    for x,y in pts:sub(q,'a:pt',x=int(round(x)),y=int(round(y)))
def rectgeom(parent,w,h,radii=None,ellipse=False):
    if ellipse:sub(sub(parent,'a:prstGeom',prst='ellipse'),'a:avLst');return
    if not radii or not any(radii):sub(sub(parent,'a:prstGeom',prst='rect'),'a:avLst');return
    g=sub(parent,'a:custGeom');sub(g,'a:avLst');sub(g,'a:gdLst');sub(g,'a:ahLst');sub(g,'a:cxnLst');sub(g,'a:rect',l=0,t=0,r='r',b='b');pl=sub(g,'a:pathLst')
    w,h=max(1,em(w)),max(1,em(h));tl,tr,br,bl=[min(em(v),w/2,h/2) for v in radii];k=.552284749831
    p=sub(pl,'a:path',w=w,h=h);move(p,'moveTo',(tl,0));move(p,'lnTo',(w-tr,0));move(p,'cubicBezTo',(w-tr+k*tr,0),(w,tr-k*tr),(w,tr));move(p,'lnTo',(w,h-br));move(p,'cubicBezTo',(w,h-br+k*br),(w-br+k*br,h),(w-br,h));move(p,'lnTo',(bl,h));move(p,'cubicBezTo',(bl-k*bl,h),(0,h-bl+k*bl),(0,h-bl));move(p,'lnTo',(0,tl));move(p,'cubicBezTo',(0,tl-k*tl),(tl-k*tl,0),(tl,0));sub(p,'a:close')
def vectorgeom(parent,z):
    g=sub(parent,'a:custGeom');sub(g,'a:avLst');sub(g,'a:gdLst');sub(g,'a:ahLst');sub(g,'a:cxnLst');sub(g,'a:rect',l=0,t=0,r='r',b='b');pl=sub(g,'a:pathLst')
    for path in z['paths']:
        p=sub(pl,'a:path',w=max(1,em(z['w'])),h=max(1,em(z['h'])),fill='norm' if z['fill'] else 'none',stroke=1 if z['stroke'] else 0)
        toks=re.findall(r'[MLCQHVZmlcqhvz]|[-+]?(?:\d*\.)?\d+(?:[eE][-+]?\d+)?',path['data']);i=0;cmd=None;last=(0,0)
        while i<len(toks):
            if toks[i].isalpha():cmd=toks[i];i+=1
            if cmd in ['Z','z']:sub(p,'a:close');cmd=None;continue
            count={'M':2,'L':2,'C':6,'Q':4,'H':1,'V':1}[cmd.upper()];nums=[float(v) for v in toks[i:i+count]];i+=count
            if cmd.upper()=='H':pts=[(nums[0],last[1])]
            elif cmd.upper()=='V':pts=[(last[0],nums[0])]
            else:pts=list(zip(nums[::2],nums[1::2]))
            if cmd.islower():pts=[(a+last[0],b+last[1]) for a,b in pts]
            name={'M':'moveTo','L':'lnTo','C':'cubicBezTo','Q':'quadBezTo','H':'lnTo','V':'lnTo'}[cmd.upper()];move(p,name,*[(em(a),em(b)) for a,b in pts]);last=pts[-1]
            if cmd.upper()=='M':cmd='l' if cmd.islower() else 'L'
def nv(parent,kind,sid,name,text=False):
    q=sub(parent,'p:'+kind);sub(q,'p:cNvPr',id=sid,name=name);sub(q,'p:cNvSpPr' if kind=='nvSpPr' else 'p:cNvPicPr',**({'txBox':1} if text else {}));sub(q,'p:nvPr')
def fontprops(parent,z,tagname='a:rPr'):
    st=z.get('font',{}).get('style','Regular');bold='Bold' in st
    q=sub(parent,tagname,lang='zh-CN',altLang='en-US',sz=round(z['size']*75),b=1 if bold else 0,dirty=0)
    ls=z.get('ls',{});v=ls.get('value',0)
    if v:q.set('spc',str(round((v if ls.get('unit')=='PIXELS' else z['size']*v/100)*75)))
    fill(q,z.get('fill',[]),z.get('o',1))
    for k in ['latin','ea','cs']:sub(q,'a:'+k,typeface=z.get('font',{}).get('family','Noto Sans SC'))
    return q
def textbox(tree,z,sid):
    s=sub(tree,'p:sp');nv(s,'nvSpPr',sid,z['n'],True);sp=sub(s,'p:spPr');xform(sp,z['x'],z['y'],z['w'],z['h'],z['rot']);rectgeom(sp,z['w'],z['h']);sub(sp,'a:noFill');sub(sub(sp,'a:ln'),'a:noFill')
    tx=sub(s,'p:txBody');body=sub(tx,'a:bodyPr',wrap='square',lIns=0,tIns=0,rIns=0,bIns=0,anchor='t',vertOverflow='overflow',horzOverflow='overflow');sub(body,'a:noAutofit');sub(tx,'a:lstStyle')
    for text in z['text'].split('\n'):
        p=sub(tx,'a:p');pp=sub(p,'a:pPr',algn={'LEFT':'l','CENTER':'ctr','RIGHT':'r','JUSTIFIED':'just'}.get(z.get('align'),'l'),fontAlgn='base')
        lh=z.get('lh',{});spacing=z['size']*(lh.get('value',122)/100 if lh.get('unit')=='PERCENT' else 1.22) if lh.get('unit')!='PIXELS' else lh['value']
        sub(sub(pp,'a:lnSpc'),'a:spcPts',val=round(spacing*75));sub(sub(pp,'a:spcBef'),'a:spcPts',val=0);sub(sub(pp,'a:spcAft'),'a:spcPts',val=0)
        sub(pp,'a:buNone');fontprops(pp,z,'a:defRPr')
        r=sub(p,'a:r');fontprops(r,z);t=sub(r,'a:t');t.set('{http://www.w3.org/XML/1998/namespace}space','preserve');t.text=text
        sub(p,'a:endParaRPr',lang='zh-CN',sz=round(z['size']*75))
    return s
def bounds(z):
    x,y,w,h=z['x'],z['y'],z['w'],z['h'];c=z.get('clip')
    if c:
        xx,yy=max(x,c[0]),max(y,c[1]);rr,bb=min(x+w,c[0]+c[2]),min(y+h,c[1]+c[3]);return xx,yy,max(0,rr-xx),max(0,bb-yy)
    return x,y,w,h
def clipping(z,containers):
    x,y,w,h=bounds(z);r=[z.get('r',0)]*4;fx=z.get('fx',[])
    for c in containers:
        if x>=c['x']-.1 and y>=c['y']-.1 and x+w<=c['x']+c['w']+.1 and y+h<=c['y']+c['h']+.1:
            left=abs(x-c['x'])<.1;right=abs(x+w-c['x']-c['w'])<.1;top=abs(y-c['y'])<.1;bottom=abs(y+h-c['y']-c['h'])<.1
            for i,v in enumerate([left and top,right and top,right and bottom,left and bottom]):
                if v:r[i]=max(r[i],c['r'])
            if c.get('empty') and left and right and top and bottom:fx=c.get('fx',fx)
    return (x,y,w,h),r,fx

def load_input(manifest_path):
    path=Path(manifest_path).expanduser().resolve();base=path.parent;m=json.loads(path.read_text())
    if 'frames_file' in m:frames=json.loads((base/m['frames_file']).read_text())
    else:
        frames=[]
        for item in m.get('slides',[]):
            if isinstance(item,str):frames.append(json.loads((base/item).read_text()))
            elif 'data' in item:frames.append(item['data'])
            else:frames.append(json.loads((base/item['file']).read_text()))
    if not frames:raise ValueError('No slide data in manifest.')
    canvas=m.get('canvas',[frames[0]['width'],frames[0]['height']])
    for f in frames:
        if [f['width'],f['height']]!=canvas:raise ValueError('Normalize every frame to the same canvas before export.')
        if f.get('unsupported'):raise ValueError('Map unsupported nodes first: '+json.dumps(f['unsupported'],ensure_ascii=False))
    return m,base,frames,canvas

def read_asset(base,asset):
    if isinstance(asset,str):return (base/asset).read_bytes(),Path(asset).suffix.lower().lstrip('.')
    if 'package' in asset:
        with zipfile.ZipFile(base/asset['package']) as z:return z.read(asset['member']),Path(asset['member']).suffix.lower().lstrip('.')
    p=base/asset['file'];return p.read_bytes(),p.suffix.lower().lstrip('.')

def mapped_image(z,size):
    """Map FIT/FILL through the original node and parent clip without stretching pixels."""
    if z['w']<=0 or z['h']<=0:return z
    mode=next(q for q in z['fill'] if q['t']=='i').get('mode','FILL')
    if mode not in ['FILL','FIT']:raise ValueError('Unsupported raster transform: '+mode)
    w,h=size;factor=(min if mode=='FIT' else max)(z['w']/w,z['h']/h)
    result=copy.deepcopy(z);result.update(x=z['x']+(z['w']-w*factor)/2,y=z['y']+(z['h']-h*factor)/2,w=w*factor,h=h*factor)
    c=z.get('clip',[z['x'],z['y'],z['w'],z['h']]);x=max(c[0],z['x']);y=max(c[1],z['y']);right=min(c[0]+c[2],z['x']+z['w']);bottom=min(c[1]+c[3],z['y']+z['h'])
    result['clip']=[x,y,max(0,right-x),max(0,bottom-y)];return result

def attach_fonts(files,presentation,relations,font_path,used_families):
    if not font_path:return []
    with zipfile.ZipFile(font_path) as z:
        src=E.fromstring(z.read('ppt/presentation.xml'));src_rels=E.fromstring(z.read('ppt/_rels/presentation.xml.rels'));lookup={n.get('Id'):n for n in src_rels};source=src.find('p:embeddedFontLst',NS)
        if source is None:raise ValueError('The font package contains no embedded fonts.')
        listing=E.Element(tag('p:embeddedFontLst'));families=[];index=0
        for entry in source:
            family=entry.find('p:font',NS).get('typeface')
            if family not in used_families:continue
            new=copy.deepcopy(entry);families.append(family)
            for child in new:
                rid=child.get(tag('r:id'))
                if rid is None:continue
                index+=1;target=lookup[rid].get('Target');data=z.read(posixpath.normpath(posixpath.join('ppt',target)));dest=f'fonts/embedded-{index}.fntdata';newid=f'rIdEmbeddedFont{index}';child.set(tag('r:id'),newid);files['ppt/'+dest]=data;sub(relations,'rel:Relationship',Id=newid,Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/font',Target=dest)
            listing.append(new)
        if set(used_families)-set(families):raise ValueError('Font embedding missing for '+', '.join(sorted(set(used_families)-set(families)))+'. Supply font_package or explicitly use --no-embed-fonts.')
        pos=next((j for j,n in enumerate(presentation) if n.tag in [tag('p:defaultTextStyle'),tag('p:extLst')]),len(presentation));presentation.insert(pos,listing);presentation.set('embedTrueTypeFonts','1');presentation.set('saveSubsetFonts','0');return families

def build(manifest_path,output,no_embed_fonts=False):
    from pptx import Presentation
    from PIL import Image
    m,base,frames,canvas=load_input(manifest_path);output=Path(output).expanduser().resolve();output.parent.mkdir(parents=True,exist_ok=True)
    if output.suffix.lower()!='.pptx':raise ValueError('Output must use .pptx extension.')
    if output==Path(manifest_path).resolve():raise ValueError('Output must not replace manifest.')
    if m.get('font_package') and output==(base/m['font_package']).resolve():raise ValueError('Do not overwrite the input font package.')
    if any(isinstance(a,dict) and a.get('package') and output==(base/a['package']).resolve() for a in m.get('assets',{}).values()):raise ValueError('Do not overwrite an input asset package.')
    pres=Presentation();pres.slide_width=em(canvas[0]);pres.slide_height=em(canvas[1]);pres.core_properties.title=m.get('name','客户汇报')
    for _ in frames:pres.slides.add_slide(pres.slide_layouts[6])
    raw=io.BytesIO();pres.save(raw)
    with zipfile.ZipFile(raw) as z:files={n:z.read(n) for n in z.namelist() if not n.endswith('/')}
    ct=E.fromstring(files['[Content_Types].xml'])
    for ext,typ in [('png','image/png'),('jpeg','image/jpeg'),('jpg','image/jpeg'),('fntdata','application/x-fontdata')]:
        if not any(n.get('Extension')==ext for n in ct):sub(ct,'ct:Default',Extension=ext,ContentType=typ)
    used_hashes={q['hash'] for f in frames for e in f['elements'] for q in e.get('fill',[]) if q['t']=='i'}
    image_names={};sizes={}
    for idx,h in enumerate(sorted(used_hashes),1):
        if h not in m.get('assets',{}):raise ValueError('Missing image asset '+h)
        data,ext=read_asset(base,m['assets'][h])
        if ext not in ['png','jpeg','jpg']:raise ValueError('Provide PNG/JPEG for raster assets.')
        with Image.open(io.BytesIO(data)) as image:sizes[h]=image.size
        name=f'image-{idx}.{ext}';files['ppt/media/'+name]=data;image_names[h]=name
    rel_type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/';stats=[]
    for i,f in enumerate(frames,1):
        root=E.fromstring(files[f'ppt/slides/slide{i}.xml']);tree=root.find('p:cSld/p:spTree',NS)
        for n in list(tree):
            if n.tag not in [tag('p:nvGrpSpPr'),tag('p:grpSpPr')]:tree.remove(n)
        rel_path=f'ppt/slides/_rels/slide{i}.xml.rels';relations=E.fromstring(files[rel_path]);counts={'textboxes':0,'nativeShapes':0,'sourceImages':0}
        for k,z in enumerate(f['elements'],2):
            if z['t']=='TEXT':textbox(tree,z,k);counts['textboxes']+=1;continue
            image=next((q for q in z.get('fill',[]) if q['t']=='i'),None)
            if image:
                original=z;z=mapped_image(z,sizes[image['hash']]);(x,y,w,h),rads,fx=clipping(z,f.get('clips',[]))
                if w<=0 or h<=0:continue
                shape=sub(tree,'p:pic');nv(shape,'nvPicPr',k,z['n']);bf=sub(shape,'p:blipFill');rid='rIdImage'+str(k);bl=sub(bf,'a:blip');bl.set(tag('r:embed'),rid)
                alpha=z.get('o',1)*image.get('a',1)
                if alpha<.9999:sub(bl,'a:alphaModFix',amt=round(alpha*100000))
                margins=[(x-z['x'])/z['w'],(y-z['y'])/z['h'],(z['x']+z['w']-x-w)/z['w'],(z['y']+z['h']-y-h)/z['h']]
                sub(bf,'a:srcRect',**{key:max(0,min(100000,round(value*100000))) for key,value in zip(['l','t','r','b'],margins)});sub(sub(bf,'a:stretch'),'a:fillRect');sp=sub(shape,'p:spPr');xform(sp,x,y,w,h,z.get('rot',0));rectgeom(sp,w,h,rads);effects(sp,fx,z.get('o',1));sub(relations,'rel:Relationship',Id=rid,Type=rel_type+'image',Target='../media/'+image_names[image['hash']]);counts['sourceImages']+=1
            else:
                shape=sub(tree,'p:sp');nv(shape,'nvSpPr',k,z['n']);sp=sub(shape,'p:spPr');xform(sp,z['x'],z['y'],z['w'],z['h'],z.get('rot',0))
                if z['t']=='VECTOR':vectorgeom(sp,z)
                else:
                    _,radii,_=clipping(z,f.get('clips',[]));rectgeom(sp,z['w'],z['h'],radii,z['t']=='ELLIPSE')
                fill(sp,z.get('fill',[]),z.get('o',1));line(sp,z);effects(sp,z.get('fx',[]),z.get('o',1));counts['nativeShapes']+=1
        files[f'ppt/slides/slide{i}.xml']=xml(root);files[rel_path]=xml(relations);stats.append({'page':i,'title':f.get('name',''),**counts})
    presentation=E.fromstring(files['ppt/presentation.xml']);relations=E.fromstring(files['ppt/_rels/presentation.xml.rels']);families={e['font']['family'] for f in frames for e in f['elements'] if e['t']=='TEXT'}
    font_path=None if no_embed_fonts else (base/m['font_package'] if m.get('font_package') else None)
    embedded=attach_fonts(files,presentation,relations,font_path,families);files['ppt/presentation.xml']=xml(presentation);files['ppt/_rels/presentation.xml.rels']=xml(relations)
    for name in list(files):
        if name.startswith('ppt/theme/') and name.endswith('.xml'):
            rt=E.fromstring(files[name])
            for node in rt.iter():
                if node.tag in [tag('a:latin'),tag('a:ea'),tag('a:cs'),tag('a:font')] and 'typeface' in node.attrib:node.set('typeface',sorted(families)[0])
            files[name]=xml(rt)
    E.register_namespace('',NS['ct']);files['[Content_Types].xml']=xml(ct)
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,data in files.items():z.writestr(name,data)
    return {'output':str(output),'slides':len(frames),'editableTextboxes':sum(v['textboxes'] for v in stats),'nativeShapes':sum(v['nativeShapes'] for v in stats),'embeddedFonts':embedded,'bytes':output.stat().st_size,'pages':stats}

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--manifest',required=True);parser.add_argument('--output',required=True);parser.add_argument('--no-embed-fonts',action='store_true');args=parser.parse_args()
    try:result=build(args.manifest,args.output,args.no_embed_fonts)
    except (OSError,ValueError,KeyError,ImportError,zipfile.BadZipFile) as exc:parser.exit(1,f'Build failed: {exc}\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
