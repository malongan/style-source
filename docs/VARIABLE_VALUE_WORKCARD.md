# 采集工作卡：变量实际取值（value）

> 配套方案：`docs/VARIABLE_VALUE_PLAN.md`
> **权威副本在技能侧** `style-collection/references/value-workcard.md`（改那一份，这里同步）
> 用途：收集一条风格时，逐项照做，产出带 `value` 的 `variables` 块
> 状态：**未实施**，本卡随方案一并评审。实施后应移到 `style-collection/references/value-workcard.md`
> 一句话：**每建一个槽位，顺手记下这条作品当时填进去的实际内容。**

---

## 0. 开始前（30 秒）

```bash
cd "$STYLE_SOURCE"      # 仓库根目录（按你的实际克隆位置设置）
git checkout main && git pull origin main --ff-only
git status --short          # 必须干净
/usr/bin/python3 -c "import yaml, PIL; print('ok')"   # 探测通过就用 /usr/bin/python3
```

---

## 1. Step A — 定槽位表（五列，先表后正文）

**顺序不能反**：先写 prompt 再补槽位，必出「说明书式占位符」和超量变量。

| 标签 `kv_var` | 占位符 `style_var` | `desc`（怎么填） | **`value`（这条作品的实际内容）** | 保留 |
|---|---|---|---|---|
|  |  |  |  |  |

> `value` 可以是一整段话（几十到几百字），不设上限、允许换行。描述类槽位（背景/色调/光影材质）**必须填**。

填表自检（沿用既有规则，本次不变）：

1. 数量 **3–9**，硬上限 **12**；超了就合并「同一位置上的多个元素」，用 `/` 分隔
2. 占位符名是**短名词**：中文 ≤8 字，不带空白/标点，不塞填写指南
3. 每条都要有 `desc`（R7）
4. **画幅比例不做变量**
5. `desc` 与 `value` 是两回事，**不许抄成一样**

---

## 2. Step B — 取源原文，逐字摘 value

### 2.1 即梦（`jimeng.jianying.com/ai-tool/work-detail/<id>`）

```bash
/usr/bin/python3 scripts/fetch_jimeng.py "<作品URL>"
# 产出 /tmp/jimeng_result.json，原图 /tmp/jimeng_orig.png
/usr/bin/python3 - <<'EOF'
import json
d = json.load(open('/tmp/jimeng_result.json'))
print(d.get('prompt', ''))
EOF
```

### 2.2 X / 推特

```bash
/usr/bin/python3 scripts/fetch_twitter.py "<推文URL>"
# 产出 /tmp/twitter_result.json，正文在 text 字段
/usr/bin/python3 - <<'EOF'
import json
d = json.load(open('/tmp/twitter_result.json'))
print(d.get('text', ''))
EOF
```

### 2.3 摘取纪律

- **逐字复制**源里该槽位被替换掉的那段文字，不改写、不美化、不补全
- **不读图**（2026-12-07）：`value` 只来自源提示词文本。模型把字渲染成乱码不是我们
  要解决的问题 —— 我们保的是提示词，不是像素。图片只当封面用
- **长度不设上限**：描述类槽位（主题/动作道具/背景/色调/光影材质）本来就是**一整段话**，照抄全段
- **保留原有标点**，包括句尾的「，」「；」——那是原值的一部分
- 同一槽位承载多组值时，用 `/` 分隔照抄全部（与 `desc` 的分隔约定一致）
- 内容里**含半角 `{` `}` 的一律不记**（插件侧 `contentKeyOf` 会拒绝，无法同步正文）

> 目标形态（真实数据）：`背景` 的 value 是「温馨暖色调卡通太空飞船驾驶舱，圆润暖米色舱壁，弧形透明舷窗外是暖橘红渐变的梦幻星海……」，而不是一句概括。

---

## 3. Step C — 确认 prompt 保真（不读图）

> 🔴 2026-12-07 起，这一步**不再读图**。图片只做封面。

### 3.1 对照源原文逐句检查

把写好的 `prompt` 与源原文并排看，确认只发生了「原文片段 → `{槽位}`」这一种改动：

| 检查 | 合格 |
|---|---|
| 分节标题（`主体：` / `色彩分层：`） | 原文没有就别加 |
| 关键词串改写成完整句子 | 保持原文的顿号串/分号串 |
| 补写原文没有的细节（占比、层数、边缘样式） | 一处都不许有 |
| 补写原文没有的负向约束（`不要水印` 之类） | 原文没写就不写 |
| 调整语序 / 增删关键词「为了更好出图」 | 不改 |
| 原文自相矛盾（同时写「低饱和」与「色彩鲜明」） | 原样保留，不替它调和 |

### 3.2 长度对照（最直观的自检）

