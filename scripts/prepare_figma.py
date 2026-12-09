#!/usr/bin/env python3
"""Syntax-check and size a Figma script locally; never calls Figma or approves work."""
import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent

def prepare(source, output, with_safety=False, max_chars=50000):
    code=source.read_text(encoding='utf-8')
    if with_safety:code=(ROOT/'scripts/figma_safe.js').read_text()+'\n'+code
    units=len(code.encode('utf-16-le'))//2
    if units>max_chars:raise ValueError('提交代码超过当前配置字符上限；只带本页素材或缩小批次，不能截断代码。')
    node=shutil.which('node')
    if not node:raise ValueError('未找到用于本地语法检查的Node；不要把未检查的代码称为已通过。')
    with tempfile.TemporaryDirectory(prefix='client-ppt-syntax-')as folder:
        probe=Path(folder)/'probe.mjs'
        probe.write_text('async function probe(){\n'+code+'\n}\n')
        run=subprocess.run([node,'--check',str(probe)],text=True,capture_output=True)
        if run.returncode:raise ValueError('Figma脚本语法未通过：\n'+run.stderr[:1800])
    if output.resolve()==source.resolve():raise ValueError('请保存为独立提交文件，不覆盖输入脚本。')
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(code,encoding='utf-8')
    return {'output':str(output.resolve()),'codeChars':units,'utf8Bytes':len(code.encode()),'syntaxChecked':True,'figmaCalled':False}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--with-safety',action='store_true');p.add_argument('--max-code-chars',type=int,default=50000)
    a=p.parse_args()
    try:result=prepare(a.source,a.output,a.with_safety,a.max_code_chars)
    except (OSError,ValueError)as e:p.exit(1,str(e)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))
