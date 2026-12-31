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
def backdrop(t):
    blk = lambda w,h: f'<div style="width:{w}px;height:{h}px;flex:none;border-radius:4px;background:{t["block"]}"></div>'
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
import os
HERE = os.path.dirname(os.path.abspath(__file__))
T = L
TINT, TINT_SUB, TINT_OFF = '#27504b', '#cfe0dc', '#9dbcb6'   # cover colour, darkened for text
STAR = 'M12 3.800l2.500 5.200 5.700.8-4.100 4 1 5.700-5.100-2.700-5.100 2.700 1-5.700-4.100-4 5.700-.8Z'
def star(on, s=22):
    return svg(f'<path d="{STAR}"/>', s, T['accent'] if on else 'none', T['accent'] if on else T['faded'], 1.4)
HEART_ON = svg('<path d="M12 20s-7.500-4.600-7.500-10.200A4.3 4.3 0 0 1 12 7a4.3 4.3 0 0 1 7.500 2.8C19.500 15.400 12 20 12 20Z"/>', 22, T['accent'], T['accent'])
DOTS = svg('<circle cx="5" cy="12" r="1.300"/><circle cx="12" cy="12" r="1.300"/><circle cx="19" cy="12" r="1.300"/>', 20, 'currentColor')
X = lambda s=20: svg('<path d="M6 6l12 12M18 6 6 18"/>', s)
DISC = svg('<circle cx="12" cy="12" r="8.500"/><circle cx="12" cy="12" r="2.500"/>')
PERSON = svg('<circle cx="12" cy="8.500" r="3.500"/><path d="M5 20c.6-4 3.400-6 7-6s6.400 2 7 6"/>')
SHARE = svg('<path d="M12 15V4M8 7.500 12 4l4 3.500M6 11v9h12v-9"/>')
VIDEO = svg('<rect x="3.500" y="6" width="17" height="12" rx="2.500"/><path d="m10.500 9.500 4 2.500-4 2.500Z" fill="currentColor"/>')
BAG20 = svg('<path d="M5 9h14l-1.200 11H6.200ZM9 9V7a3 3 0 0 1 6 0v2"/>')
PANEL = svg('<rect x="3.500" y="5" width="17" height="14" rx="1.500"/><path d="M14.500 5v14"/>')
LYRICS = svg('<path d="M4 6h16M4 10.700h11M4 15.300h14M4 20h7"/>')
WIN = svg('<path d="M20 11V6H4v12h7"/><rect x="13" y="13.500" width="8" height="6" rx="1" fill="currentColor"/>')
PIN = svg('<path d="M9 4h6l-.7 6 3.200 3.500H6.500L9.700 10ZM12 13.500V20"/>', 17)
MIN = svg('<path d="M6 12h12"/>', 17)
RIGHT = svg('<path d="m9 6 6 6-6 6"/>', 16)

def art(w, h=None, r=3, k=0):
    """Drawn stand-in covers (no real artwork). k picks one of four."""
    h = h or w
    bg, a, b = [('#4f8f87','#e9dfc8','#27504b'), ('#b9785a','#f0dcc0','#7a4632'), ('#5d6a8c','#d9d3c4','#363f58'), ('#8a8a5c','#ece5cd','#55552f')][k]
    pic = [f'<circle cx="66" cy="38" r="13" fill="{a}"/><path d="M0 62h100v38H0Z" fill="{b}"/><path d="M52 70h28M56 77h20M61 84h10" stroke="{a}" stroke-width="1.600"/>',
           f'<path d="M0 100 38 34l26 40 14-20 22 46Z" fill="{b}"/><circle cx="24" cy="24" r="8" fill="{a}"/>',
           f'<path d="M20 0h16v100H20ZM48 0h6v100h-6ZM66 0h22v100H66Z" fill="{b}"/><path d="M0 48h100" stroke="{a}" stroke-width="3"/>',
           f'<circle cx="50" cy="50" r="32" fill="{b}"/><circle cx="50" cy="50" r="17" fill="{a}"/>'][k]
    return f'<svg aria-hidden="true" width="{w}" height="{h}" viewBox="0 0 100 100" preserveAspectRatio="xMidYMid slice" style="flex:none;display:block;border-radius:{r}px;background:{bg}"><rect width="100" height="100" fill="{bg}"/>{pic}</svg>'