```bash
/usr/bin/python3 - <<'EOF'
import json, yaml
src = json.load(open('/tmp/jimeng_result.json'))['prompt'].strip()      # X 分支换成 twitter_result.json 的 text
d = yaml.safe_load(open('styles/{分类}/{id}.yaml', encoding='utf-8'))
mine = d['prompt'].strip()
print(f'原文 {len(src)} 字 → 我的 {len(mine)} 字，比值 {len(mine)/len(src):.2f}')
print('⚠️ 超过 1.15 基本就是在补写' if len(mine)/len(src) > 1.15 else '✅ 长度合理')
EOF
```

**只看上界**：超过 **1.15** 基本就是补写（只增不减必然变长）。
下界不设硬线 —— 槽位替换的是长文案时比值会明显变小（ST0390 0.952、靛蓝雕版花鸟 0.878，都正常）。
真正的判据是 `check_prompt_fidelity --strict` 的**原文精确匹配**。ST0390 初版是 **3.4 倍** —— 那是重写。

### 3.3 成图只用来定一件事

只有当**源文本里没写画幅**时，才看一眼成图的长宽比来填 `ratio`。
其余一切（内容、文字、结构、配色）都不从图里取。

---

## 4. Step D — 判断：记还是留空

> **核心判据（替代「抽象 vs 具体」）**：把所有 value 填回 `prompt` 的槽位，应当还原出一条**完整、可直接跑**的提示词。

### 4.1 记（几乎所有有内容的槽位）

| 槽位类型 | 真实例子 |
|---|---|
| 文字字面量 | 主标题「拾光野趣」、英文装饰「Happy New Year」 |
| 品牌与商品 | 品牌名「蒙牛」、商品名「草莓果粒酸奶」 |
| 主题 / 主体 | 「毛绒黏土3D潮玩风格以参考IP形象为主体的太空场景插图」 |
| 动作 / 道具 / 前景 | 「夸张广角透视视角，IP乘一艘圆润可爱的暖米白珊瑚粉太空飞船驾驶舱；系着小安全带，双手紧握卡通操纵杆……」 |
| 背景 / 环境 | 「温馨暖色调卡通太空飞船驾驶舱，圆润暖米色舱壁，弧形透明舷窗外是暖橘红渐变的梦幻星海……」 |
| 色调 | 「暖红橙调配色，珊瑚红、蜜桃粉、暖橘色为主，干净暖色渐变星空背景」 |
| 光影 / 材质 / 渲染 | 「温暖柔和的棚拍柔光，暖金色漫反射……OC渲染，8K，超高清晰度」 |
| 视图 / 镜头 | 「正面视角，长焦镜头，压缩景深，角色主体清晰突出」 |
| 来自参考图的槽位 | 「参考图图片1为主体IP」——它本身就是原值，照抄 |

**描述类槽位不是「没有实际值」，而是「实际值就是一整段话」。**

### 4.2 留空（只剩这几种）

| 情况 | 为什么 |
|---|---|
| 含 `{` `}` | 插件无法同步正文 |
| 源里确实没填该槽位，成图也无法确认 | 模板预留但这次未用到 |
| 看不清 / 源被截断 | 宁可空着，不猜 |
| 真人姓名 / 未公开信息 | value 会随 styles.json 公开 |

---

## 5. Step E — 写 yaml + 自检

### 5.1 目标形态

```yaml
variables:
- kv_var: 品牌名
  style_var: '{品牌名}'
  desc: 用于左上字标、瓶身字标与木路牌三处，如：蒙牛 / 光明 / 虚构品牌名
  value: 蒙牛
- kv_var: 背景
  style_var: '{背景}'
  desc: 环境与氛围：地点 + 主体结构 + 远处景物 + 点缀物，一整段
  value: 背景是淡淡的草莓色和白色，上方飘两朵白色简笔云，散落几片飘浮花瓣与小星光
- kv_var: 陈列商品
  style_var: '{陈列商品}'
  desc: 橱窗货架上的货品，2-3 种用 / 分隔
  # 无 value：成图里那排小标签是乱码伪字，没有合法内容可记
```

`value` 是**可选键**：有合法内容才写，没有就整行省略（不要写 `value: ""`）。
长段落用 YAML 块标量更可读（渲染器两种都支持）：

```yaml
  value: |-
    温馨暖色调卡通太空飞船驾驶舱，圆润暖米色舱壁，弧形透明舷窗外是暖橘红渐变的梦幻星海……
```

**顶层还要写 `prompt_source`（新采必填）**：源提示词逐字原文、不含任何 `{槽位}`。

```yaml
prompt: |
  一张极简风格的平面插画，Riso孔版印刷，套色错位，{主体对象}。低饱和度，色彩鲜明……

prompt_source: |
  一张极简风格的平面插画，Riso孔版印刷，套色错位，一个平面抽象变形的扁平不完美粉色芭乐切面。低饱和度，色彩鲜明……
```

