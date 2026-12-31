import json, io
L = dict(bg='#f5f3ee', paper='#ebe7df', text='#1a1a1a', sub='#5a5651', faded='#69645b', line='rgba(26,26,26,.18)', soft='rgba(26,26,26,.10)', accent='#c8332b', block='#dfded9')
D = dict(bg='#141312', paper='#1e1c1a', text='#ebe7df', sub='#a09a91', faded='#8f897e', line='rgba(235,231,223,.18)', soft='rgba(235,231,223,.10)', accent='#df524a', block='#2a2826')
SANS = "'IBM Plex Sans KR','IBM Plex Sans',sans-serif"
SERIF = "'Newsreader','Noto Serif KR',serif"
MONO = "'IBM Plex Mono',monospace"
FONTS = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans+KR:wght@400;500;600&family=Newsreader:wght@500;600&family=Noto+Serif+KR:wght@500;600&display=swap">'

def svg(body, size=20, fill='none', stroke='currentColor', sw=1.7):
    return f'<svg aria-hidden="true" width="{size}" height="{size}" viewBox="0 0 24 24" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
PLAY_PAUSE = lambda s=20: svg('<path d="M9 5v14M15 5v14"/>', s, sw=2.6)
NEXT = lambda s=22: svg('<path d="M6 5.5 15.5 12 6 18.500Z"/><path d="M18 5v14"/>', s, 'currentColor', sw=1.8)
PREV = lambda s=22: svg('<path d="M18 5.500 8.5 12 18 18.500Z"/><path d="M6 5v14"/>', s, 'currentColor', sw=1.8)
HEART = svg('<path d="M12 20s-7.500-4.600-7.500-10.200A4.3 4.3 0 0 1 12 7a4.3 4.3 0 0 1 7.500 2.8C19.500 15.400 12 20 12 20Z"/>', 22)
DOWN = svg('<path d="m6 9 6 6 6-6"/>', 22)
SHUF = svg('<path d="M3 7h3.500c5 0 6 10 11 10H21M3 17h3.500c1.700 0 2.9-1.100 3.800-2.6M13.700 9.600c.9-1.5 2.1-2.600 3.800-2.6H21M18 4l3 3-3 3M18 14l3 3-3 3"/>')
REP = svg('<path d="M17 3l3 3-3 3M4 11v-1a4 4 0 0 1 4-4h12M7 21l-3-3 3-3M20 13v1a4 4 0 0 1-4 4H4"/>')
QUEUE = svg('<path d="M4 7h16M4 12h10M4 17h10M17 13.500v7l4-3.5Z"/>')
VOL = svg('<path d="M4 9.500h3.500L12 6v12l-4.500-3.500H4ZM16 9a4 4 0 0 1 0 6M18.500 6.5a8 8 0 0 1 0 11"/>')
SPEAKER = svg('<rect x="6" y="3" width="12" height="18" rx="2"/><circle cx="12" cy="14" r="3.5"/><path d="M12 7h.01"/>')
PHONE = svg('<rect x="7" y="3" width="10" height="18" rx="2"/><path d="M11 18h2"/>', 14)
BAG = svg('<path d="M5 9h14l-1.200 11H6.200ZM9 9V7a3 3 0 0 1 6 0v2"/>', 16)

def btn(label, inner, c, w=44, h=44, extra=''):
    return f'<button type="button" aria-label="{label}" style="flex:none;width:{w}px;height:{h}px;padding:0;border:0;background:none;color:{c};display:flex;align-items:center;justify-content:center;cursor:pointer;{extra}">{inner}</button>'
def play(t, size=44, op=1):
    return f'<button type="button" aria-label="일시정지" style="flex:none;width:{size}px;height:{size}px;padding:0;border:0;border-radius:50%;background:{t["text"]};color:{t["bg"]};opacity:{op};display:flex;align-items:center;justify-content:center;cursor:pointer">{PLAY_PAUSE(size*5//11)}</button>'
def lyr(t):
    return btn('가사 열기', '가사', t['accent'], extra=f'font:600 13px {SANS};')
def cover(s, r=3):
    return f'<div style="flex:none;width:{s}px;height:{s}px;border-radius:{r}px;background:#4f8f87"></div>'
def names(t, title, artist, size=15, asize=12):
    return (f'<div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:2px">'
      f'<div style="font:600 {size}px/1.35 {SERIF};color:{t["text"]};white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{title}</div>'
      f'<div style="font:400 {asize}px/1.35 {SANS};color:{t["faded"]};white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{artist}</div></div>')
