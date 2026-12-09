#!/usr/bin/env python3
"""Decode saved Figma tool results and image blocks without assuming success."""
import argparse
import base64
import io
import json
from pathlib import Path

def read_payload(path):
    raw=path.read_text(encoding='utf-8')
    try:payload=json.loads(raw)
    except json.JSONDecodeError as e:raise ValueError('输入不是工具结果JSON；先检查工具错误，不直接解析错误文本。')from e
    if isinstance(payload,dict)and(payload.get('isError')or payload.get('error_code')):
        messages=[c.get('text','')for c in payload.get('content',[])if c.get('type')=='text']
        raise ValueError('Figma工具未成功：'+' '.join(messages)[:1000])
    return payload

def decode_result(payload):
    if not isinstance(payload,dict)or 'content'not in payload:return payload
    for block in payload['content']:
        if block.get('type')!='text':continue
        value=block.get('text','').strip()
        if value.startswith(('Error:','SyntaxError:','Return value exceeds','tool call error:')):raise ValueError('Figma返回错误：'+value[:1000])
        try:return json.loads(value)
        except json.JSONDecodeError:continue
    if payload.get('structuredContent')is not None:return payload['structuredContent']
    raise ValueError('没有可解析的成功结果；先查看真实工具返回。')

def save_image(payload, output):
    from PIL import Image
    for block in payload.get('content',[]):
        if block.get('type')!='image':continue
        data=base64.b64decode(block['data'],validate=True)
        with Image.open(io.BytesIO(data))as im:
            im.verify()
        output.parent.mkdir(parents=True,exist_ok=True);output.write_bytes(data)
        return {'output':str(output.resolve()),'bytes':len(data),'imageDecoded':True}
    raise ValueError('未收到直接图像块。URL先按当前工具协议下载并验证；路径不可用时再使用允许的图像返回方式。')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('operation',choices=['result','image']);p.add_argument('input',type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    try:
        if a.input.resolve()==a.output.resolve():raise ValueError('不覆盖输入结果文件。')
        value=read_payload(a.input)
        if a.operation=='result':
            result=decode_result(value);a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');summary={'output':str(a.output.resolve()),'parsed':True}
        else:summary=save_image(value,a.output)
    except (OSError,ValueError,KeyError)as e:p.exit(1,str(e)+'\n')
    print(json.dumps(summary,ensure_ascii=False))
