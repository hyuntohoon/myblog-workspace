# A2: Apple Music-style structure in buckit's look. Helpers copied from ../gen.py.
import io, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
T = dict(bg='#f5f3ee', paper='#ebe7df', text='#1a1a1a', sub='#5a5651', faded='#69645b', line='rgba(26,26,26,.18)', soft='rgba(26,26,26,.10)', accent='#c8332b', block='#dfded9')
SANS = "'IBM Plex Sans KR','IBM Plex Sans',sans-serif"
SERIF = "'Newsreader','Noto Serif KR',serif"
MONO = "'IBM Plex Mono',monospace"
FONTS = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans+KR:wght@400;500;600&family=Newsreader:wght@500;600&family=Noto+Serif+KR:wght@500;600&display=swap">'
TITLE, ARTIST = 'Ellery Harbor Line', 'Mara Venn'
FLEX = 'display:flex;align-items:center;'
CUT = 'white-space:nowrap;overflow:hidden;text-overflow:ellipsis'

def svg(body, size=20, fill='none', sw=1.7):
    return f'<svg aria-hidden="true" width="{size}" height="{size}" viewBox="0 0 24 24" fill="{fill}" stroke="currentColor" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" style="display:block;flex:none">{body}</svg>'
PAUSE = lambda s: svg('<path d="M9 5v14M15 5v14"/>', s, sw=2.6)
NEXT = lambda s=22: svg('<path d="M6 5.5 15.5 12 6 18.5Z"/><path d="M18 5v14"/>', s, 'currentColor', 1.8)
PREV = lambda s=22: svg('<path d="M18 5.5 8.5 12 18 18.5Z"/><path d="M6 5v14"/>', s, 'currentColor', 1.8)
HEART = lambda s=22: svg('<path d="M12 20s-7.5-4.6-7.5-10.2A4.3 4.3 0 0 1 12 7a4.3 4.3 0 0 1 7.5 2.8C19.5 15.4 12 20 12 20Z"/>', s)
SHUF = svg('<path d="M3 7h3.5c5 0 6 10 11 10H21M3 17h3.5c1.7 0 2.9-1.1 3.8-2.6M13.7 9.6c.9-1.5 2.1-2.6 3.8-2.6H21M18 4l3 3-3 3M18 14l3 3-3 3"/>')
REP = svg('<path d="M17 3l3 3-3 3M4 11v-1a4 4 0 0 1 4-4h12M7 21l-3-3 3-3M20 13v1a4 4 0 0 1-4 4H4"/>')
QUEUE = svg('<path d="M4 7h16M4 12h10M4 17h10M17 13.5v7l4-3.5Z"/>')
LYRIC = svg('<path d="M4 5h16v11h-8l-4 4v-4H4ZM8 9h8M8 12.5h5"/>')
VOL = lambda s=20: svg('<path d="M4 9.5h3.5L12 6v12l-4.5-3.5H4ZM16 9a4 4 0 0 1 0 6M18.5 6.5a8 8 0 0 1 0 11"/>', s)
VOLLOW = svg('<path d="M7 9.5h3.5L15 6v12l-4.5-3.5H7Z"/>', 16)
PHONE = svg('<rect x="7" y="3" width="10" height="18" rx="2"/><path d="M11 18h2"/>')
LAPTOP = svg('<rect x="5" y="5" width="14" height="10" rx="1.5"/><path d="M3 19h18"/>')
BAG = lambda s=16: svg('<path d="M5 9h14l-1.2 11H6.2ZM9 9V7a3 3 0 0 1 6 0v2"/>', s)
DOTS = svg('<circle cx="5" cy="12" r="1.3"/><circle cx="12" cy="12" r="1.3"/><circle cx="19" cy="12" r="1.3"/>', 20, 'currentColor')
X = lambda s=16: svg('<path d="M6 6l12 12M18 6 6 18"/>', s)
GRIP = svg('<path d="M5 9h14M5 15h14"/>', 18)
DISC = svg('<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="2"/>', 18)
MAN = svg('<circle cx="12" cy="8" r="3.5"/><path d="M5 20c.6-4 3.2-6 7-6s6.4 2 7 6"/>', 18)
STAR = svg('<path d="m12 4 2.5 5.2 5.7.8-4.1 4 1 5.7L12 17l-5.1 2.7 1-5.7-4.1-4 5.7-.8Z"/>', 18)
SHARE = svg('<path d="M12 15V4M8 7.5 12 4l4 3.5M6 11v9h12v-9"/>', 18)
VIDEO = svg('<rect x="3" y="6" width="18" height="12" rx="3"/><path d="m10.5 9.5 4 2.5-4 2.5Z"/>', 18)
PIN = svg('<path d="M9 4h6l-1 6 3 3H7l3-3ZM12 13v7"/>', 15)
MINUS = svg('<path d="M6 12h12"/>', 15)