def track(t, pct=14, h=3):
    return f'<div style="flex:1;height:{h}px;background:{t["line"]}"><div style="width:{pct}%;height:{h}px;background:{t["accent"]}"></div></div>'
def tm(t, s, align='left'):
    return f'<span style="flex:none;width:36px;font:400 11px {MONO};color:{t["faded"]};text-align:{align}">{s}</span>'

def mini(t, title='Ellery Harbor Line', artist='Mara Venn', state='play', href=None, alert=None):
    pend = state == 'pending'
    who = cover(44) + names(t, title, '재생 준비 중…' if pend else artist)
    open_ = f'<a href="{href}" aria-label="플레이어 펼치기" style="flex:1;min-width:0;display:flex;align-items:center;gap:10px;text-decoration:none">{who}</a>' if href else f'<div style="flex:1;min-width:0;display:flex;align-items:center;gap:10px">{who}</div>'
    lyric = '<div style="flex:none;width:44px"></div>' if pend else lyr(t)
    op = .4 if pend else 1
    al = f'<div style="height:32px;padding:0 12px;display:flex;align-items:center;background:{t["paper"]};color:{t["accent"]};font:500 12px {SANS}">{alert}</div>' if alert else ''
    return (f'<div style="background:{t["bg"]};border-top:1px solid {t["line"]}">'
      f'<div style="height:2px;background:{t["line"]}"><div style="width:{0 if pend else 14}%;height:2px;background:{t["accent"]}"></div></div>{al}'
      f'<div style="height:61px;box-sizing:border-box;padding:0 4px 0 12px;display:flex;align-items:center;gap:8px">{open_}'
      f'<div style="flex:none;display:flex">{lyric}{play(t,44,op)}{btn("다음 곡", NEXT(), t["text"], extra=f"opacity:{op};")}</div></div></div>')

def sheet(t):
    r1 = f'<div style="height:56px;display:flex;align-items:center;gap:12px">{cover(56)}{names(t,"Ellery Harbor Line","Mara Venn",18,13)}{btn("좋아요",HEART,t["faded"])}<a href="Main.dc.html" aria-label="접기" style="flex:none;width:44px;height:44px;display:flex;align-items:center;justify-content:center;color:{t["text"]}">{DOWN}</a></div>'
    r2 = f'<div style="height:60px"><div style="height:44px;display:flex;align-items:center">{track(t)}</div><div style="display:flex;justify-content:space-between">{tm(t,"0:27")}{tm(t,"3:10","right")}</div></div>'
    r3 = f'<div style="height:56px;display:flex;align-items:center;justify-content:space-between">{btn("셔플",SHUF,t["faded"])}{btn("이전 곡",PREV(24),t["text"])}{play(t,56)}{btn("다음 곡",NEXT(24),t["text"])}{btn("반복",REP,t["faded"])}</div>'
    dev = f'<button type="button" style="flex:1;min-width:0;height:44px;padding:0;border:0;background:none;display:flex;align-items:center;gap:6px;color:{t["sub"]};font:400 12px {SANS};cursor:pointer">{PHONE}iPhone</button>'
    r4 = f'<div style="height:48px;display:flex;align-items:center">{dev}{lyr(t)}{btn("YouTube 영상 고르기","YouTube",t["sub"],58,extra=f"font:500 11px {SANS};")}{btn("재생 목록",QUEUE,t["text"])}{btn("음량",VOL,t["text"])}</div>'
    return f'<div style="background:{t["bg"]};border-top:1px solid {t["line"]};border-radius:12px 12px 0 0;padding:12px 16px 8px;box-shadow:0 -8px 28px rgba(0,0,0,.14)">{r1}{r2}{r3}{r4}</div>'

def deck(t, title='Ellery Harbor Line', artist='Mara Venn'):
    seek = f'<div style="height:24px;display:flex;align-items:center;gap:8px">{tm(t,"0:27")}{track(t)}{tm(t,"3:10","right")}</div>'
    ident = f'<div style="height:48px;display:flex;align-items:center;gap:10px">{cover(44)}{names(t,title,artist)}<div style="flex:none;display:flex">{btn("좋아요",HEART,t["faded"])}{btn("접기",DOWN,t["text"])}</div></div>'
    ctr = (f'<div style="height:48px;display:flex;align-items:center;justify-content:space-between">'
      f'<div style="display:flex">{btn("셔플",SHUF,t["faded"])}{btn("이전 곡",PREV(),t["text"])}{play(t)}{btn("다음 곡",NEXT(),t["text"])}{btn("반복",REP,t["faded"])}</div>'
      f'<div style="display:flex">{lyr(t)}{btn("재생 목록",QUEUE,t["text"])}{btn("기기와 음량",SPEAKER,t["text"])}</div></div>')
    return f'<div style="background:{t["bg"]};border-top:1px solid {t["line"]};padding:0 12px 4px">{seek}{ident}{ctr}</div>'