def link(href, label, inner, style=''):
    return f'<a href="{href}" aria-label="{label}" style="flex:none;width:44px;height:44px;display:flex;align-items:center;justify-content:center;color:{T["text"]};{style}">{inner}</a>'
def txt(s, size=13, c=None, w=400, f=SANS, lh=1.45, extra=''):
    return f'<div style="font:{w} {size}px/{lh} {f};color:{c or T["text"]};{extra}">{s}</div>'
def ghost(s, icon='', c=None, extra=''):
    c = c or T['text']
    return f'<button type="button" style="height:44px;padding:0 14px;border:1px solid {T["line"]};border-radius:999px;background:none;color:{c};display:flex;align-items:center;justify-content:center;gap:7px;font:500 13px {SANS};white-space:nowrap;cursor:pointer;{extra}">{icon}{s}</button>'
def seek(h=44, knob=True):
    k = f'<span style="position:absolute;left:14%;top:50%;width:12px;height:12px;margin:-6px 0 0 -6px;border-radius:50%;background:{T["accent"]}"></span>' if knob else ''
    return (f'<div role="slider" tabindex="0" aria-label="재생 위치" aria-valuemin="0" aria-valuemax="190" aria-valuenow="27" aria-valuetext="0:27 / 3:10" style="position:relative;flex:1;height:{h}px;display:flex;align-items:center">{track(T)}{k}</div>')

SONG = [('The harbor keeps a light for me', '항구는 나를 위해 불을 켜 두고'), ('I count the boats by sound', '나는 소리로 배를 센다'),
        ('And every line you left untied', '네가 묶지 않고 간 밧줄마다'), ('Still pulls the morning round', '아직도 아침을 끌어당긴다'),
        ('So let the water say your name', '그러니 물결이 네 이름을 부르게 둬')]
def lyric(i, now, size=19):
    en, ko = SONG[i]
    a, b = ('#fff', TINT_SUB) if i == now else (TINT_OFF, TINT_OFF)
    return f'<div style="display:flex;flex-direction:column;gap:2px">{txt(en, size, a, 600, SERIF, 1.35)}{txt(ko, 13, b)}</div>'
def lyrics_card(rows, now=1):
    head = (f'<div style="height:44px;display:flex;align-items:center;justify-content:space-between;color:#fff">{txt("가사", 14, "#fff", 600)}'
      f'<button type="button" style="height:44px;padding:0;border:0;background:none;color:#fff;display:flex;align-items:center;gap:2px;font:500 13px {SANS};cursor:pointer">전체 보기{RIGHT}</button></div>')
    return f'<section aria-label="가사" style="background:{TINT};border-radius:8px;padding:6px 12px 18px 18px"><div>{head}</div><div style="display:flex;flex-direction:column;gap:12px;padding-top:4px">{"".join(lyric(i, now) for i in rows)}</div></section>'

def sect(title, right, inner, pad='6px 12px 16px 18px'):
    return (f'<section aria-label="{title}" style="background:{T["paper"]};border-radius:8px;padding:{pad}"><div style="height:44px;display:flex;align-items:center;justify-content:space-between">{txt(title, 14, w=600)}'
      f'<button type="button" style="height:44px;padding:0;border:0;background:none;color:{T["sub"]};display:flex;align-items:center;gap:2px;font:400 13px {SANS};cursor:pointer">{right}{RIGHT}</button></div>{inner}</section>')
def stars(n=0, w=44):
    return ''.join(btn(f'{i}점 주기', star(i <= n), T['text'], w, 44) for i in range(1, 6))
def review(name, score, s):
    return f'<div style="display:flex;flex-direction:column;gap:2px;padding:10px 6px 10px 0;border-top:1px solid {T["line"]}"><div style="display:flex;align-items:center;gap:6px">{txt(name, 12, T["sub"], 500)}<span style="display:flex">{star(True, 13)}</span>{txt(score, 12, T["sub"], f=MONO)}</div>{txt(s, 14)}</div>'