def btn(label, inner, c=None, w=44, h=44, extra=''):
    return f'<button type="button" aria-label="{label}" style="flex:none;width:{w}px;height:{h}px;padding:0;border:0;background:none;color:{c or T["text"]};display:flex;align-items:center;justify-content:center;cursor:pointer;{extra}">{inner}</button>'
def play(size):
    return btn('일시정지', PAUSE(size*5//11), T['bg'], size, size, f'border-radius:50%;background:{T["text"]};')
def cover(s, r=3):
    # Invented artwork: a low sun over a harbour line.
    return (f'<svg aria-hidden="true" width="{s}" height="{s}" viewBox="0 0 100 100" style="display:block;flex:none;border-radius:{r}px">'
      '<rect width="100" height="100" fill="#4f8f87"/><circle cx="66" cy="52" r="17" fill="#e9dcc0"/><rect y="58" width="100" height="42" fill="#2f625e"/>'
      '<path d="M0 58h100" stroke="#1d3f3d" stroke-width="1.2"/><path d="M50 66h32M55 73h22M60 80h12" stroke="#e9dcc0" stroke-width="1.6"/></svg>')
def names(size=15, asize=12):
    return (f'<div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:2px"><div style="font:600 {size}px/1.35 {SERIF};color:{T["text"]};{CUT}">{TITLE}</div>'
      f'<div style="font:400 {asize}px/1.35 {SANS};color:{T["faded"]};{CUT}">{ARTIST}</div></div>')
def slider(label, pct, text, color, h=44, knob=10):
    k = f'<div style="position:absolute;left:{pct}%;top:50%;width:{knob}px;height:{knob}px;margin:-{knob/2}px 0 0 -{knob/2}px;border-radius:50%;background:{color}"></div>'
    return (f'<div role="slider" tabindex="0" aria-label="{label}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="{pct}" aria-valuetext="{text}" style="position:relative;flex:1;min-width:0;height:{h}px;{FLEX}cursor:pointer">'
      f'<div style="width:100%;height:3px;background:{T["line"]}"><div style="width:{pct}%;height:3px;background:{color}"></div></div>{k}</div>')
def tm(s):
    return f'<span style="flex:none;font:400 11px {MONO};color:{T["faded"]}">{s}</span>'
def seek(pct=14, now='0:27', h=44):
    return slider('재생 위치', pct, f'{now} / 3:10', T['accent'], h)
def volume(h=44):
    return f'<div style="height:{h}px;{FLEX}gap:12px;color:{T["faded"]}">{VOLLOW}{slider("음량", 60, "60%", T["sub"], h)}{VOL(18)}</div>'

def page(title, body, w, h):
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
def frame(w, h, inner, extra=''):
    return f'<div style="position:relative;width:{w}px;height:{h}px;overflow:hidden;box-sizing:border-box;background:{T["bg"]};color:{T["text"]};font-family:{SANS};{extra}">{inner}</div>'
blk = lambda w, h: f'<div style="flex:none;width:{w}px;height:{h}px;border-radius:4px;background:{T["block"]}"></div>'
head = lambda s: f'<div style="padding:0 0 12px;border-bottom:1px solid {T["text"]};font:500 26px/1.3 {SERIF}">{s}</div>'
LOGO = f'<span style="font:600 22px {SERIF}">bucki<span style="color:{T["accent"]}">t</span></span>'
def pocket(style):
    return f'<button type="button" style="{style}height:44px;padding:0 14px;border:0;border-radius:999px;background:#1a1a1a;color:#f5f3ee;{FLEX}gap:8px;font:500 11px {MONO};letter-spacing:.08em;box-shadow:0 8px 22px rgba(0,0,0,.22);cursor:pointer">{BAG()}POCKET<span style="width:19px;height:19px;border-radius:50%;background:#c8332b;display:flex;align-items:center;justify-content:center">0</span></button>'

def backdrop(n, pad, covers):
    return (f'<div style="height:52px;border-bottom:1px solid {T["line"]};{FLEX}justify-content:center">{LOGO}</div>'
      f'<div style="padding:{pad}px 20px 0;display:flex;flex-direction:column;gap:22px">{head("오늘의 곡")}<div style="display:flex;gap:14px">{blk(88,88)}<div style="display:flex;flex-direction:column;gap:8px;padding-top:28px">{blk(180,14)}{blk(120,11)}</div></div></div>'
      f'<div style="padding:{pad}px 20px 0;display:flex;flex-direction:column;gap:22px">{head("12월 31일에 나온 앨범")}<div style="display:flex;gap:14px;overflow:hidden">{blk(covers,covers)*n}</div></div>')

# ── mobile ──
def mini():
    bar = (f'<div style="position:absolute;left:10px;right:10px;bottom:22px;height:64px;box-sizing:border-box;border:1px solid {T["line"]};border-radius:8px;overflow:hidden;background:{T["paper"]};box-shadow:0 8px 24px rgba(0,0,0,.14);{FLEX}padding:0 6px 0 9px">'
      f'<a href="A2Open.dc.html" aria-label="{TITLE}, {ARTIST}. 플레이어 열기" style="flex:1;min-width:0;height:62px;{FLEX}gap:11px;text-decoration:none">{cover(44)}{names()}</a>'
      f'{btn("일시정지", PAUSE(24), w=48, h=48)}{btn("다음 곡", NEXT(), w=48, h=48)}'
      f'<div style="position:absolute;left:0;right:0;bottom:0;height:2px;background:{T["line"]}"><div style="width:14%;height:2px;background:{T["accent"]}"></div></div></div>')
    return frame(390, 844, backdrop(3, 56, 128) + pocket('position:absolute;right:16px;bottom:100px;') + bar)

def switches(active, device, icon, h=56, live=True):
    def one(key, ic, text, on_label, href):
        on = key == active
        c = T['accent'] if on else T['sub']
        inner = f'{ic}<span style="font:{600 if on else 400} 11px/1.3 {SANS};border-bottom:1.5px solid {c if on else "transparent"}">{text}</span>'
        st = f'flex:1;min-width:0;height:{h}px;padding:0;border:0;background:none;color:{c};display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;text-decoration:none;cursor:pointer'
        if href and live:
            return f'<a href="{"A2Open.dc.html" if on else href}" aria-label="{on_label} {"닫기" if on else "보기"}" style="{st}">{inner}</a>'
        pressed = f' aria-pressed="{"true" if on else "false"}"' if key != 'device' else ''
        return f'<button type="button" aria-label="{on_label}"{pressed} style="{st}">{inner}</button>'
    return (f'<div style="height:{h}px;display:flex">{one("lyrics", LYRIC, "가사", "가사", "A2Lyrics.dc.html")}'
      f'{one("device", icon, device, f"재생 기기 바꾸기, 지금 {device}", None)}{one("queue", QUEUE, "대기열", "대기열", "A2Queue.dc.html")}</div>')

def likemore(w=44):
    return f'<div style="flex:none;display:flex;margin-right:-10px">{btn("좋아요", HEART(), T["sub"], w)}{btn("곡 메뉴 더 보기", DOTS, T["text"], w)}</div>'
def small_head(size=52):
    return f'<div style="height:{size+8}px;{FLEX}gap:12px">{cover(size)}{names(17,13)}{likemore()}</div>'

def player(top, active=None, pct=14, now='0:27'):
    # Everything below `top` keeps the same place in all three views.
    grab = f'<a href="A2Mini.dc.html" aria-label="플레이어 닫기" style="position:absolute;left:0;right:0;top:20px;height:44px;display:flex;align-items:center;justify-content:center"><span style="width:40px;height:4px;border-radius:2px;background:{T["faded"]};opacity:.55"></span></a>'
    area = f'<div style="position:absolute;left:24px;right:24px;top:68px;height:438px">{top}</div>'
    ctl = (f'<div style="position:absolute;left:24px;right:24px;top:514px"><div style="height:44px;display:flex">{seek(pct, now)}</div><div style="margin-top:-8px;display:flex;justify-content:space-between">{tm(now)}{tm("3:10")}</div></div>'
      f'<div style="position:absolute;left:24px;right:24px;top:580px;height:72px;{FLEX}justify-content:center;gap:36px">{btn("이전 곡", PREV(30), w=56, h=56)}{play(68)}{btn("다음 곡", NEXT(30), w=56, h=56)}</div>'
      f'<div style="position:absolute;left:24px;right:24px;top:672px">{volume()}</div>'
      f'<div style="position:absolute;left:24px;right:24px;top:740px">{switches(active, "iPhone", PHONE)}</div>')
    return frame(390, 844, grab + area + ctl)

open_top = f'{cover(342, 6)}<div style="height:60px;margin-top:28px;{FLEX}gap:8px">{names(23,15)}{likemore()}</div>'

LINES = [('The last boat folds its light away','마지막 배가 불빛을 접어 두고'),
  ('I count the windows on the pier','나는 부두의 창문을 세어 본다'),
  ('You said the tide would know my name','물때가 내 이름을 알 거라 했지'),
  ('So I stand still and let it hear','그래서 가만히 서서 들려준다'),
  ('Nothing here is far from water','여기선 무엇도 물에서 멀지 않아'),
  ('Nothing here is far from you','여기선 무엇도 너에게서 멀지 않아')]
def lyrics(size, ko, gap, width, focus=2, rows=LINES):
    out = ''
    for i, (a, b) in enumerate(rows):
        on = i == focus
        c = T['text'] if on else T['faded']
        op = 1 if on else (.8 if abs(i-focus) == 1 else .55)
        out += (f'<button type="button" style="width:100%;padding:0;border:0;background:none;text-align:left;cursor:pointer;opacity:{op};color:{c}">'
          f'<span style="display:block;font:600 {size+3 if on else size}px/1.35 {SERIF}">{a}</span><span style="display:block;margin-top:3px;font:{500 if on else 400} {ko}px/1.45 {SANS};color:{T["accent"] if on else c}">{b}</span></button>')
    return f'<div style="width:{width}px;display:flex;flex-direction:column;gap:{gap}px">{out}</div>'
def ko_toggle(h=44):
    return f'<button type="button" aria-pressed="true" style="height:{h}px;min-width:44px;padding:0;border:0;background:none;color:{T["accent"]};font:600 12px {SANS};cursor:pointer"><span style="border-bottom:1.5px solid {T["accent"]}">번역</span></button>'
fade = lambda h: f'<div style="position:absolute;left:0;right:0;bottom:0;height:{h}px;background:linear-gradient(rgba(245,243,238,0),{T["bg"]});pointer-events:none"></div>'
lyrics_top = (small_head() + f'<div style="position:relative;height:362px;margin-top:16px"><div style="height:362px;overflow:hidden">{lyrics(17, 13, 17, 292)}</div>{fade(40)}'
  f'<div style="position:absolute;right:-6px;top:-10px">{ko_toggle()}</div></div>')

SONGS = [('낮은 천장의 방','윤슬기록','3:42','#8a6f9c'),('Paper Lanterns, Tuesday','Oru Hale','4:05','#c79a4b'),('두 번째 정류장','한낮의 우산','2:58','#5c7a4f'),
  ('Slow Glass','Mara Venn','3:31','#4d6480'),('겨울 빨래','윤슬기록','3:16','#a85d4c'),('Salt on the Radio','Tamsin Coil','4:22','#6f6a62'),('돌아가는 길은 파랑','한낮의 우산','3:49','#3f7f95')]
def song(s, h, cv, right):
    t, a, d, c = s
    return (f'<div style="height:{h}px;{FLEX}"><button type="button" aria-label="{t}, {a} 재생" style="flex:1;min-width:0;height:{h}px;padding:0;border:0;background:none;text-align:left;color:inherit;{FLEX}gap:12px;cursor:pointer">'
      f'<span style="flex:none;width:{cv}px;height:{cv}px;border-radius:3px;background:{c}"></span><span style="flex:1;min-width:0"><span style="display:block;font:600 14px/1.35 {SERIF};{CUT}">{t}</span>'
      f'<span style="display:block;font:400 12px/1.4 {SANS};color:{T["faded"]};{CUT}">{a}</span></span>{tm(d)}</button>{right(t)}</div>')
def modes(w=44, h=44):
    return btn('셔플 켜짐', SHUF, T['accent'], w, h) + btn('반복 꺼짐', REP, T['sub'], w, h)
def past(h=44):
    return f'<button type="button" style="height:{h}px;padding:0 8px;border:0;background:none;color:{T["sub"]};font:400 13px {SANS};cursor:pointer">지나온 곡</button>'
grip = lambda t: btn(f'{t} 순서 바꾸기', GRIP, T['faded'], extra='margin-right:-12px;')
queue_top = (small_head() + f'<div style="height:48px;margin-top:8px;{FLEX}"><div style="flex:1;font:600 15px {SANS}">다음 7곡</div>{past()}<div style="display:flex;margin-right:-10px">{modes()}</div></div>'
  f'<div style="position:relative;height:322px;overflow:hidden">{"".join(song(s, 54, 42, grip) for s in SONGS)}{fade(30)}</div>')

# ── desktop web ──
def menu():
    items = [(DISC,'앨범으로 가기'),(MAN,'아티스트로 가기'),(STAR,'앨범에 평점 주기'),(BAG(18),'버킷에 담기'),(SHARE,'공유'),(VIDEO,'YouTube 영상 고르기')]
    rows = ''.join(f'<button type="button" role="menuitem" style="width:100%;height:40px;padding:0 14px;border:0;background:{T["paper"] if i==0 else "none"};color:{T["text"]};{FLEX}gap:12px;font:400 13px {SANS};text-align:left;cursor:pointer">{ic}{s}</button>' for i,(ic,s) in enumerate(items))
    return f'<div role="menu" aria-label="곡 메뉴" style="position:absolute;right:0;bottom:66px;width:216px;padding:6px 0;background:{T["bg"]};border:1px solid {T["line"]};border-radius:8px;box-shadow:0 12px 32px rgba(0,0,0,.18)">{rows}</div>'
def web():
    PW = 340
    top = f'<div style="position:absolute;left:0;right:0;top:0;height:57px;box-sizing:border-box;border-bottom:1px solid {T["line"]};{FLEX}justify-content:center">{LOGO}</div>'
    body = (f'<div style="position:absolute;left:0;top:57px;width:{1280-PW}px;bottom:0;overflow:hidden;box-sizing:border-box;padding:36px 40px 0;display:flex;flex-direction:column;gap:20px">{head("오늘의 곡")}'
      f'<div style="display:flex;gap:16px">{blk(96,96)}<div style="display:flex;flex-direction:column;gap:10px;padding-top:30px">{blk(240,15)}{blk(150,11)}</div></div>'
      f'<div style="height:14px;flex:none"></div>{head("12월 31일에 나온 앨범")}<div style="display:flex;flex:none;gap:16px;overflow:hidden">{blk(160,160)*5}</div></div>')
    rm = lambda t: btn(f'{t} 순서 바꾸기', GRIP, T['faded'], 32, 40, 'margin-left:6px;') + btn(f'{t} 대기열에서 빼기', X(14), T['faded'], 32, 40, 'margin-right:-8px;')
    panel = (f'<section aria-label="대기열" style="position:absolute;right:0;top:57px;bottom:0;width:{PW}px;box-sizing:border-box;padding:10px 20px 0;border-left:1px solid {T["line"]};background:{T["bg"]};overflow:hidden">'
      f'<div style="height:44px;{FLEX}"><div style="flex:1;font:600 16px {SANS}">대기열</div>{modes(38,38)}{btn("대기열 닫기", X(), T["text"], 38, 38, "margin-right:-10px;")}</div>'
      f'<div style="height:72px;{FLEX}gap:12px;border-bottom:1px solid {T["line"]}">{cover(48)}{names(15,12)}<span style="font:500 12px {SANS};color:{T["accent"]}">재생 중</span></div>'
      f'<div style="height:44px;{FLEX}"><div style="flex:1;font:400 13px {SANS};color:{T["sub"]}">다음 7곡 · 25:43</div><div style="margin-right:-8px">{past(36)}</div></div>'
      + ''.join(song(s, 56, 40, rm) for s in SONGS) + '</section>')
    cov = f'<button type="button" aria-label="가사가 있는 전체 화면 플레이어 열기" style="flex:none;width:52px;height:52px;padding:0;border:0;background:none;cursor:pointer">{cover(52)}</button>'
    mid = (f'<div style="flex:1;min-width:0"><div style="{CUT};font:600 15px/1.4 {SERIF}">{TITLE} <span style="font:400 12px {SANS};color:{T["faded"]}">{ARTIST}</span></div>'
      f'<div style="height:22px;{FLEX}gap:8px">{tm("0:27")}{seek(h=22)}{tm("3:10")}</div></div>')
    b = lambda l, i, c=None, x='': btn(l, i, c, 38, 40, x)
    bar = (f'<div role="region" aria-label="재생 바" style="position:absolute;left:30px;width:880px;bottom:20px;height:76px;box-sizing:border-box;padding:0 14px 0 12px;{FLEX}gap:14px;background:{T["paper"]};border:1px solid {T["line"]};border-radius:10px;box-shadow:0 12px 32px rgba(0,0,0,.16)">'
      f'<div style="{FLEX}gap:4px">{b("이전 곡", PREV())}{play(44)}{b("다음 곡", NEXT())}</div>{cov}{mid}'
      f'<div style="position:relative;display:flex">{b("좋아요", HEART(), T["sub"])}<button type="button" aria-label="곡 메뉴 더 보기" aria-haspopup="menu" aria-expanded="true" style="width:38px;height:40px;padding:0;border:0;border-radius:6px;background:{T["block"]};color:{T["text"]};display:flex;align-items:center;justify-content:center;cursor:pointer">{DOTS}</button>{menu()}</div>'
      f'<div style="display:flex">{b("가사 보기", LYRIC)}{b("재생 기기 바꾸기", LAPTOP)}<button type="button" aria-label="대기열 닫기" aria-pressed="true" style="box-sizing:border-box;width:38px;height:40px;padding:2px 0 0;border:0;border-bottom:2px solid {T["accent"]};background:none;color:{T["accent"]};display:flex;align-items:center;justify-content:center;cursor:pointer">{QUEUE}</button></div>'
      f'<div style="width:104px;{FLEX}gap:8px;color:{T["sub"]}">{VOL(18)}{slider("음량", 60, "60%", T["sub"], 40)}</div></div>')
    return frame(1280, 720, top + body + panel + bar)

# ── desktop app window ──
def win():
    s = lambda l, i, c=None: btn(l, i, c or T['sub'], 34, 34)
    bar = f'<div style="height:36px;padding:0 4px 0 14px;{FLEX}border-bottom:1px solid {T["soft"]}"><span style="flex:1;font:600 13px {SERIF}">Buckit</span>{s("버킷에서 고르기", BAG(15))}<span style="width:8px"></span>{s("항상 위에 두기 켜짐", PIN, T["accent"])}{s("최소화", MINUS)}{s("닫기", X(14))}</div>'
    hd = f'<div style="height:64px;{FLEX}gap:11px">{cover(44)}{names(15,12)}<div style="flex:none;display:flex;margin-right:-8px">{btn("좋아요", HEART(20), T["sub"], 36, 40)}{btn("곡 메뉴 더 보기", DOTS, None, 36, 40)}</div></div>'
    ly = f'<div style="position:relative;height:236px;overflow:hidden"><div style="padding-top:6px">{lyrics(15, 12, 13, 278, 1, LINES[1:])}</div>{fade(36)}<div style="position:absolute;right:-6px;top:0">{ko_toggle(36)}</div></div>'
    ct = (f'<div style="height:34px;{FLEX}gap:10px">{tm("0:27")}{seek(h=34)}{tm("3:10")}</div>'
      f'<div style="height:56px;{FLEX}justify-content:center;gap:22px">{btn("이전 곡", PREV(24))}{play(50)}{btn("다음 곡", NEXT(24))}</div>'
      f'<div style="margin-top:4px">{volume(32)}</div><div style="margin-top:6px">{switches("lyrics", "이 컴퓨터", LAPTOP, 52, False)}</div>')
    return frame(360, 560, f'{bar}<div style="padding:0 18px">{hd}{ly}<div style="height:12px"></div>{ct}</div>', f'border:1px solid {T["line"]};')

OUT = [('A2Mini.dc.html','모바일 · 작은 바',390,844,mini()),
  ('A2Open.dc.html','모바일 · 연 화면',390,844,player(open_top)),
  ('A2Lyrics.dc.html','모바일 · 가사',390,844,player(lyrics_top,'lyrics')),
  ('A2Queue.dc.html','모바일 · 대기열',390,844,player(queue_top,'queue')),
  ('A2Web.dc.html','브라우저 · 떠 있는 바와 대기열',1280,720,web()),
  ('A2Win.dc.html','앱 · 작은 창',360,560,win())]
def write(n, s):
    io.open(os.path.join(HERE, n), 'w', encoding='utf-8', newline='\n').write(s)
for n, t, w, h, b in OUT:
    write(n, page(t, b, w, h))
write('manifest.json', json.dumps([dict(file=n, title=t, w=w, h=h) for n,t,w,h,_ in OUT], ensure_ascii=False, indent=1))
write('check.html', f'<!doctype html><meta charset="utf-8">{FONTS}<body style="margin:0;padding:16px;width:1640px;display:flex;flex-wrap:wrap;gap:16px;background:#999">' + ''.join(f'<div data-n="{n}">{b}</div>' for n,_,_,_,b in OUT))