def pocket(gap):
    return f'<div style="display:flex;justify-content:flex-end;padding:0 22px {gap}px"><button type="button" style="height:40px;padding:0 14px;border:0;border-radius:999px;background:#1a1a1a;color:#f5f3ee;display:flex;align-items:center;gap:8px;font:500 11px {MONO};letter-spacing:.08em;box-shadow:0 8px 22px rgba(0,0,0,.22);cursor:pointer">{BAG}POCKET<span style="width:19px;height:19px;border-radius:50%;background:#c8332b;display:flex;align-items:center;justify-content:center">0</span></button></div>'

def backdrop(t):
    blk = lambda w,h: f'<div style="width:{w}px;height:{h}px;border-radius:4px;background:{t["block"]}"></div>'
    head = lambda s: f'<div style="padding:0 0 12px;border-bottom:1px solid {t["text"]};font:500 26px/1.3 {SERIF};color:{t["text"]}">{s}</div>'
    return (f'<div style="height:52px;border-bottom:1px solid {t["line"]};display:flex;align-items:center;justify-content:center;font:600 22px {SERIF};color:{t["text"]}">bucki<span style="color:{t["accent"]}">t</span></div>'
      f'<div style="padding:56px 20px 0;display:flex;flex-direction:column;gap:22px">{head("오늘의 곡")}<div style="display:flex;gap:14px">{blk(88,88)}<div style="display:flex;flex-direction:column;gap:8px;padding-top:28px">{blk(180,14)}{blk(120,11)}</div></div></div>'
      f'<div style="padding:56px 20px 0;display:flex;flex-direction:column;gap:22px">{head("12월 31일에 나온 앨범")}<div style="display:flex;gap:14px;overflow:hidden">{blk(128,128)}{blk(128,128)}{blk(128,128)}</div></div>')

def page(title, body, w=390, h=844):
    return f'''<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<title>{title}</title>
<script src="./support.js"></script>
</head>
<body>
<x-dc>
<helmet>
{FONTS}
<style>body{{margin:0}}a{{color:inherit}}a:hover{{color:inherit}}</style>
</helmet>
{body}
</x-dc>
<script type="text/x-dc" data-dc-script data-props='{{"$preview":{{"width":{w},"height":{h}}}}}'>
class Component extends DCLogic {{
renderVals() {{ return {{}}; }}
}}
</script>
</body>
</html>
'''
def phone(t, bottom, scrim=False, sheet_=None):
    back = f'<div style="position:absolute;inset:0;overflow:hidden">{backdrop(t)}</div>'
    under = f'<div style="position:absolute;left:0;right:0;bottom:0">{bottom}</div>'
    over = ''
    if scrim:
        over = f'<a href="Main.dc.html" aria-label="닫기" style="position:absolute;inset:0;background:rgba(0,0,0,.32)"></a><div style="position:absolute;left:0;right:0;bottom:0">{sheet_}</div>'
    return f'<div style="position:relative;width:390px;height:844px;overflow:hidden;background:{t["bg"]};font-family:{SANS}">{back}{under}{over}</div>'

files = {}
files['Main.dc.html'] = page('A 작은 바', phone(L, pocket(18) + mini(L, href='ASheet.dc.html')))
files['ASheet.dc.html'] = page('A 펼친 화면', phone(L, pocket(18) + mini(L), True, sheet(L)))
files['B.dc.html'] = page('B 두 줄', phone(L, pocket(24) + deck(L)))
files['Now.dc.html'] = page('지금 화면', '<img src="/_blob/6053dae1bdc3aa40d8b6c070a9f17787" alt="지금의 모바일 재생 바" style="display:block;width:390px;height:844px;object-fit:cover">')

LONG = '새벽 세 시의 부엌에서 혼자 듣는 오래된 라디오 노래'
def state(label, el, t=L):
    return f'<div style="display:flex;flex-direction:column;gap:6px"><div style="padding:0 12px;font:500 12px {SANS};color:{L["sub"]}">{label}</div>{el}</div>'
