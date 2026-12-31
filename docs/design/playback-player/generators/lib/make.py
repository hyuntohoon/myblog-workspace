import io, json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
src = io.open(os.path.join(HERE, '..', 'gen.py'), encoding='utf-8').read()
# tokens and helpers only: everything above the first file definition (nothing is written by it)
exec(src.split("files = {}")[0])

PLAY_I = svg('<path d="M8 5.5v13l10.500-6.500Z"/>', 14, 'currentColor', sw=1)
PLUS = svg('<path d="M12 5v14M5 12h14"/>', 18)
SIDE = svg('<rect x="3.500" y="5" width="17" height="14" rx="2"/><path d="M9.500 5v14"/>', 18)
SEARCH = svg('<circle cx="11" cy="11" r="6"/><path d="m20 20-4.500-4.500"/>', 15)
PEN = svg('<path d="M12 20h8M16.500 3.500a2.100 2.100 0 0 1 3 3L7 19l-4 1 1-4Z"/>', 14)
USER = svg('<circle cx="12" cy="8" r="3.400"/><path d="M5 20c0-3.600 3.100-5.600 7-5.600s7 2 7 5.600"/>', 16)
MENU = svg('<path d="M4 7h16M4 12h16M4 17h16"/>', 20)
CLOSE = svg('<path d="M6 6l12 12M18 6 6 18"/>', 20)
CR = svg('<path d="m9 6 6 6-6 6"/>', 14, sw=2)
CD = svg('<path d="m6 9 6 6 6-6"/>', 14, sw=2)
WIDE = svg('<path d="M9 5H5v4M15 19h4v-4M5 5l6 6M19 19l-6-6"/>', 15)

# ── invented covers, drawn as shapes ──
ART = {
 'harbor': ('#4f8f87', '<path d="M0 68Q25 58 50 68T100 68V100H0Z" fill="#2f5f5c"/><path d="M0 82Q25 72 50 82T100 82V100H0Z" fill="#e8d9b5"/><circle cx="70" cy="30" r="12" fill="#e8d9b5"/>'),
 'glass': ('#dfe5d6', '<path d="M18 92V40L50 14 82 40V92Z" fill="#7f9b76"/><path d="M50 14V92M18 40H82M18 66H82" stroke="#dfe5d6" stroke-width="3"/>'),
 'ferry': ('#1f2a44', '<path d="M14 62H86L74 80H26Z" fill="#e4633f"/><path d="M34 46H62V62H34Z" fill="#f1ead9"/><circle cx="22" cy="22" r="5" fill="#f1ead9"/>'),
 'store': ('#b9b2a6', '<path d="M12 30H88V88H12Z" fill="#6c655b"/><path d="M30 48H70V88H30Z" fill="#e9e4da"/>'),
 'lantern': ('#d9482f', '<ellipse cx="50" cy="50" rx="27" ry="32" fill="#f3c65b"/><path d="M34 26V74M50 18V82M66 26V74" stroke="#d9482f" stroke-width="3"/>'),
 'tin': ('#8c98a4', '<path d="M0 100 50 26 100 100Z" fill="#3d4650"/><path d="M50 26V100" stroke="#8c98a4" stroke-width="3"/>'),
 'wave': ('#24507a', '<path d="M0 34H100M0 50H100M0 66H100" stroke="#cfe0ea" stroke-width="7"/><circle cx="50" cy="50" r="17" fill="#24507a"/>'),
 'orchard': ('#efe2c4', '<circle cx="34" cy="40" r="17" fill="#a53d2c"/><circle cx="64" cy="60" r="17" fill="#c98a2e"/>'),
 'moth': ('#33292f', '<path d="M50 50 14 24V72ZM50 50 86 24V72Z" fill="#c9a7b4"/><path d="M50 26V80" stroke="#efe2e6" stroke-width="4"/>'),
 'stairs': ('#cdb9d8', '<path d="M10 90V72H30V54H50V36H70V18H90V90Z" fill="#5b3f78"/>'),
}
def art(k, s, r=3, label=''):
    bg, body = ART[k]
    a = f'role="img" aria-label="{label}"' if label else 'aria-hidden="true"'
    return f'<svg {a} width="{s}" height="{s}" viewBox="0 0 100 100" style="flex:none;display:block;border-radius:{r}px;box-shadow:0 0 0 1px {L["soft"]}"><rect width="100" height="100" fill="{bg}"/>{body}</svg>'

