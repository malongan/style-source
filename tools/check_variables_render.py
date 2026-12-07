#!/usr/bin/env python3
"""回归检查：variables 块的渲染必须是「无改动即零 diff」。

为什么需要它：`variables` 块曾经有 3 份独立渲染器（编辑器 yaml_patch、批量整改
migrate_variables_spec、脏槽位整改 fix_dirty_slots），字段都硬编码成三键。
现在统一走 `tools/variables_render.py`，这个脚本保证「收敛后行为不变」：

  对全库每个风格文件，把 variables 块原样解析再渲染，结果必须与原文**逐字节相同**。

同时校验两条路径：
  1. `variables_render.replace_block()`（共享实现）
  2. `yaml_patch.replace_field('variables', ...)`（编辑器实际保存路径）

用法：
    python3 tools/check_variables_render.py          # 全库检查
    python3 tools/check_variables_render.py --quiet  # 只输出结论

退出码：全部零 diff → 0；否则 1。
"""
from __future__ import annotations

import argparse
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'editor'))

import variables_render as vr  # noqa: E402
import yaml_patch  # noqa: E402


def first_diff(a: str, b: str):
    la, lb = a.split('\n'), b.split('\n')
    for i, (x, y) in enumerate(zip(la, lb)):
        if x != y:
            return i, x, y
    if len(la) != len(lb):
        return min(len(la), len(lb)), '<行数不同>', '%d vs %d' % (len(la), len(lb))
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--quiet', action='store_true')
    args = ap.parse_args()

    files = sorted(glob.glob(os.path.join(ROOT, 'styles', '*', '*.yaml')))
    checked = 0
    fails = []

    for path in files:
        rel = os.path.relpath(path, ROOT)
        with open(path, encoding='utf-8') as fh:
            text = fh.read()

        if not vr.find_block(text.split('\n')):
            continue
        checked += 1

        # 路径 1：共享实现
        try:
            items = vr.parse_block(
                text.split('\n')[vr.find_block(text.split('\n'))[0] + 1:
                                 vr.find_block(text.split('\n'))[1]])
            out = vr.replace_block(text, items)
        except Exception as exc:  # noqa: BLE001
            fails.append((rel, 'replace_block 异常: %r' % exc, None))
            continue
        if out != text:
            fails.append((rel, 'replace_block 有 diff', first_diff(text, out)))
            continue

        # 路径 2：编辑器保存路径
        try:
            data = yaml_patch.parse(text)
            items2 = data.get('variables') or []
            out2 = yaml_patch.replace_field(text, 'variables', items2)
        except Exception as exc:  # noqa: BLE001
            fails.append((rel, 'replace_field 异常: %r' % exc, None))
            continue
        if out2 != text:
            fails.append((rel, 'replace_field 有 diff', first_diff(text, out2)))

    if not args.quiet:
        print('检查 %d 个含 variables 的风格文件' % checked)
    if fails:
        print('❌ 零 diff 检查失败：%d 个文件' % len(fails))
        for rel, why, d in fails[:15]:
            print('   %s — %s' % (rel, why))
            if d:
                print('      行 %d\n      原: %r\n      新: %r' % d)
        if len(fails) > 15:
            print('   ... 还有 %d 个' % (len(fails) - 15))
        return 1

    print('✅ 全部 %d 个文件零 diff' % checked)
    return 0


if __name__ == '__main__':
    sys.exit(main())