def output(t):
    row = lambda inner: f'<div style="height:44px;padding:0 14px;display:flex;align-items:center;gap:10px;color:{t["text"]};font:400 13px {SANS}">{inner}</div>'
    return f'<div style="margin:0 12px 0 auto;width:260px;background:{t["paper"]};border:1px solid {t["line"]};border-radius:8px">{row(PHONE+"iPhone")}{row(VOL+track(t,50))}{row("YouTube 영상 고르기")}</div>'
states = (f'<div style="width:390px;height:844px;overflow:hidden;background:#ebe7df;padding-top:20px;box-sizing:border-box;display:flex;flex-direction:column;gap:22px">'
  + state('A · 긴 제목', mini(L, LONG, '긴 이름을 가진 어느 밴드와 그 친구들'))
  + state('A · 재생 준비 중', mini(L, state='pending'))
  + state('A · 알림', mini(L, alert='재생 기기를 찾지 못했어요'))
  + state('A · 다크', mini(D))
  + state('B · 다크', deck(D))
  + state('B · 기기 버튼을 눌렀을 때', output(L))
  + '</div>')
files['States.dc.html'] = page('상태별 모습', states)

boards = {}
order = ['Now.dc.html','Main.dc.html','ASheet.dc.html','B.dc.html','States.dc.html']
titles = {'Now.dc.html':'지금','Main.dc.html':'A · 작은 바 (추천)','ASheet.dc.html':'A · 곡을 누르면 펼침','B.dc.html':'B · 두 줄','States.dc.html':'상태별 모습'}
for i,f in enumerate(order):
    boards[f] = {'x': i*470, 'y': 0, 'w': 390, 'h': 844, 'title': titles[f]}
boards['Main.dc.html']['is_interactive'] = True
boards['ASheet.dc.html']['is_interactive'] = True
canvas = {"v":3,"createdOnFiles":{"v":1,"at":"2026-12-31T00:00:00Z"},"title":"buckit 모바일 재생 바 시안","launch":{"view":"canvas"},"pages":[],"boards":boards,"order":order,"notes":{"head":{"x":0,"y":-260,"text":"모바일 재생 바 시안","kind":"title1","maxW":2270}},"designSystems":[]}
import os
os.makedirs('project', exist_ok=True)
for n,s in files.items():
    io.open('project/'+n,'w',encoding='utf-8',newline='\n').write(s)
io.open('project/canvas.json','w',encoding='utf-8',newline='\n').write(json.dumps(canvas, ensure_ascii=False))

# ── compact opened states ──
def card(t, inner, pad):
    return f'<div style="background:{t["bg"]};border-top:1px solid {t["line"]};border-radius:12px 12px 0 0;padding:{pad};box-shadow:0 -8px 28px rgba(0,0,0,.14)">{inner}</div>'
DOTS = svg('<circle cx="5" cy="12" r="1.3"/><circle cx="12" cy="12" r="1.3"/><circle cx="19" cy="12" r="1.3"/>', 20, 'currentColor')
CHEV = svg('<path d="m6 9 6 6 6-6"/>', 14)
def close(t, label='접기'):
    return f'<a href="Main.dc.html" aria-label="{label}" style="flex:none;width:44px;height:44px;display:flex;align-items:center;justify-content:center;color:{t["text"]}">{DOWN}</a>'

