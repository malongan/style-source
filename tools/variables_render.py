#!/usr/bin/env python3
"""variables 块的唯一渲染实现。

**所有**写出 `variables:` 的代码都必须走这里，不允许再各写一份。

为什么需要它：历史上这个块有 3 份独立渲染器（编辑器 yaml_patch、批量整改
migrate_variables_spec、脏槽位整改 fix_dirty_slots），字段都是硬编码的三键。
加第四个字段（value）时漏改任何一份，都会静默丢数据。

两条设计原则：

1. **原行保留**：值没变的字段直接复用原始行。这样
   - 全库重渲染的 diff 必然为零；
   - 不会误伤「裸写但含 ' #'」的 desc —— YAML 会把 # 之后当注释，解析值本就
     短于原文（库里已有 6 处），重新格式化就会真的把那段文字删掉。

2. **风格跟随**：`- ` 的缩进（0 或 2）与 `style_var` 的引号（' 或 "）从原块推断，
   不强行统一。库里两种风格并存（0 缩进 1666 条 / 2 缩进 297 条）。

字段顺序固定为 kv_var → style_var → desc → value，其余未知键按原顺序跟在后面。
"""
from __future__ import annotations

import re
import textwrap

import yaml

FIELD_ORDER = ('kv_var', 'style_var', 'desc', 'value')

# 新建文件（没有原块可参照）时的默认风格：与库里主流写法一致
DEFAULT_STYLE = {'dash_indent': 0, 'quote': "'"}

_ITEM_RE = re.compile(r'^(\s*)- ([A-Za-z_][A-Za-z0-9_]*):(.*)$')
_KEY_RE = re.compile(r'^(\s*)([A-Za-z_][A-Za-z0-9_]*):(.*)$')


# --------------------------------------------------------------------------- #
# 解析
# --------------------------------------------------------------------------- #

def _parse_field(lines: list) -> object:
    """把某字段的原始行（含 `key: value` 首行与续行）解析成 Python 值。

    首个字段的原始行带列首 `- `（列表项），直接 safe_load 会解析成 list，
    所以先把它换成缩进，变成映射。
    """
    snippet = textwrap.dedent('\n'.join(lines)).rstrip('\n')
    snippet = re.sub(r'^-\s+', '  ', snippet)
    try:
        data = yaml.safe_load(snippet + '\n')
    except yaml.YAMLError:
        return None
    if isinstance(data, dict) and len(data) == 1:
        return next(iter(data.values()))
    return None


def parse_block(block_lines: list) -> list:
    """把 variables 块的原始行解析成条目列表。

    每个条目除真实字段外，还带两个内部键：
      `_raw`   : {字段: [原始行, ...]}，用于原行复用
      `_order` : 字段出现顺序（含未知键）
    """
    items = []
    cur = None
    cur_field = None

    for ln in block_lines:
        m = _ITEM_RE.match(ln)
        if m:
            if cur is not None:
                items.append(cur)
            cur = {'_raw': {}, '_order': [], '_dash': len(m.group(1))}
            cur_field = m.group(2)
            cur['_order'].append(cur_field)
            cur['_raw'][cur_field] = [ln]
            continue

        m = _KEY_RE.match(ln)
        if m and cur is not None:
            cur_field = m.group(2)
            cur['_order'].append(cur_field)
            cur['_raw'][cur_field] = [ln]
            continue

        # 续行（块标量 / 多行值）：挂到上一个字段
        if cur is not None and cur_field is not None:
            cur['_raw'][cur_field].append(ln)

    if cur is not None:
        items.append(cur)

    # 统一解析字段值
    for it in items:
        for f in list(it['_raw']):
            it[f] = _parse_field(it['_raw'][f])
    return items


def detect_style(items: list) -> dict:
    """从已解析的条目推断缩进与引号风格。"""
    style = dict(DEFAULT_STYLE)
    if not items:
        return style

    style['dash_indent'] = items[0].get('_dash', 0)

    # style_var 的引号：取多数（同一文件内实测不混用，见库内统计）
    quotes = []
    for it in items:
        raw = it.get('_raw', {}).get('style_var')
        if not raw:
            continue
        m = _KEY_RE.match(raw[0])
        if not m:
            continue
        val = m.group(3).strip()
        if val[:1] in ("'", '"'):
            quotes.append(val[0])
    if quotes:
        style['quote'] = max(set(quotes), key=quotes.count)
    return style


# --------------------------------------------------------------------------- #
# 渲染
# --------------------------------------------------------------------------- #