REV = [('물결', '4.5', '밤에 걸으면서 듣기 좋은 앨범이에요.'), ('느린우체통', '4.0', '뒤로 갈수록 조용해지는 흐름이 좋아요.')]
def score(size=40):
    return f'<div style="display:flex;align-items:baseline;gap:8px">{txt("4.2", size, w=600, f=SERIF, lh=1.1)}{txt("12명이 평가", 13, T["sub"])}</div>'
def album_card():
    mine = f'<div style="display:flex;align-items:center;justify-content:space-between;border-top:1px solid {T["line"]};margin-top:12px;padding:6px 0">{txt("내 별점", 13, T["sub"])}<div style="display:flex">{stars()}</div></div>'
    top = f'<div style="display:flex;align-items:center;justify-content:space-between;padding-right:6px">{score()}{ghost("버킷에 담기", BAG)}</div>'
    return sect('이 앨범의 평가', '감상 모두', top + mine + ''.join(review(*r) for r in REV))
def artist_card():
    al = ''.join(f'<a href="#" style="flex:none;width:104px;display:flex;flex-direction:column;gap:6px;text-decoration:none">{art(104, k=k)}{txt(n, 13, w=500, extra="white-space:nowrap;overflow:hidden;text-overflow:ellipsis")}</a>' for k, n in [(1, 'Low Tide Rooms'), (2, 'Paper Ferries'), (3, 'Salt Almanac')])
    return sect('Mara Venn의 앨범', '아티스트', f'<div style="display:flex;gap:12px;overflow:hidden">{al}</div>', '6px 12px 16px 18px')

def mini1():
    who = f'<a href="S1Open.dc.html" aria-label="Ellery Harbor Line, Mara Venn. 플레이어 열기" style="flex:1;min-width:0;height:56px;display:flex;align-items:center;gap:10px;text-decoration:none">{art(44, r=4)}{names(T, "Ellery Harbor Line", "Mara Venn · iPhone")}</a>'
    return (f'<div role="region" aria-label="재생 바" style="position:relative;margin:0 8px 8px;height:60px;box-sizing:border-box;border-radius:8px;background:{T["paper"]};border:1px solid {T["line"]};overflow:hidden;box-shadow:0 6px 20px rgba(0,0,0,.12)">'
      f'<div style="height:56px;padding:0 6px 0 7px;display:flex;align-items:center;gap:4px">{who}{btn("좋아요 취소", HEART_ON, T["accent"])}{btn("일시정지", PLAY_PAUSE(24), T["text"])}</div>'
      f'<div style="position:absolute;left:8px;right:8px;bottom:0;height:2px;background:{T["line"]}"><div style="width:14%;height:2px;background:{T["accent"]}"></div></div></div>')
def pocket1():
    return f'<div style="display:flex;justify-content:flex-end;padding:0 14px 12px"><button type="button" style="height:44px;padding:0 14px;border:0;border-radius:999px;background:#1a1a1a;color:#f5f3ee;display:flex;align-items:center;gap:8px;font:500 11px {MONO};letter-spacing:.08em;box-shadow:0 8px 22px rgba(0,0,0,.22);cursor:pointer">{BAG}POCKET<span style="width:19px;height:19px;border-radius:50%;background:#c8332b;display:flex;align-items:center;justify-content:center">0</span></button></div>'
def screen(inner, w=390, h=844):
    return f'<div style="position:relative;width:{w}px;height:{h}px;overflow:hidden;background:{T["bg"]};color:{T["text"]};font-family:{SANS}">{inner}</div>'