t = L
CUT = 'white-space:nowrap;overflow:hidden;text-overflow:ellipsis'
def stars(n, size=13):
    full, half = int(n), n % 1
    one = lambda c: f'<path d="M12 3.200 14.700 9l6.300.700-4.700 4.300 1.300 6.200L12 17.100 6.400 20.200 7.700 14 3 9.700 9.300 9Z" fill="{c}"/>'
    out = ''
    for i in range(5):
        c = t['accent'] if i < full else 'rgba(26,26,26,.2)'
        inner = one(c)
        if i == full and half:
            inner += f'<svg x="0" y="0" width="12" height="24" viewBox="0 0 12 24">{one(t["accent"])}</svg>'
        out += f'<svg aria-hidden="true" width="{size}" height="{size}" viewBox="0 0 24 24">{inner}</svg>'
    return f'<span role="img" aria-label="별 5개 중 {n}개" style="display:inline-flex">{out}</span>'

# ── one bucket row: same object on desktop sidebar and mobile sheet ──
def row(name, count, dot=None, icon=None, open_=False, tag='', h=40, fs=15, pad=16):
    mark = f'<span style="flex:none;width:9px;height:9px;border-radius:50%;background:{dot}"></span>' if dot else f'<span style="flex:none;width:14px;margin:0 -3px 0 -2px;display:flex;color:{t["text"]}">{icon}</span>'
    tg = f'<span style="flex:none;font:400 12px {SANS};color:{t["accent"]}">{tag}</span>' if tag else ''
    return (f'<button type="button" aria-expanded="{"true" if open_ else "false"}" aria-label="{name} 버킷 {"닫기" if open_ else "열기"}" style="width:100%;height:{h}px;padding:0 {pad}px;border:0;background:none;display:flex;align-items:center;gap:10px;text-align:left;color:{t["text"]};cursor:pointer">'
      f'<span style="flex:none;display:flex;color:{t["faded"]}">{CD if open_ else CR}</span>{mark}'
      f'<span style="flex:1;min-width:0;{CUT};font:{600 if open_ else 500} {fs}px {SERIF}">{name}</span>{tg}'
      f'<span style="flex:none;font:400 12px {MONO};color:{t["faded"]}">{count}</span></button>')
def item(k, title, artist, state, s=40, pad='0 16px 0 40px', h=52):
    return (f'<div style="height:{h}px;padding:{pad};display:flex;align-items:center;gap:10px">{art(k,s)}'
      f'<div style="flex:1;min-width:0"><div style="font:500 14px/1.35 {SERIF};color:{t["text"]};{CUT}">{title}</div><div style="font:400 12px/1.35 {SANS};color:{t["faded"]};{CUT}">{artist}</div></div>'
      f'<div style="flex:none;font:400 12px {SANS};color:{t["sub"]};display:flex">{state}</div></div>')
def more(label, pad='0 16px 0 40px', h=36):
    return f'<div style="height:{h}px;padding:{pad};display:flex;align-items:center;gap:6px;font:400 12px {SANS};color:{t["sub"]}">{WIDE}{label}</div>'
def grid(keys, s, gap, pad):
    return f'<div style="display:flex;gap:{gap}px;padding:{pad}">' + ''.join(art(k, s) for k in keys) + '</div>'
RULE = f'<div style="height:1px;margin:8px 16px;background:{t["line"]}"></div>'

# ── desktop ──
SW = 272
def sidebar():
    ib = lambda label, i: btn(label, i, t['sub'], 36, 36)
    head = f'<div style="height:60px;padding:0 8px 0 16px;display:flex;align-items:center"><div style="flex:1;font:600 20px {SERIF};color:{t["text"]}">내 버킷</div>{ib("새 버킷",PLUS)}{ib("버킷 접기",SIDE)}</div>'
    body = (row('대기열', '12곡', icon=PLAY_I) + row('들을 앨범', '9장', dot='#69645b') + RULE
      + row('겨울에 다시 들을 것', '8장', dot='#24507a', open_=True)
      + item('harbor','Slow Harbor','Mara Venn', stars(4.5,11))
      + item('store','겨울 창고','모래시계단','메모 있음')
      + item('moth','Moth Season','Ilse Moreau','평가 전')
      + more('8장 모두 보기')
      + row('평론 쓸 앨범', '4장', dot='#c8332b', open_=True, tag='작성 중')
      + grid(['glass','lantern','tin','stairs'], 48, 8, '4px 16px 10px 40px')
      + row('올해의 신인', '14장', dot='#c98a2e', tag='')
      + row('밤 운전', '21장', dot='#5b3f78')
      + row('한국 인디', '17장', dot='#1f7a4a'))
    return f'<aside aria-label="내 버킷" style="position:absolute;left:0;top:0;width:{SW}px;height:716px;box-sizing:border-box;overflow:hidden;background:{t["paper"]};border-right:1px solid {t["line"]}">{head}{body}</aside>'