def _plain_safe(s: str) -> bool:
    """能否安全写成无引号标量。

    注意 `' #'`：裸写会让 YAML 把后面当注释（库里 6 处历史遗留），必须加引号。
    """
    if not s or s != s.strip() or '\n' in s:
        return False
    if s[0] in '-?:,[]{}#&*!|>\'"%@`':
        return False
    if ': ' in s or ' #' in s:
        return False
    return True


def _quote(s: str, q: str) -> str:
    if q == "'":
        return "'" + s.replace("'", "''") + "'"
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def _scalar(s, quote: str = '"') -> str:
    """裸写不安全时用 quote 包裹。默认双引号（与编辑器一致）。"""
    s = '' if s is None else str(s)
    return s if _plain_safe(s) else _quote(s, quote)


def _format_field(field: str, value, first: bool, pad: str, style: dict) -> list:
    prefix = pad + ('- ' if first else '  ')
    if field == 'style_var' and isinstance(value, str) and value.startswith('{'):
        return [prefix + field + ': ' + _quote(value, style['quote'])]
    if isinstance(value, str) and '\n' in value:
        body = value.rstrip('\n').split('\n')
        return [prefix + field + ': |-'] + [pad + '  ' + ln for ln in body]
    return [prefix + field + ': ' + _scalar(value, style.get('scalar_quote', '"'))]


def _reindent(raw_lines: list, first: bool, pad: str) -> list:
    """复用原始行，只把首行的 `- `/缩进改成当前位置需要的。"""
    head = raw_lines[0]
    m = _ITEM_RE.match(head) or _KEY_RE.match(head)
    if not m:
        return list(raw_lines)
    prefix = pad + ('- ' if first else '  ')
    if _ITEM_RE.match(head):
        rest = head[m.end(1):]
        # rest 形如 '- kv_var: ...'，去掉 '- ' 保留 'kv_var: ...'
        rest = re.sub(r'^-\s+', '', rest)
    else:
        rest = head[m.end(1):]
        rest = rest.lstrip()
    return [prefix + rest] + list(raw_lines[1:])


def _raw_of(it: dict, field: str):
    return it.get('_raw', {}).get(field)


def render(items: list, style: dict = None, orig_items: list = None) -> list:
    """渲染 variables 块的行（不含 `variables:` 这一行）。

    orig_items 用于原行复用：字段值未变时直接输出原行。
    """
    style = dict(DEFAULT_STYLE, **(style or {}))
    pad = ' ' * style['dash_indent']

    orig_by_kv = {}
    for it in (orig_items or []):
        kv = it.get('kv_var')
        if kv is not None and kv not in orig_by_kv:
            orig_by_kv[kv] = it

    out = []
    for it in items:
        fields = [f for f in FIELD_ORDER if f in it]
        fields += [f for f in it.get('_order', []) if f not in FIELD_ORDER]

        for pos, f in enumerate(fields):
            first = (pos == 0)
            val = it.get(f)

            raw = _raw_of(it, f)
            if raw is not None and _parse_field(raw) == val:
                out.extend(_reindent(raw, first, pad))
                continue

            src = orig_by_kv.get(it.get('kv_var'))
            if src is not None:
                raw2 = _raw_of(src, f)
                if raw2 is not None and _parse_field(raw2) == val:
                    out.extend(_reindent(raw2, first, pad))
                    continue

            out.extend(_format_field(f, val, first, pad, style))
    return out


# --------------------------------------------------------------------------- #
# 整块替换（调用方最常用的入口）
# --------------------------------------------------------------------------- #

def find_block(lines: list):
    """定位 variables 块：返回 (start, end)，start 是 `variables:` 行，end 是块后第一行。"""
    for i, ln in enumerate(lines):
        if re.match(r'^variables:\s*(\[\])?\s*$', ln):
            j = i + 1
            while j < len(lines) and (lines[j].startswith(' ') or lines[j].startswith('- ')):
                j += 1
            return i, j
    return None


def replace_block(text: str, items: list, style: dict = None) -> str:
    """用 items 替换 text 里的 variables 块，未变更的行原样保留。"""
    lines = text.split('\n')
    loc = find_block(lines)
    if not loc:
        raise ValueError('文件里没有 variables 块')
    start, end = loc

    if items:
        orig = parse_block(lines[start + 1:end])
        block = render(items, style or detect_style(orig), orig)
        head = ['variables:']
    else:
        block = []
        head = ['variables: []']

    return '\n'.join(lines[:start] + head + block + lines[end:])
