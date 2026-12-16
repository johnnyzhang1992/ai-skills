#!/usr/bin/env python3
"""按日期算节气／节日，给出应景开场句与可绑定的诗人。

  python3 greeting.py                  # 今天
  python3 greeting.py 2026-04-04
  python3 greeting.py --json

节气用寿星通用公式（1901—2100，精度 ±1 天，临界年份请核对当年历）。
农历节日查内置表——**表只覆盖 2025—2028，过期必须补**，脚本会明确告警。
"""
import argparse, datetime, json, sys

JQ = ['小寒', '大寒', '立春', '雨水', '惊蛰', '春分', '清明', '谷雨',
      '立夏', '小满', '芒种', '夏至', '小暑', '大暑', '立秋', '处暑',
      '白露', '秋分', '寒露', '霜降', '立冬', '小雪', '大雪', '冬至']

import math

def _jd(d):
    """公历 date → 儒略日（UT）"""
    y, m = d.year, d.month
    if m <= 2: y -= 1; m += 12
    A = y // 100; B = 2 - A + A // 4
    return (math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (m + 1))
            + d.day + B - 1524.5)

def _inv_jd(jd):
    """儒略日（UT）→ datetime（UTC）。
    ⚠ 必须返回 datetime：`date + timedelta` 会**丢掉不足一天的部分**，
      于是凡落在北京时间 0—8 点的节气全部退到前一天（实测错 14/48）。"""
    jd += 0.5
    z = math.floor(jd); f = jd - z
    if z < 2299161: A = z
    else:
        al = math.floor((z - 1867216.25) / 36524.25)
        A = z + 1 + al - math.floor(al / 4)
    B = A + 1524; C = math.floor((B - 122.1) / 365.25)
    D = math.floor(365.25 * C); E = math.floor((B - D) / 30.6001)
    day = B - D - math.floor(30.6001 * E) + f
    mo = E - 1 if E < 14 else E - 13
    yr = C - 4716 if mo > 2 else C - 4715
    return datetime.datetime(yr, mo, 1) + datetime.timedelta(days=day - 1)

def _sun_lon(jd):
    """太阳视黄经（度，0—360）。Meeus 低精度，约 0.01° ≈ 15 分钟。"""
    T = (jd - 2451545.0) / 36525.0
    L0 = (280.46646 + 36000.76983 * T + 0.0003032 * T * T) % 360
    M = math.radians((357.52911 + 35999.05029 * T - 0.0001537 * T * T) % 360)
    C = ((1.914602 - 0.004817 * T - 0.000014 * T * T) * math.sin(M)
         + (0.019993 - 0.000101 * T) * math.sin(2 * M)
         + 0.000289 * math.sin(3 * M))
    true_lon = L0 + C
    omega = math.radians(125.04 - 1934.136 * T)
    return (true_lon - 0.00569 - 0.00478 * math.sin(omega)) % 360

def _norm(a):
    return (a + 180) % 360 - 180

def jq_date_cst(year, idx):
    """第 idx 个节气（JQ 序，小寒=0）在 year 年的日期，按北京时间取日。
    小寒、大寒在年初，属于本年；其余按自然年。"""
    target = (270 + 15 * idx) % 360          # 小寒=285°? 见下方校正
    # 黄经起算：春分=0°。小寒=285°, 大寒=300°, 立春=315°, 雨水=330°,
    # 惊蛰=345°, 春分=0°, 清明=15°, 谷雨=30°, 立夏=45° ...
    START = {0: 285, 1: 300}
    if idx in START:
        target = START[idx]
    else:
        target = (15 * (idx - 5)) % 360      # 春分(idx=5)=0
    # 粗估起点：该节气大约在中位月份
    approx = datetime.date(year, 1, 1) + datetime.timedelta(days=(idx * 15.2) + 4)
    lo, hi = _jd(approx) - 22, _jd(approx) + 22
    for _ in range(60):
        mid = (lo + hi) / 2
        if _norm(_sun_lon(mid) - target) < 0: lo = mid
        else: hi = mid
    cst = _inv_jd((lo + hi) / 2) + datetime.timedelta(hours=8)   # 北京时间
    return cst.date()