def c1(t):
    seek = f'<div style="height:44px;display:flex;align-items:center;gap:8px">{tm(t,"0:27")}{track(t)}{tm(t,"3:10","right")}</div>'
    tools = (f'<div style="height:48px;display:flex;align-items:center;justify-content:space-between">{btn("좋아요",HEART,t["faded"])}{btn("셔플",SHUF,t["faded"])}{btn("이전 곡",PREV(),t["text"])}{btn("반복",REP,t["faded"])}'
      f'{btn("재생 목록",QUEUE,t["text"])}{btn("재생 기기",PHONE.replace("14","20"),t["text"])}{btn("음량",VOL,t["text"])}{btn("YouTube 영상 고르기","YouTube",t["sub"],58,extra=f"font:500 11px {SANS};")}</div>')
    who = (f'<a href="Main.dc.html" aria-label="접기" style="flex:1;min-width:0;display:flex;align-items:center;gap:10px;text-decoration:none">{cover(44)}'
      f'<div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:2px">'
      f'<div style="display:flex;align-items:center;gap:4px;font:600 15px/1.35 {SERIF};color:{t["text"]};white-space:nowrap;overflow:hidden"><span style="overflow:hidden;text-overflow:ellipsis">Ellery Harbor Line</span>{CHEV}</div>'
      f'<div style="font:400 12px/1.35 {SANS};color:{t["faded"]};white-space:nowrap;overflow:hidden;text-overflow:ellipsis">Mara Venn · iPhone</div></div></a>')
    row = f'<div style="height:64px;display:flex;align-items:center;gap:8px">{who}<div style="flex:none;display:flex">{lyr(t)}{play(t)}{btn("다음 곡",NEXT(),t["text"])}</div></div>'
    return card(t, seek + tools + row, '0 4px 0 12px').replace('height:48px;display:flex;align-items:center;justify-content:space-between', 'height:48px;margin-left:-6px;display:flex;align-items:center;justify-content:space-between')

def c2(t):
    col = (f'<div style="flex:1;min-width:0;height:52px;display:flex;flex-direction:column;justify-content:center;gap:8px">'
      f'<div style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font:600 14px/1.35 {SERIF};color:{t["text"]}">Ellery Harbor Line <span style="font:400 12px {SANS};color:{t["faded"]}">· Mara Venn</span></div>'
      f'<div style="display:flex;align-items:center;gap:8px"><span style="font:400 11px {MONO};color:{t["faded"]}">0:27</span>{track(t)}<span style="font:400 11px {MONO};color:{t["faded"]}">3:10</span></div></div>')
    r1 = f'<div style="height:52px;display:flex;align-items:center;gap:10px">{cover(44)}{col}<div style="flex:none;display:flex;margin-right:-4px">{btn("좋아요",HEART,t["faded"])}{close(t)}</div></div>'
    r2 = (f'<div style="height:48px;display:flex;align-items:center;justify-content:space-between;margin:0 -8px">'
      f'<div style="display:flex">{btn("셔플",SHUF,t["faded"])}{btn("이전 곡",PREV(),t["text"])}{play(t)}{btn("다음 곡",NEXT(),t["text"])}{btn("반복",REP,t["faded"])}</div>'
      f'<div style="display:flex">{lyr(t)}{btn("재생 목록",QUEUE,t["text"])}{btn("더 보기",DOTS,t["text"])}</div></div>')
    return card(t, r1 + r2, '8px 12px 4px')

extra = {'C1.dc.html': page('펼침 · 더 낮게 1', phone(L, pocket(18) + mini(L), True, c1(L))),
         'C2.dc.html': page('펼침 · 더 낮게 2', phone(L, mini(L), True, c2(L)))}
for n,s in extra.items():
    io.open('project/'+n,'w',encoding='utf-8',newline='\n').write(s)
for i,(f,title) in enumerate([('C1.dc.html','펼침 C1 · 작은 바 위로 두 줄 (약 156px)'), ('C2.dc.html','펼침 C2 · 두 줄 (약 112px, 가장 낮음)')]):
    canvas['boards'][f] = {'x': 940 + i*470, 'y': 964, 'w': 390, 'h': 844, 'title': title, 'is_interactive': True}
    canvas['order'].append(f)
canvas['boards']['ASheet.dc.html']['title'] = 'A · 곡을 누르면 펼침 (약 260px)'
io.open('project/canvas.json','w',encoding='utf-8',newline='\n').write(json.dumps(canvas, ensure_ascii=False))

def body_of(n):
    return io.open('project/'+n,encoding='utf-8').read().split('</helmet>')[1].split('</x-dc>')[0]
def label(s):
    return f'<div style="height:36px;display:flex;align-items:center;justify-content:center;font:600 14px {SANS};color:#1a1a1a;background:#fff">{s}</div>'
cmp_ = ''.join(f'<div style="flex:none">{label(s)}<div style="height:404px;overflow:hidden"><div style="margin-top:-440px">{body_of(n)}</div></div></div>' for n,s in [('ASheet.dc.html','처음 안 · 약 260px'),('C1.dc.html','C1 · 약 156px'),('C2.dc.html','C2 · 약 112px')])
io.open('compare.html','w',encoding='utf-8').write(f'<!doctype html><meta charset="utf-8">{FONTS}<body style="margin:0;display:flex;gap:16px;background:#999;font-family:sans-serif">{cmp_}')
