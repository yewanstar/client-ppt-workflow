#!/usr/bin/env python3
"""Search the full personal material and experience indexes without loading all payloads."""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def terms(query):
    words = re.findall(r'[a-z0-9_-]+|[\u3400-\u9fff]+', query.lower())
    out = set(words)
    for word in words:
        if re.fullmatch(r'[\u3400-\u9fff]{4,}', word):
            out.update(word[i:i+2] for i in range(len(word)-1))
    return sorted(out, key=lambda x: (-len(x), x))

def score(row, words):
    title = str(row.get('title', '')).lower()
    tags = ' '.join(str(v) for k in ['topics','keywords','usages','relations','styles'] for v in row.get(k, [])).lower()
    body = ' '.join(str(row.get(k, '')) for k in ['id','originalName','note','sourceName']).lower()
    hits = [w for w in words if w in title or w in tags or w in body]
    value = sum(7 if w in title else 4 if w in tags else 1 for w in hits)
    if row.get('semanticCaution') and any(w.lower() in words for w in row.get('cautionTerms', [])):
        value -= 10
    return value, hits

def search(query, kind='all', limit=8, all_records=False):
    library = json.loads((ROOT/'assets/material-library/catalog.json').read_text())
    experience = json.loads((ROOT/'references/experience-index.json').read_text())['entries']
    words = terms(query)
    result = {'query':query, 'available':{'materials':library['assetCount'],'nativeGroups':library['nativeGroupCount'],'experienceEntries':len(experience)},
              'fixedRequirements':[str(ROOT/x['path']) for x in experience if x.get('always')]}
    for name, data in [('materials',library['records']),('experience',experience)]:
        if kind not in ['all',name]:continue
        ranked=[]
        for row in data:
            value,hits=score(row,words)
            if all_records or (words and value>0):ranked.append((value,row,hits))
        ranked.sort(key=lambda x:(-x[0],x[1]['id']))
        matches=[]
        for value,row,hits in (ranked if all_records else ranked[:limit]):
            if name=='experience':
                matches.append({'id':row['id'],'title':row['title'],'path':str(ROOT/row['path']),'matched':hits})
            else:
                out={k:row[k] for k in ['id','title','type','figmaUrl','semanticCaution','mediaIsPreviewOnly','sourceName'] if k in row}
                out['matched']=hits
                for key in ['localPath','previewPath']:
                    if row.get(key):out[key]=str(ROOT/row[key])
                if row.get('note'):out['note']=row['note'][:160]
                matches.append(out)
        result[name]=matches
    if not words and not all_records:result['hint']='提供主题／关系／问题关键词检索；--all才列出完整索引。选用前看实际图形及适用条件。'
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--query',default='')
    p.add_argument('--kind',choices=['all','materials','experience'],default='all')
    p.add_argument('--limit',type=int,default=8)
    p.add_argument('--all',action='store_true',dest='all_records')
    a=p.parse_args()
    if a.limit<1:p.error('--limit必须为正数')
    print(json.dumps(search(a.query,a.kind,a.limit,a.all_records),ensure_ascii=False,indent=2))