def albumcard(k, title, artist, n, note, s=168):
    st = f'<div style="margin-top:6px">{stars(n)}</div>' if n else ''
    nt = f'<div style="margin-top:4px;font:400 13px/1.45 {SERIF};color:{t["sub"]}">{note}</div>' if note else ''
    return (f'<div style="flex:none;width:{s}px"><div style="position:relative">{art(k,s,3,title+" 표지")}'
      f'<button type="button" aria-label="{title} 담기" style="position:absolute;right:6px;bottom:6px;width:32px;height:28px;padding:0;border:0;border-radius:3px;background:rgba(26,26,26,.82);color:#f5f3ee;display:flex;align-items:center;justify-content:center;cursor:pointer">{PLUS}</button></div>'
      f'<div style="margin-top:10px;font:500 16px/1.3 {SERIF};color:{t["text"]};{CUT}">{title}</div><div style="margin-top:2px;font:400 13px/1.4 {SANS};color:{t["faded"]};{CUT}">{artist}</div>{st}{nt}</div>')
def shelf(title, cards, gap=22):
    return (f'<section><div style="height:44px;border-bottom:1px solid {t["text"]};display:flex;align-items:flex-start;justify-content:space-between"><h2 style="margin:0;font:500 26px/1.2 {SERIF};color:{t["text"]}">{title}</h2><span style="padding-top:10px;font:400 13px {SANS};color:{t["sub"]}">모두 보기</span></div>'
      f'<div style="display:flex;gap:{gap}px;margin-top:20px">{cards}</div></section>')
def deskbar():
    left = f'<div style="width:300px;display:flex;align-items:center;gap:12px">{art("harbor",56)}{names(t,"Ellery Harbor Line","Mara Venn")}{btn("좋아요",HEART,t["faded"])}</div>'
    mid = (f'<div style="width:480px"><div style="display:flex;justify-content:center;align-items:center;gap:4px">{btn("셔플",SHUF,t["faded"],40,40)}{btn("이전 곡",PREV(20),t["text"],40,40)}{play(t,40)}{btn("다음 곡",NEXT(20),t["text"],40,40)}{btn("반복",REP,t["faded"],40,40)}</div>'
      f'<div style="height:24px;display:flex;align-items:center;gap:8px">{tm(t,"0:27","right")}{track(t)}{tm(t,"3:10")}</div></div>')
    right = f'<div style="width:300px;display:flex;justify-content:flex-end;align-items:center">{lyr(t)}{btn("대기열",QUEUE,t["text"])}{btn("재생 기기",SPEAKER,t["text"])}{btn("음량",VOL,t["text"])}</div>'
    return f'<div style="position:absolute;left:0;right:0;bottom:0;height:84px;box-sizing:border-box;padding:0 16px;background:{t["bg"]};border-top:1px solid {t["line"]};display:flex;align-items:center;justify-content:space-between">{left}{mid}{right}</div>'
def web():
    nav = ''.join(f'<span style="font:400 14px {SANS};color:{t["text"]}">{s}</span>' for s in ['장르','발매','컬렉션'])
    utils = (f'<div style="position:absolute;right:40px;top:14px;display:flex;align-items:center;gap:10px"><div style="width:190px;height:34px;box-sizing:border-box;padding:0 10px;border:1px solid {t["line"]};border-radius:3px;display:flex;align-items:center;gap:8px;color:{t["faded"]};font:400 13px {SANS}">{SEARCH}앨범, 아티스트, 곡</div>'
      f'<button type="button" style="height:34px;padding:0 10px;border:0;background:none;display:flex;align-items:center;gap:6px;color:{t["text"]};font:400 13px {SANS};cursor:pointer">{PEN}쓰기</button>{btn("회원 페이지",USER,t["text"],34,34,"border:1px solid "+t["line"]+";border-radius:50%;")}</div>')
    mast = f'<div style="position:relative;height:148px;border-bottom:1px solid {t["line"]}">{utils}<div style="padding-top:46px;text-align:center;font:600 44px/1.1 {SERIF};color:{t["text"]};letter-spacing:-.02em">bucki<span style="color:{t["accent"]}">t</span></div><div style="display:flex;justify-content:center;gap:34px;margin-top:14px">{nav}</div></div>'
    a = (albumcard('ferry','Night Ferry Club','Oda Finch',4,'막차가 끊긴 뒤에야 속도가 붙는 앨범')
       + albumcard('glass','유리 온실','서이랑',4.5,'목소리를 비워 둔 자리가 더 크게 들린다')
       + albumcard('orchard','Second Orchard','Pell &amp; Row',3.5,'후반 네 곡은 줄여도 좋았다')
       + albumcard('wave','낮은 파도','한여백',4,'')
       + albumcard('lantern','Paper Lantern Year','Ilse Moreau',5,'첫 곡의 드럼이 끝까지 이야기를 끈다'))
    b = ''.join(albumcard(k,x,y,0,'') for k,x,y in [('stairs','계단참','오후반'),('tin','Tin Roof Hymns','The Coldwater Set'),('moth','Moth Season','Ilse Moreau'),('store','겨울 창고','모래시계단'),('harbor','Slow Harbor','Mara Venn')])
    main = f'<main style="position:absolute;left:{SW}px;right:0;top:0;height:716px;overflow:hidden">{mast}<div style="padding:36px 40px 0;display:flex;flex-direction:column;gap:36px">{shelf("최근 평가",a)}{shelf("새 앨범",b)}</div></main>'
    return f'<div style="position:relative;width:1280px;height:800px;overflow:hidden;background:{t["bg"]};font-family:{SANS};word-break:keep-all">{sidebar()}{main}{deskbar()}</div>'

