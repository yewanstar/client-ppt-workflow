#!/usr/bin/env python3
"""Render a WPS-exported PDF using an already available non-GUI renderer."""
import argparse
import hashlib
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

def render(source, output, max_dimension=1400):
    if not importlib.util.find_spec('PIL'):raise ValueError('当前环境缺少Pillow解码验证；请使用已有文档运行环境，不盲目安装或假称预览有效。')
    output.mkdir(parents=True,exist_ok=True)
    prefix='page-'+hashlib.sha256(source.read_bytes()).hexdigest()[:10]
    poppler=shutil.which('pdftoppm')
    if poppler:
        subprocess.run([poppler,'-png','-scale-to',str(max_dimension),str(source),str(output/prefix)],check=True,capture_output=True)
        engine='pdftoppm'
    elif importlib.util.find_spec('fitz'):
        import fitz
        with fitz.open(source)as doc:
            for i,page in enumerate(doc):
                factor=max_dimension/max(page.rect.width,page.rect.height)
                page.get_pixmap(matrix=fitz.Matrix(factor,factor)).save(output/f'{prefix}-{i+1}.png')
        engine='PyMuPDF'
    else:raise ValueError('当前运行环境没有可用PDF预览器；使用已安装Poppler或已验证PyMuPDF环境，不盲目导入缺失依赖，不替换Office转换工具。')
    files=sorted(output.glob(prefix+'-*.png'))
    if not files:raise ValueError('未生成有效预览。')
    from PIL import Image
    for file in files:
        with Image.open(file)as im:im.verify()
    return {'engine':engine,'files':[str(x.resolve())for x in files],'imagesDecoded':True,'officeConversionPerformed':False}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--output',required=True,type=Path);p.add_argument('--max-dimension',type=int,default=1400);a=p.parse_args()
    try:result=render(a.source,a.output,a.max_dimension)
    except (OSError,ValueError,subprocess.SubprocessError)as e:p.exit(1,str(e)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))