def openbody(menu_href='S1Menu.dc.html'):
    head = f'<div style="height:52px;padding:0 10px;display:flex;align-items:center;justify-content:space-between">{link("S1Mini.dc.html", "플레이어 닫기", DOWN)}{txt("대기열에서 재생 중", 13, T["sub"], 500)}{link(menu_href, "더 보기", DOTS)}</div>'
    # neighbours peek in at both edges: the visible hint that the cover swipes
    cov = f'<div style="height:310px;margin-top:8px;display:flex;justify-content:center;gap:12px;overflow:hidden">{art(310, k=1, r=4)}{art(310, r=4)}{art(310, k=2, r=4)}</div>'
    who = f'<div style="height:56px;margin-top:18px;padding:0 14px 0 24px;display:flex;align-items:center;gap:8px">{names(T, "Ellery Harbor Line", "Mara Venn", 23, 15)}{btn("좋아요 취소", HEART_ON.replace("22","26"), T["accent"])}</div>'
    sk = f'<div style="margin-top:6px;padding:0 24px;position:relative;height:52px"><div style="display:flex">{seek()}</div><div style="position:absolute;left:24px;right:24px;top:32px;display:flex;justify-content:space-between">{tm(T,"0:27")}{tm(T,"3:10","right")}</div></div>'
    ctr = f'<div style="height:64px;padding:0 14px;display:flex;align-items:center;justify-content:space-between">{btn("셔플", SHUF, T["faded"])}{btn("이전 곡", PREV(30), T["text"], 52, 52)}{play(T, 64)}{btn("다음 곡", NEXT(30), T["text"], 52, 52)}{btn("반복", REP, T["faded"])}</div>'
    dev = f'<div style="height:44px;margin-top:8px;padding:0 14px 0 24px;display:flex;align-items:center;justify-content:space-between"><button type="button" aria-label="재생 기기와 음량, iPhone" style="height:44px;padding:0;border:0;background:none;display:flex;align-items:center;gap:7px;color:{T["sub"]};font:400 13px {SANS};cursor:pointer">{SPEAKER}iPhone</button>{btn("대기열", QUEUE, T["text"])}</div>'
    return f'<div style="padding-top:8px">{head}{cov}{who}{sk}{ctr}{dev}<div style="padding:14px 16px 0">{lyrics_card([0,1,2,3])}</div></div>'

def scrollbody():
    bar = (f'<div style="position:absolute;left:0;right:0;top:0;height:64px;box-sizing:border-box;padding:0 10px;display:flex;align-items:center;gap:4px;background:{T["bg"]};border-bottom:1px solid {T["line"]}">'
      f'{link("S1Mini.dc.html", "플레이어 닫기", DOWN)}{names(T, "Ellery Harbor Line", "Mara Venn", 16)}{btn("일시정지", PLAY_PAUSE(24), T["text"])}{link("S1Menu.dc.html", "더 보기", DOTS)}</div>')
    return f'<div style="padding:76px 16px 0;display:flex;flex-direction:column;gap:12px">{lyrics_card([1,2,3])}{album_card()}{artist_card()}</div>{bar}'

def menubody():
    row = lambda icon, s, sub='': f'<button type="button" style="width:100%;height:52px;padding:0 20px;border:0;background:none;color:{T["text"]};display:flex;align-items:center;gap:16px;font:400 16px {SANS};text-align:left;cursor:pointer">{icon}<span style="flex:1">{s}</span><span style="font:400 13px {SANS};color:{T["faded"]}">{sub}</span></button>'
    head = f'<div style="height:72px;padding:0 10px 0 20px;display:flex;align-items:center;gap:12px;border-bottom:1px solid {T["line"]}">{art(48)}{names(T, "Ellery Harbor Line", "Mara Venn", 17, 13)}{link("S1Open.dc.html", "메뉴 닫기", X())}</div>'
    rows = row(DISC, '앨범으로 가기') + row(PERSON, '아티스트로 가기') + row(star(False, 20).replace(T['faded'], 'currentColor').replace('1.4', '1.7'), '앨범 별점 남기기', '아직 없음') + row(BAG20, '버킷에 담기') + row(SHARE, '공유하기') + row(VIDEO, 'YouTube 영상 고르기')
    return (f'<div inert aria-hidden="true">{openbody()}</div><a href="S1Open.dc.html" aria-label="메뉴 닫기" style="position:absolute;inset:0;background:rgba(0,0,0,.45)"></a>'
      f'<div role="dialog" aria-label="곡 메뉴" style="position:absolute;left:0;right:0;bottom:0;background:{T["bg"]};border-radius:12px 12px 0 0;padding:4px 0 20px">{head}<div style="padding-top:8px">{rows}</div></div>')