# ── mobile: the same rows, in the sheet the POCKET pill opens ──
def mob():
    top = (f'<div style="height:52px;border-bottom:1px solid {t["line"]};display:flex;align-items:center;justify-content:space-between;padding:0 4px">{btn("메뉴 열기",MENU,t["text"])}<div style="font:600 22px {SERIF};color:{t["text"]}">bucki<span style="color:{t["accent"]}">t</span></div>{btn("검색",SEARCH,t["text"])}</div>'
      f'<div style="padding:28px 20px 0">{shelf("최근 평가", albumcard("ferry","Night Ferry Club","Oda Finch",4,"",150)+albumcard("glass","유리 온실","서이랑",4.5,"",150)+albumcard("orchard","Second Orchard","Pell &amp; Row",3.5,"",150),14)}</div>')
    p = dict(h=48, fs=16)
    ip = '0 16px 0 40px'
    sheet_ = (f'<section aria-label="내 버킷" style="position:absolute;left:0;right:0;bottom:64px;height:624px;overflow:hidden;background:{t["paper"]};border-radius:12px 12px 0 0;box-shadow:0 -8px 28px rgba(0,0,0,.18)">'
      f'<div style="height:60px;padding:0 8px 0 16px;display:flex;align-items:center"><div style="flex:1;font:600 21px {SERIF};color:{t["text"]}">내 버킷</div>{btn("새 버킷",PLUS,t["text"])}{btn("닫기",CLOSE,t["text"])}</div>'
      + row('대기열','12곡',icon=PLAY_I,**p) + row('들을 앨범','9장',dot='#69645b',**p) + RULE
      + row('겨울에 다시 들을 것','8장',dot='#24507a',open_=True,**p)
      + item('harbor','Slow Harbor','Mara Venn',stars(4.5,12),44,ip,56) + item('store','겨울 창고','모래시계단','메모 있음',44,ip,56) + item('moth','Moth Season','Ilse Moreau','평가 전',44,ip,56)
      + more('8장 모두 보기',ip,44)
      + row('평론 쓸 앨범','4장',dot='#c8332b',open_=True,tag='작성 중',**p)
      + grid(['glass','lantern','tin','stairs'],74,8,'4px 16px 12px 40px')
      + row('올해의 신인','14장',dot='#c98a2e',**p) + '</section>')
    bar = mini(t).replace(cover(44), art('harbor', 44))
    return (f'<div style="position:relative;width:390px;height:844px;overflow:hidden;background:{t["bg"]};font-family:{SANS};word-break:keep-all">{top}'
      f'<div style="position:absolute;inset:0;background:rgba(0,0,0,.32)"></div>{sheet_}<div style="position:absolute;left:0;right:0;bottom:0">{bar}</div></div>')

OUT = [('LibWeb.dc.html','데스크톱 · 왼쪽 버킷 선반',web(),1280,800), ('LibMobile.dc.html','모바일 · 포켓을 누르면 같은 선반',mob(),390,844)]
for f, title, body, w, h in OUT:
    io.open(os.path.join(HERE, f), 'w', encoding='utf-8', newline='\n').write(page(title, body, w, h))
io.open(os.path.join(HERE,'manifest.json'),'w',encoding='utf-8',newline='\n').write(json.dumps([dict(file=f,title=x,w=w,h=h) for f,x,_,w,h in OUT], ensure_ascii=False, indent=1))