SOLAR = {  # 公历固定
    (1, 1): '元旦', (2, 14): '情人节', (3, 8): '妇女节', (5, 1): '劳动节',
    (5, 4): '青年节', (6, 1): '儿童节', (9, 10): '教师节', (10, 1): '国庆节',
}
LUNAR = {  # 农历节日 → 各年公历日期（只覆盖 2025—2028，过期必须补）
    '春节':   {'2025': '01-29', '2026': '02-17', '2027': '02-06', '2028': '01-26'},
    '元宵':   {'2025': '02-12', '2026': '03-03', '2027': '02-20', '2028': '02-09'},
    '上巳':   {'2025': '03-28', '2026': '04-16', '2027': '04-05', '2028': '04-23'},
    '清明':   {},   # 清明是节气，走公式
    '端午':   {'2025': '05-31', '2026': '06-19', '2027': '06-09', '2028': '05-28'},
    '七夕':   {'2025': '08-29', '2026': '08-19', '2027': '08-08', '2028': '08-26'},
    '中秋':   {'2025': '10-06', '2026': '09-25', '2027': '09-15', '2028': '10-03'},
    '重阳':   {'2025': '10-29', '2026': '10-18', '2027': '10-08', '2028': '10-26'},
    '寒衣':   {'2025': '11-23', '2026': '11-12', '2027': '10-31', '2028': '11-19'},
    '下元':   {'2025': '12-08', '2026': '11-27', '2027': '11-16', '2028': '12-05'},
    '腊八':   {'2025': '01-07', '2026': '01-26', '2027': '01-15', '2028': '01-04'},
    '除夕':   {'2025': '01-28', '2026': '02-16', '2027': '02-05', '2028': '01-25'},
}
PAIR = {  # 节气/节日 → 应景诗人与句子（开场只挑一句，别堆）
    '立春': ('王安石', '爆竹声中一岁除，春风送暖入屠苏', '《元日》'),
    '雨水': ('杜甫', '随风潜入夜，润物细无声', '《春夜喜雨》'),
    '惊蛰': ('韦应物', '微雨众卉新，一雷惊蛰始', '《观田家》'),
    '春分': ('白居易', '夜半醒来还独坐，桃花花下月轮中', '—'),
    '清明': ('杜牧', '清明时节雨纷纷，路上行人欲断魂', '《清明》'),
    '谷雨': ('齐己', '春山谷雨前，并手摘芳烟', '《谢中上人寄茶》'),
    '立夏': ('杨万里', '小荷才露尖尖角，早有蜻蜓立上头', '《小池》'),
    '夏至': ('刘禹锡', '东边日出西边雨，道是无晴却有晴', '《竹枝词》'),
    '小暑': ('白居易', '散发乘夕凉，开轩卧闲敞', '《夏日南亭怀辛大》'),
    '大暑': ('王令', '赤日满天地，火云成山岳', '《暑旱苦热》'),
    '立秋': ('刘翰', '乳鸦啼散玉屏空，一枕新凉一扇风', '《立秋》'),
    '处暑': ('白居易', '离离暑云散，袅袅凉风起', '《早秋曲江感怀》'),
    '白露': ('杜甫', '露从今夜白，月是故乡明', '《月夜忆舍弟》'),
    '秋分': ('王维', '空山新雨后，天气晚来秋', '《山居秋暝》'),
    '寒露': ('白居易', '袅袅凉风动，凄凄寒露零', '《池上》'),
    '霜降': ('杜牧', '停车坐爱枫林晚，霜叶红于二月花', '《山行》'),
    '立冬': ('李白', '冻水寒伤马，悲风愁杀人', '《战城南》'),
    '小雪': ('白居易', '夜深知雪重，时闻折竹声', '《夜雪》'),
    '大雪': ('柳宗元', '孤舟蓑笠翁，独钓寒江雪', '《江雪》'),
    '冬至': ('白居易', '邯郸驿里逢冬至，抱膝灯前影伴身', '《邯郸冬至夜思家》'),
    '小寒': ('王安石', '遥知不是雪，为有暗香来', '《梅花》'),
    '大寒': ('陆游', '旧雪未及消，新雪又拥户', '《大寒出江陵西门》'),
    '春节': ('王安石', '爆竹声中一岁除，春风送暖入屠苏', '《元日》'),
    '元宵': ('欧阳修', '去年元夜时，花市灯如昼', '《生查子》'),
    '上巳': ('杜甫', '三月三日天气新，长安水边多丽人', '《丽人行》'),
    '端午': ('屈原', '路漫漫其修远兮，吾将上下而求索', '《离骚》'),
    '七夕': ('秦观', '两情若是久长时，又岂在朝朝暮暮', '《鹊桥仙》'),
    '中秋': ('苏轼', '但愿人长久，千里共婵娟', '《水调歌头》'),
    '重阳': ('王维', '遥知兄弟登高处，遍插茱萸少一人', '《九月九日忆山东兄弟》'),
    '除夕': ('高适', '故乡今夜思千里，愁鬓明朝又一年', '《除夜作》'),
    '腊八': ('陆游', '今朝腊月春意动', '《十二月旦雷》'),
    '元旦': ('辛弃疾', '春风先荡雪，瑞日始当春', '—'),
    '劳动节': ('聂夷中', '足蒸暑土气，背灼炎天光', '《观刈麦》'),
    '教师节': ('李商隐', '春蚕到死丝方尽，蜡炬成灰泪始干', '《无题》'),
    '国庆节': ('陆游', '王师北定中原日，家祭无忘告乃翁', '《示儿》'),
}
# 按节气序号定季节（小寒起）。别用字符串比较，也别手排——
# 之前手排成 ['冬','冬','春','春','春','夏',...] 从第 5 位就错了，清明显示「入夏好」。
SEASON = ['冬','冬','春','春','春','春','春','春','夏','夏','夏','夏','夏','夏',
          '秋','秋','秋','秋','秋','秋','冬','冬','冬','冬']