def web():
    blk = lambda w, h: f'<div style="width:{w}px;height:{h}px;border-radius:4px;background:{T["block"]}"></div>'
    head = lambda s: f'<div style="padding-bottom:12px;border-bottom:1px solid {T["text"]};font:500 26px/1.3 {SERIF}">{s}</div>'
    top = f'<div style="height:56px;box-sizing:border-box;border-bottom:1px solid {T["line"]};display:flex;align-items:center;justify-content:center;font:600 24px {SERIF}">bucki<span style="color:{T["accent"]}">t</span></div>'
    alb = ''.join(f'<div style="display:flex;flex-direction:column;gap:8px">{blk(159,159)}{blk(120,11)}</div>' for _ in range(5))
    main = (f'<div style="position:absolute;left:0;top:56px;width:940px;height:584px;box-sizing:border-box;overflow:hidden;padding:40px 40px 0;display:flex;flex-direction:column;gap:20px">{head("오늘의 곡")}<div style="display:flex;gap:16px">{blk(112,112)}<div style="display:flex;flex-direction:column;gap:10px;padding-top:36px">{blk(240,14)}{blk(150,11)}</div></div><div style="height:12px"></div>{head("12월 31일에 나온 앨범")}<div style="display:flex;gap:16px">{alb}</div></div>')
    q = lambda label, ic, on=False: btn(label, ic, T['accent'] if on else T['text'], 36, 44, '' if not on else '').replace('<button ', '<button aria-pressed="true" ' if on else '<button ')
    panel = (f'<aside aria-label="지금 재생 중" style="position:absolute;right:0;top:56px;width:340px;height:584px;box-sizing:border-box;border-left:1px solid {T["line"]};overflow:hidden;background:{T["bg"]}">'
      f'<div style="height:48px;padding:0 8px 0 20px;display:flex;align-items:center">{txt("대기열에서 재생 중", 13, T["sub"], 500, extra="flex:1")}{btn("더 보기", DOTS, T["text"], 40)}{btn("패널 닫기", X(18), T["text"], 40)}</div>'
      f'<div style="padding:0 20px">{art(300, 264, 4)}<div style="height:68px;display:flex;align-items:center">{names(T, "Ellery Harbor Line", "Mara Venn", 20, 14)}</div>'
      f'<section aria-label="이 앨범의 평가" style="background:{T["paper"]};border-radius:8px;padding:14px 16px"><div style="display:flex;align-items:center;justify-content:space-between">{txt("이 앨범의 평가", 14, w=600)}</div>'
      f'<div style="display:flex;align-items:center;justify-content:space-between;margin:6px 0 4px">{score(30)}<div aria-label="내 별점" role="group" style="display:flex;margin-right:-4px">{stars(0, 26)}</div></div>'
      f'{"".join(review(*r) for r in REV)}</section></div></aside>')
    left = f'<div style="width:330px;display:flex;align-items:center;gap:12px">{art(52)}<div style="min-width:0">{names(T, "Ellery Harbor Line", "Mara Venn")}</div>{btn("좋아요 취소", HEART_ON, T["accent"])}</div>'
    mid = (f'<div style="flex:1;min-width:0;display:flex;flex-direction:column;align-items:center"><div style="height:44px;display:flex;align-items:center;gap:6px">{btn("셔플", SHUF, T["faded"])}{btn("이전 곡", PREV(), T["text"])}{play(T, 38)}{btn("다음 곡", NEXT(), T["text"])}{btn("반복", REP, T["faded"])}</div>'
      f'<div style="width:100%;height:20px;display:flex;align-items:center;gap:6px">{tm(T,"0:27","right")}{seek(20)}{tm(T,"3:10")}</div></div>')
    vol = f'<div role="slider" tabindex="0" aria-label="음량" aria-valuemin="0" aria-valuemax="100" aria-valuenow="60" style="width:76px;height:44px;margin:0 6px 0 2px;display:flex;align-items:center">{track(T, 60).replace(T["accent"], T["text"])}</div>'
    right = f'<div style="width:330px;display:flex;align-items:center;justify-content:flex-end">{q("지금 재생 중 패널", PANEL, True)}{btn("가사 열기", "가사", T["text"], 40, extra=f"font:600 13px {SANS};")}{q("대기열", QUEUE)}{q("재생 기기", SPEAKER)}{q("음소거", VOL)}{vol}{q("작은 창으로 열기", WIN)}</div>'
    bar = f'<div role="region" aria-label="재생 바" style="position:absolute;left:0;right:0;bottom:0;height:80px;box-sizing:border-box;border-top:1px solid {T["line"]};background:{T["bg"]};padding:0 16px;display:flex;align-items:center;gap:32px">{left}{mid}{right}</div>'
    return screen(top + main + panel + bar, 1280, 720)

