#!/usr/bin/env python3
"""prompt 保真检查：`prompt` 是否只是 `prompt_source` 的「槽位替换」版本。

为什么需要它：2026-12 ST0390 首采把「成图优先」用到了 prompt 上 —— 源原文 208 字被重写成
700 字（3.4 倍）、7 个分节、46 处原文没有的语义、21 个片段里 19 个被改写。人工自检挡不住
（看着都"挺专业"），只能靠机器比对原文。

判据（一句话）：把 `prompt` 里每个 `{槽位}` 换成它的 `value`，应当能**完整匹配** `prompt_source`。

- 槽位没有 value 时用通配（否则 388 条老数据的留空槽位会把检查全打红），
  但它两侧的字面文本仍必须逐个对上 —— 加一句话、删一句话、改一个词都会被抓住。
- 比较前把连续空白（含换行）折叠成单个空格：容忍「行内换行 vs 空格」这类排版差异，
  以及 value 被 trim 掉的行尾空格（ST0390 的 `"Design "`）。

用法：
    python3 scripts/check_prompt_fidelity.py            # 只报告（有差异也 exit 0？→ 不，见下）
    python3 scripts/check_prompt_fidelity.py --strict   # 有差异即 exit 1（CI 用）
    python3 scripts/check_prompt_fidelity.py --all      # 列出每个已留档风格的结论

退出码：--strict 下有差异 → 1；否则 0。未留档的只统计，不算失败（存量不回填）。
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PH_RE = re.compile(r'\{([^{}\n]{1,40})\}')


def norm(text: str) -> str:
    return re.sub(r'\s+', ' ', str(text or '')).strip()


def squash(text: str) -> str:
    """去掉全部空白。用于二次比对：只差空白（行尾空格、换行 vs 空格）不算改写。"""
    return re.sub(r'\s+', '', str(text or ''))


def value_map(data: dict) -> dict:
    """占位符名 → value（经 variables 的 kv_var → style_var 索引）。"""
    out = {}
    for v in (data.get('variables') or []):
        if not isinstance(v, dict):
            continue
        raw = str(v.get('style_var') or '').strip()
        name = raw[1:-1].strip() if raw.startswith('{') and raw.endswith('}') else raw.strip('{}').strip()
        val = str(v.get('value') or '').strip()
        if name and val:
            out[name] = val
    return out


def build_pattern(prompt: str, values: dict, compact: bool = False):
    """把 prompt 编译成正则：槽位有 value 就锚成字面量，没有就通配。"""
    fix = squash if compact else norm
    parts = []
    pos = 0
    wild = 0
    for m in PH_RE.finditer(prompt):
        parts.append(re.escape(fix(prompt[pos:m.start()])))
        name = m.group(1).strip()
        val = values.get(name)
        if val:
            parts.append(re.escape(fix(val)))
        else:
            parts.append('.*?')
            wild += 1
        pos = m.end()
    parts.append(re.escape(fix(prompt[pos:])))
    return re.compile('^' + ''.join(parts) + '$', re.S), wild


def first_diff(a: str, b: str) -> str:
    """给出第一处差异的上下文，方便定位。"""
    n = min(len(a), len(b))
    i = 0
    while i < n and a[i] == b[i]:
        i += 1
    lo = max(0, i - 24)
    return '…%s【此处开始不同】%s…' % (a[lo:i], a[i:i + 40]) if i < n else '长度不同'


def check_one(path: str):
    """返回 dict：filed / has_source / ok / reason / ratio。"""
    rel = os.path.relpath(path, ROOT)
    try:
        with open(path, encoding='utf-8') as fh:
            data = yaml.safe_load(fh) or {}
    except Exception as exc:  # noqa: BLE001
        return {'rel': rel, 'ok': False, 'reason': 'YAML 解析失败: %s' % exc}

    if not isinstance(data, dict):
        return {'rel': rel, 'ok': True, 'has_source': False}

    source = str(data.get('prompt_source') or '').strip()
    prompt = str(data.get('prompt') or '').strip()
    if not source:
        return {'rel': rel, 'ok': True, 'has_source': False}

    src = norm(source)
    pat = norm(prompt)
    if not pat:
        return {'rel': rel, 'ok': False, 'has_source': True, 'reason': 'prompt 为空'}

    values = value_map(data)
    ratio = round(len(pat) / len(src), 3) if src else 0
    regex, wild = build_pattern(pat, values)
    if regex.match(src):
        return {'rel': rel, 'ok': True, 'has_source': True, 'ratio': ratio, 'wild': wild}

    # 二次比对：忽略全部空白。ST0390 的原文 `"Design "` 引号内有个多余空格，
    # value 会被 trim 掉 —— 只差空白不算改写，单独标注出来让人知道。
    regex2, _ = build_pattern(pat, values, compact=True)
    if regex2.match(squash(src)):
        return {'rel': rel, 'ok': True, 'has_source': True, 'ratio': ratio, 'wild': wild,
                'note': '仅空白差异'}

    # 失败时给出更有用的定位：直接拿「回填后的 prompt」与原文比
    filled = PH_RE.sub(lambda m: values.get(m.group(1).strip(), m.group(0)), pat)
    return {
        'rel': rel, 'ok': False, 'has_source': True,
        'ratio': ratio, 'wild': wild,
        'reason': first_diff(src, filled),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--strict', action='store_true', help='有差异即 exit 1（CI 用）')
    ap.add_argument('--all', action='store_true', help='列出每个已留档风格的结论')
    args = ap.parse_args()

    files = sorted(glob.glob(os.path.join(ROOT, 'styles', '*', '*.yaml')))
    results = [check_one(f) for f in files]

    archived = [r for r in results if r.get('has_source')]
    failed = [r for r in archived if not r['ok']]

    print('检查 %d 个风格文件，其中 %d 个已留档 prompt_source' % (len(results), len(archived)))
    if not archived:
        print('ℹ️  还没有任何风格写了 prompt_source —— 新采集的请按 SKILL Step 2 留档，'
              '这里才是保真的机器闸门（存量不回填，不算失败）')
        return 0

    for r in archived:
        if args.all or not r['ok']:
            mark = '✅' if r['ok'] else '❌'
            note = ('  ' + str(r.get('note'))) if r.get('note') else ''
            extra = '' if r['ok'] else '  ' + str(r.get('reason', ''))
            ratio = ('  长度比 %.3f' % r['ratio']) if 'ratio' in r else ''
            print('  %s %s%s%s%s' % (mark, r['rel'], ratio, note, extra))

    if failed:
        print('\n❌ %d 个风格的 prompt 与 prompt_source 对不上 —— 说明 prompt 被改写过'
              '（或 value 与原文不符）。\n'
              '   保真规则见 docs/PROMPT_VARIABLES_SPEC.md §11.5：prompt 只能是「源原文 + 槽位替换」。' % len(failed))
        return 1 if args.strict else 0

    print('✅ 已留档的 %d 个风格，prompt 都能由 prompt_source 精确重建' % len(archived))
    return 0


if __name__ == '__main__':
    sys.exit(main())