GREET = {  # 开场问候的换法：别每期都「各位诗友好」
    '春': '春安', '夏': '夏日安好', '秋': '秋安', '冬': '天冷，注意保暖',
}





def solar_terms(year):
    return {n: jq_date_cst(year, i) for i, n in enumerate(JQ)}


def current_jq(day, terms):
    cur, nxt, nd = None, None, None
    items = sorted((v, k) for k, v in terms.items() if v)
    for d, k in items:
        if d <= day:
            cur = k
        elif nxt is None:
            nxt, nd = k, (d - day).days
            break
    return cur, nxt, nd


def lunar_festivals(year):
    out = {}
    for name, tbl in LUNAR.items():
        if not tbl:
            continue
        v = tbl.get(str(year))
        if v:
            out[name] = datetime.date.fromisoformat(f'{year}-{v}')
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('date', nargs='?', help='YYYY-MM-DD，默认今天')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--days', type=int, default=10, help='提前几天算「临近」')
    a = ap.parse_args()
    day = (datetime.date.fromisoformat(a.date) if a.date else datetime.date.today())
    terms = solar_terms(day.year)
    cur, nxt, nd = current_jq(day, terms)
    lf = lunar_festivals(day.year)
    hits = []
    for name, d in lf.items():
        gap = (d - day).days
        if gap == 0:
            hits.append((name, 0))
        elif 0 < gap <= a.days:
            hits.append((name, gap))
    for name, d in terms.items():          # 清明走节气表，也当节日用
        if d and 0 <= (d - day).days <= a.days and name in ('清明', '冬至', '立春'):
            hits.append((name, (d - day).days))
    sf = SOLAR.get((day.month, day.day))
    if sf:
        hits.append((sf, 0))
    hits.sort(key=lambda x: x[1])
    which = SEASON[JQ.index(cur)] if cur in JQ else None
    ev = hits[0][0] if hits and hits[0][1] == 0 else None
    soon = [f'{n}（{g} 天后）' for n, g in hits if g > 0][:3]
    pair = PAIR.get(ev or cur)
    r = {'date': day.isoformat(), '节气': cur, '下一节气': nxt,
         '距下一节气': nd, '当日节日': ev, '临近': soon, '季节': which,
         '问候': GREET.get(which, '好'),
         '应景诗人': pair[0] if pair else None,
         '应景句': pair[1] if pair else None,
         '出处': pair[2] if pair else None,
         '注意': [] if str(day.year) in [str(y) for y in range(2025, 2029)]
                 else ['农历节日表只覆盖 2025—2028，本年需补 LUNAR 表']}
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return
    print(f"  {day}  节气：{cur}   下一节气：{nxt}（{nd} 天后）")
    if ev: print(f"  今日节日：{ev}")
    if soon: print(f"  临近：{'、'.join(soon)}")
    print(f"  季节问候：{r['问候']}")
    if pair:
        print(f"  可绑诗人：{pair[0]}　「{pair[1]}」　{pair[2]}")
    for w in r['注意']: print(f"  ⚠ {w}")
    print("\n  开场示例：")
    if ev and pair:
        print(f"    「{r['问候']}，我是小张。今天是{ev}，"
              f"正好读一句{pair[0]}的「{pair[1]}」——本期讲{pair[0]}。」")
    elif pair:
        print(f"    「{cur}刚过，{r['问候']}。{cur}这天{pair[0]}写过一句"
              f"「{pair[1]}」，本期讲他。」")
    else:
        print(f"    「{r['问候']}，我是小张。这里是「诗人传」。」")


if __name__ == '__main__':
    main()