def win():
    s = lambda label, ic, c=None: btn(label, ic, c or T['text'], 34, 36)
    bar = f'<div style="height:36px;padding:0 4px 0 12px;display:flex;align-items:center">{txt("Buckit", 12, T["sub"], 500, extra="flex:1")}{s("버킷에서 고르기", BAG)}{s("항상 위", PIN, T["accent"])}{s("최소화", MIN)}{s("닫기", X(17))}</div>'
    who = f'<div style="height:60px;padding:0 8px 0 16px;display:flex;align-items:center">{names(T, "Ellery Harbor Line", "Mara Venn", 17, 13)}{btn("좋아요 취소", HEART_ON, T["accent"])}</div>'
    sk = f'<div style="height:28px;padding:0 16px;display:flex;align-items:center;gap:4px">{tm(T,"0:27")}{seek(28)}{tm(T,"3:10","right")}</div>'
    ctl = f'<div style="height:60px;padding:0 10px;display:flex;align-items:center;justify-content:space-between">{btn("재생 기기와 음량", SPEAKER, T["text"])}{btn("가사 열기", "가사", T["text"], extra=f"font:600 13px {SANS};")}{btn("이전 곡", PREV(), T["text"])}{play(T, 48)}{btn("다음 곡", NEXT(), T["text"])}{btn("대기열", QUEUE, T["text"])}{btn("더 보기", DOTS, T["text"])}</div>'
    return screen(f'{bar}{art(360, 368, 0)}{who}{sk}{ctl}', 360, 560)

under = f'<div style="position:absolute;inset:0">{backdrop(T)}</div><div style="position:absolute;left:0;right:0;bottom:0">{pocket1()}{mini1()}</div>'
OUT = [('S1Mini', '모바일 · 작은 바', screen(under), 390, 844), ('S1Open', '모바일 · 열린 플레이어', screen(openbody()), 390, 844),
       ('S1Scroll', '모바일 · 아래로 내린 모습', screen(scrollbody()), 390, 844), ('S1Menu', '모바일 · ⋯ 메뉴', screen(menubody()), 390, 844),
       ('S1Web', '브라우저 · 아래 바와 오른쪽 패널', web(), 1280, 720), ('S1Win', '데스크톱 앱 · 작은 창', win(), 360, 560)]
def write(n, s): io.open(os.path.join(HERE, n), 'w', encoding='utf-8', newline='\n').write(s)
for n, t, b, w, h in OUT: write(n + '.dc.html', page(t, b, w, h))
write('manifest.json', json.dumps([dict(file=n + '.dc.html', title=t, w=w, h=h) for n, t, b, w, h in OUT], ensure_ascii=False, indent=1))
write('check.html', f'<!doctype html><html lang="ko"><meta charset="utf-8">{FONTS}<style>a{{color:inherit}}</style><body style="margin:0;padding:16px;background:#999;display:flex;flex-wrap:wrap;gap:16px;width:1680px">' + ''.join(f'<div id="{n}" style="flex:none">{b}</div>' for n, t, b, w, h in OUT))