CI 会把 `prompt` 的 `{槽位}` 按 `value` 回填，要求**精确匹配** `prompt_source` ——
这是保真的机器闸门（`scripts/check_prompt_fidelity.py --strict`），改写过就红。

### 5.2 五条自检（缺一不可）

1. **每条 value 都能指回一个来源**：源原文的字面片段，或成图放大确认过的内容。指不回去的删掉。
2. **value ≠ kv_var，且 ≠ 剥掉花括号的 style_var**。相等说明把标签抄了一遍。
3. **value ≠ desc**。相等说明把「填了什么」和「怎么填」混了。
4. **`prompt_source` 已写**（逐字原文、不含 `{槽位}`），`python3 scripts/check_prompt_fidelity.py --strict` 通过；
5. **round-trip 读成品**：把所有 value 填回 `prompt` 的 `{槽位}`，应得到完整、无残留 `{` 的提示词，
   并且**通读一遍**没有语义重复 —— 这是最容易漏的一条，见下表首行。

### 5.3 一键自检脚本

```bash
cd "$STYLE_SOURCE"      # 仓库根目录（按你的实际克隆位置设置）
/usr/bin/python3 - <<'EOF'
import glob, re, sys
import yaml

bad = 0
for f in sorted(glob.glob('styles/*/*.yaml')):
    d = yaml.safe_load(open(f)) or {}
    vs = [v for v in (d.get('variables') or []) if isinstance(v, dict)]
    prompt = str(d.get('prompt') or '')
    filled = prompt

    for v in vs:
        kv = str(v.get('kv_var') or '').strip()
        sv = str(v.get('style_var') or '').strip().strip('{}')
        val = str(v.get('value') or '').strip()
        desc = str(v.get('desc') or '').strip()
        if not val:
            continue
        filled = filled.replace('{' + sv + '}', val)
        if re.search(r'[{}]', val):
            print(f'❌ 含花括号  {f}  {kv}'); bad += 1
        if val == kv:
            print(f'⚠️ value 与 kv_var 相同（合法，请确认）  {f}  {kv}')
        if val == sv:
            print(f'❌ 抄了占位符 {f}  {kv}'); bad += 1
        if val == desc:
            print(f'❌ 与 desc 相同 {f}  {kv}'); bad += 1
        if re.search(r'^(填写|请输入)|例如[：:]|^如[：:]|可留空', val):
            print(f'❌ 写成说明书 {f}  {kv}'); bad += 1

    # round-trip：填完所有 value 后，不应残留任何 {槽位}
    left = re.findall(r'\{[^{}\n]{1,40}\}', filled)
    if vs and any(str(v.get('value') or '').strip() for v in vs) and left:
        print(f'⚠️ 回填后仍有槽位未填  {f}: {left[:5]}')

print(f'\n{"✅ 全部通过" if not bad else f"共 {bad} 处待修"}')
sys.exit(1 if bad else 0)
EOF
```

> 说明：round-trip 只在**所有**槽位都有 value 时才应完全无残留；部分槽位（如乱码伪字处）合法留空，会输出 `⚠️` 提醒而非报错，人工确认即可。

### 5.4 收工

```bash
/usr/bin/python3 scripts/preflight.py      # 9 项闸门，全绿再开 PR
```

---

## 6. 常见错误（都是实际踩过或极易踩的）

| 错误 | 表现 | 正确做法 |
|---|---|---|
| **value 带上模板相邻的结构词** | 回填成「由…**多层同心色带**构成**同心色带**」（ST0390 首跑实测） | `value` 只填取值本身（`浅粉、中粉、深玫粉`），结构词留在模板里 |
| **文字版位不加引号** | 回填成「横排Art / Design / Idea」，读起来粘连 | 模板写成「横排「{顶部英文词}」」，回填后仍是通顺句子 |
| **把描述类槽位留空** | `{背景}` / `{光影材质}` 没 value | **照抄源里那整段**；这是最需要原值的一类 |
| 把长段落压缩成一句 | value「暖红橙配色」 | 逐字全段，保留标点 |
| 把 value 抄成 desc | `desc: 蒙牛` / `value: 蒙牛` | `desc` 写「如：蒙牛 / 光明 / 虚构品牌名」 |
| 把 value 抄成标签 | `value: 品牌名` | 记「蒙牛」；指不回来源就不记 |
| 描述类槽位的 desc 给了示例 | `desc: 暖红橙配色…`（与 value 撞车） | 描述类 desc 写「该写哪几个维度」 |
| **把成图解读写进 prompt** | 700 字、7 个分节、46 处原文没有的语义（ST0390 初版） | prompt = 源原文逐字，只替换主要文案 |
| **抽了风格 DNA 当变量** | 色调/材质/内部结构都做成槽位（8 个） | 只抽主体对象 + 画面文案（3-6 个） |
| 写成 `value: ""` | 空值占位 | 整行省略 |
| 比例做成变量 | `{画幅比例}` | 删掉，写成常量描述 |
