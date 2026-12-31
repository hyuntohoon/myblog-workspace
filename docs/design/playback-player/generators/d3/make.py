# Design 3: Apple Music structure (d2) plus three things from the Spotify open player (d1):
# shuffle/repeat on the transport row, neighbour covers peeking, album rating below the fold.
import io, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
def load(name):
    path = os.path.join(HERE, '..', name, 'make.py')
    g = {'__file__': path}
    exec(io.open(path, encoding='utf-8').read().split('def write(n, s):')[0], g)
    return g
A, S = load('d2'), load('d1')
T, SANS, FLEX, btn, cover, names, tm = A['T'], A['SANS'], A['FLEX'], A['btn'], A['cover'], A['names'], A['tm']

def peek(top):
    head = (f'<a href="D3Scroll.dc.html" aria-label="이 앨범의 평가 펼치기" style="height:44px;display:flex;align-items:center;justify-content:space-between;text-decoration:none;color:{T["text"]}">'
      f'<span style="font:600 14px {SANS}">이 앨범의 평가</span><span style="font:400 13px {SANS};color:{T["sub"]}">감상 모두</span></a>')
    row = f'<div style="display:flex;align-items:center;justify-content:space-between">{S["score"](28)}{S["ghost"]("버킷에 담기", S["BAG"])}</div>'
    mine = f'<div style="margin-top:10px;padding:4px 0;border-top:1px solid {T["line"]};display:flex;align-items:center;justify-content:space-between">{S["txt"]("내 별점", 13, T["sub"])}<div style="display:flex">{S["stars"]()}</div></div>'
    rev = S['review'](*S['REV'][0])
    return f'<section aria-label="이 앨범의 평가" style="position:absolute;left:16px;right:16px;top:{top}px;bottom:0;overflow:hidden;padding:2px 14px 0 18px;background:{T["paper"]};border-radius:8px 8px 0 0">{head}{row}{mine}{rev}</section>'

def layout(H, active):
    # Controls are anchored from the bottom, so a short visible viewport only shrinks the cover.
    card = 0 if active else (220 if H >= 800 else 96)
    ctl = (H - card - 8 - 184) if card else (H - 16 - 184)
    return card, ctl

def player(top, active=None, H=844):
    card, y = layout(H, active)
    grab = f'<a href="D3Mini.dc.html" aria-label="플레이어 닫기" style="position:absolute;left:0;right:0;top:0;height:32px;display:flex;align-items:center;justify-content:center"><span style="width:40px;height:4px;border-radius:2px;background:{T["faded"]};opacity:.55"></span></a>'
    area_h = (y - 12 - 32) if active else (y - 32)
    area = f'<div style="position:absolute;left:0;right:0;top:32px;height:{area_h}px;overflow:hidden">{top}</div>'
    seek = (f'<div style="position:absolute;left:24px;right:24px;top:{y}px"><div style="height:44px;display:flex">{A["seek"]()}</div>'
      f'<div style="margin-top:-10px;display:flex;justify-content:space-between">{tm("0:27")}{tm("3:10")}</div></div>')
    ctl = (f'<div style="position:absolute;left:14px;right:14px;top:{y+60}px;height:64px;{FLEX}justify-content:space-between">{btn("셔플 켜짐", A["SHUF"], T["accent"])}'
      f'{btn("이전 곡", A["PREV"](30), w=56, h=56)}{A["play"](64)}{btn("다음 곡", A["NEXT"](30), w=56, h=56)}{btn("반복 꺼짐", A["REP"], T["sub"])}</div>')
    sw = A['switches'](active, 'iPhone', A['PHONE'], 52).replace('A2', 'D3')
    return A['frame'](390, H, grab + area + seek + ctl + f'<div style="position:absolute;left:24px;right:24px;top:{y+132}px">{sw}</div>' + (peek(H - card) if card else ''))

def open_top(H=844):
    card, y = layout(H, None)
    room = y - 32 - 10 - 52
    c = min(310, room - 12)
    art = S['art']
    covers = f'<div style="height:{room}px;display:flex;align-items:center;justify-content:center;gap:12px;overflow:hidden">{art(c, k=1, r=4)}{cover(c, 6)}{art(c, k=2, r=4)}</div>'
    who = f'<div style="height:52px;margin-top:4px;padding:0 24px;{FLEX}gap:8px">{names(22, 14)}{A["likemore"]()}</div>'
    return covers + who

def side(inner):
    return f'<div style="padding:0 24px">{inner}</div>'

def expand_button():
    icon = ('<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            '<path d="M14 4h6v6M20 4l-7 7M10 20H4v-6M4 20l7-7"/></svg>')
    return f'<button type="button" aria-label="전체 화면 가사" style="width:44px;height:44px;padding:0;border:0;background:none;color:inherit;display:flex;align-items:center;justify-content:center;cursor:pointer">{icon}</button>'

def lyrics_top():
    rows = A['LINES'] + [('Keep the porch light for the tide', '물때를 위해 현관 불을 켜 둬'), ('I will count them all again', '나는 그걸 다시 다 세겠지')]
    return side(A['small_head']() + f'<div style="display:flex;justify-content:flex-end;height:44px;margin:4px -6px 0 0">{expand_button()}{A["ko_toggle"]()}</div>'
      f'<div style="position:relative;height:476px;margin-top:2px"><div style="height:476px;overflow:hidden">{A["lyrics"](17, 13, 17, 292, 2, rows)}</div>{A["fade"](40)}</div>')

def queue_top():
    remove = lambda t: btn(f'{t} 순서 바꾸기', A['GRIP'], T['faded'], 40) + btn(f'{t} 대기열에서 빼기', A['X'](15), T['faded'], 40, extra='margin-right:-12px;')
    rows = ''.join(A['song']((t, a, '', c), 54, 42, remove) for t, a, d, c in A['SONGS'])
    playall = f'<button type="button" style="height:44px;padding:0 8px;margin-right:-8px;border:0;background:none;color:{T["accent"]};font:600 13px {SANS};cursor:pointer">전체 재생</button>'
    return side(A['small_head']() + f'<div style="height:48px;margin-top:6px;{FLEX}"><div style="flex:1;font:600 15px {SANS}">다음 7곡</div>{A["past"]()}{playall}</div>'
      f'<div style="position:relative;height:470px;overflow:hidden">{rows}</div>')

def states():
    pill = lambda s: f'<button type="button" style="flex:none;height:32px;padding:0 10px;border:1px solid {T["line"]};border-radius:999px;background:none;color:{T["text"]};font:500 12px {SANS};cursor:pointer">{s}</button>'
    def item(label, line, action=''):
        return (f'<div style="padding:7px 0;border-bottom:1px solid {T["soft"]}"><div style="font:600 11px {SANS};color:{T["faded"]}">{label}</div>'
          f'<div style="min-height:32px;{FLEX}gap:8px"><div style="flex:1;font:400 13px/1.45 {SANS};color:{T["text"]}">{line}</div>{action}</div></div>')
    rows = (item('곡 준비', '재생 준비 중… (가수 이름 자리)')
      + item('기기 없음', '재생할 기기가 없어요', pill('기기 다시 검색'))
      + item('다른 탭', '다른 탭에서 재생 중이에요', pill('이 탭에서 재생하기'))
      + item('곡 찾기 실패', '곡 정보를 불러오지 못했어요', pill('다시 시도'))
      + item('좋아요', 'Spotify를 다시 연결해야 해요', pill('연결'))
      + item('buckit에 없는 앨범', '아직 buckit에 없는 앨범이에요. 평가 카드를 숨기고 앨범·평점·버킷 메뉴는 끕니다.')
      + item('평가 없음', '첫 별점을 남겨 보세요')
      + item('가사', '불러오는 중 · 가사가 없어요 · 시간 정보 없는 가사(따라가지 않음)')
      + item('가사를 직접 넘긴 뒤', '지금 줄로 돌아가는 아이콘 버튼')
      + item('음량', 'iPhone처럼 바꿀 수 없는 기기에서는 막대를 숨깁니다. 컴퓨터·스피커에서만 보입니다.')
      + item('옆 곡을 모를 때', '표지 하나만 가운데에 둡니다')
      + item('YouTube 재생', '이전·다음, 좋아요, 기기 버튼이 없습니다. 영상은 폭 480px 이상에서만 나옵니다.'))
    return A['frame'](390, 844, f'<div style="padding:20px 20px 0"><h1 style="margin:0 0 6px;font:500 24px/1.3 {A["SERIF"]}">상태 모음</h1>{rows}</div>')

def scroll():
    bar = (f'<div style="position:absolute;left:0;right:0;top:0;height:68px;box-sizing:border-box;padding:0 12px;{FLEX}gap:10px;background:{T["bg"]};border-bottom:1px solid {T["line"]}">'
      f'<a href="D3Open.dc.html" aria-label="플레이어로 돌아가기" style="flex:1;min-width:0;{FLEX}gap:11px;text-decoration:none;color:{T["text"]}">{cover(44)}{names(16, 12)}</a>'
      f'{btn("일시정지", A["PAUSE"](24))}{btn("다음 곡", A["NEXT"]())}</div>')
    return A['frame'](390, 844, f'<div style="padding:82px 16px 0;display:flex;flex-direction:column;gap:12px">{S["album_card"]()}{S["artist_card"]()}</div>{bar}')

def menu():
    row = lambda ic, s: f'<button type="button" style="width:100%;height:52px;padding:0 20px;border:0;background:none;color:{T["text"]};display:flex;align-items:center;gap:16px;font:400 16px {SANS};text-align:left;cursor:pointer">{ic}{s}</button>'
    head = (f'<div style="height:72px;padding:0 10px 0 20px;display:flex;align-items:center;gap:12px;border-bottom:1px solid {T["line"]}">{cover(48)}{names(17, 13)}'
      f'<a href="D3Open.dc.html" aria-label="메뉴 닫기" style="width:44px;height:44px;display:flex;align-items:center;justify-content:center;color:{T["text"]}">{A["X"](20)}</a></div>')
    rows = ''.join(row(*r) for r in [(A['DISC'], '앨범으로 가기'), (A['MAN'], '아티스트로 가기'), (A['STAR'], '앨범에 평점 주기'), (A['BAG'](18), '버킷에 담기'), (A['SHARE'], '공유'), (A['LYRIC'], '가사 글꼴'), (A['VIDEO'], 'YouTube 영상 고르기'), (S['DOWN'], '재생 바 접기')])
    sheet = (f'<div role="dialog" aria-label="곡 메뉴" style="position:absolute;left:0;right:0;bottom:0;background:{T["bg"]};border-radius:12px 12px 0 0;padding:4px 0 20px">{head}<div style="padding-top:8px">{rows}</div></div>')
    return A['frame'](390, 844, f'<div inert aria-hidden="true">{player(open_top())}</div><a href="D3Open.dc.html" aria-label="메뉴 닫기" style="position:absolute;inset:0;background:rgba(0,0,0,.45)"></a>{sheet}')

# ── desktop app window: the phone screen in the real window (360×640; row and strip below 300 px) ──
def titlebar():
    b = lambda l, i, c=None: btn(l, i, c or T['sub'], 34, 36)
    return (f'<div style="height:36px;box-sizing:border-box;padding:0 4px 0 14px;{FLEX}border-bottom:1px solid {T["soft"]}"><span style="flex:1;font:600 13px {A["SERIF"]}">Buckit</span>'
      f'{b("버킷에서 고르기", A["BAG"](15))}{b("항상 위에 두기 켜짐", A["PIN"], T["accent"])}{b("최소화", A["MINUS"])}{b("닫기", A["X"](14))}</div>')

def window(h, inner):
    return A['frame'](360, h, titlebar() + f'<div style="position:relative;height:{h-36}px">{inner}</div>', f'border:1px solid {T["line"]};')

def win(view=None):
    H = 604
    card = 0 if view else 92
    y = H - card - 8 - 194
    if view == 'lyrics':
        top = f'<div style="padding:0 18px">{A["small_head"](44)}<div style="position:relative;height:{y-70}px;overflow:hidden;margin-top:8px">{A["lyrics"](15, 12, 13, 278, 2)}{A["fade"](36)}<div style="position:absolute;right:-6px;top:-6px">{A["ko_toggle"](36)}</div></div></div>'
    elif view == 'queue':
        rm = lambda t: btn(f'{t} 순서 바꾸기', A['GRIP'], T['faded'], 34) + btn(f'{t} 대기열에서 빼기', A['X'](14), T['faded'], 34, extra='margin-right:-10px;')
        rows = ''.join(A['song']((t, a, '', c), 48, 36, rm) for t, a, d, c in A['SONGS'])
        playall = f'<button type="button" style="height:40px;padding:0 4px;border:0;background:none;color:{T["accent"]};font:600 12px {SANS};cursor:pointer">전체 재생</button>'
        top = f'<div style="padding:0 18px">{A["small_head"](44)}<div style="height:40px;margin-top:4px;{FLEX}"><div style="flex:1;font:600 14px {SANS}">다음 7곡</div>{A["past"](40)}{playall}</div><div style="height:{y-110}px;overflow:hidden">{rows}</div></div>'
    else:
        art = S['art']
        room = y - 58 - 6
        c = room - 8
        covers = f'<div style="height:{room}px;{FLEX}justify-content:center;gap:10px;overflow:hidden">{art(c, k=1, r=4)}{cover(c, 6)}{art(c, k=2, r=4)}</div>'
        top = covers + f'<div style="height:52px;margin-top:4px;padding:0 18px;{FLEX}gap:8px">{names(19, 13)}{A["likemore"](40)}</div>'
    area = f'<div style="position:absolute;left:0;right:0;top:6px;height:{y-14 if view else y-6}px;overflow:hidden">{top}</div>'
    seek = (f'<div style="position:absolute;left:18px;right:18px;top:{y}px"><div style="height:40px;display:flex">{A["seek"](h=40)}</div>'
      f'<div style="margin-top:-10px;display:flex;justify-content:space-between">{tm("0:27")}{tm("3:10")}</div></div>')
    ctl = (f'<div style="position:absolute;left:10px;right:10px;top:{y+48}px;height:60px;{FLEX}justify-content:space-between">{btn("셔플 켜짐", A["SHUF"], T["accent"])}'
      f'{btn("이전 곡", A["PREV"](26), w=52, h=52)}{A["play"](56)}{btn("다음 곡", A["NEXT"](26), w=52, h=52)}{btn("반복 꺼짐", A["REP"], T["sub"])}</div>')
    vol = f'<div style="position:absolute;left:18px;right:18px;top:{y+110}px">{A["volume"](32)}</div>'
    sw = A['switches'](view, '이 컴퓨터', A['LAPTOP'], 50, False)
    foot = f'<div style="position:absolute;left:18px;right:18px;top:{y+144}px">{sw}</div>'
    pk = ''
    if card:
        head = f'<div style="height:40px;display:flex;align-items:center;justify-content:space-between"><span style="font:600 13px {SANS}">이 앨범의 평가</span><span style="font:400 12px {SANS};color:{T["sub"]}">감상 모두</span></div>'
        row = f'<div style="display:flex;align-items:center;justify-content:space-between">{S["score"](24)}{S["ghost"]("버킷에 담기", S["BAG"], extra="height:36px;")}</div>'
        pk = f'<section aria-label="이 앨범의 평가" style="position:absolute;left:12px;right:12px;top:{H-card}px;bottom:0;overflow:hidden;padding:0 12px 0 14px;background:{T["paper"]};border-radius:8px 8px 0 0">{head}{row}</section>'
    return window(640, area + seek + ctl + vol + foot + pk)

def bar_line(bottom=2):
    return f'<div style="position:absolute;left:0;right:0;bottom:{bottom}px;height:2px;background:{T["line"]}"><div style="width:14%;height:2px;background:{T["accent"]}"></div></div>'

def lyric_button(on):
    c = T['accent'] if on else T['sub']
    return btn('가사 켜짐' if on else '가사', A['LYRIC'], c)

def win_row():
    row = (f'<div style="height:94px;{FLEX}gap:8px;padding:0 6px 0 14px">{cover(48)}{names(15, 12)}'
      f'{btn("일시정지", A["PAUSE"](24))}{btn("다음 곡", A["NEXT"]())}{lyric_button(False)}</div>')
    return window(130, row + bar_line())

def win_strip():
    lines = (f'<div style="padding:12px 18px 0"><div style="font:600 17px/1.35 {A["SERIF"]};white-space:nowrap;overflow:hidden;text-overflow:ellipsis">You said the tide would know my name</div>'
      f'<div style="margin-top:2px;font:500 13px/1.45 {SANS};color:{T["accent"]}">물때가 내 이름을 알 거라 했지</div></div>')
    row = (f'<div style="position:absolute;left:0;right:0;bottom:4px;height:60px;{FLEX}gap:4px;padding:0 6px 0 14px">{cover(36)}<div style="width:6px"></div>{names(13, 11)}'
      f'{btn("이전 곡", A["PREV"](20), w=40)}{btn("일시정지", A["PAUSE"](22), w=40)}{btn("다음 곡", A["NEXT"](20), w=40)}{lyric_button(True)}</div>')
    return window(200, lines + row + bar_line())

def win_pick():
    def row(name, count, dot, opened=False):
        chev = 'm6 9 6 6 6-6' if opened else 'm9 6 6 6-6 6'
        return (f'<button type="button" aria-expanded="{"true" if opened else "false"}" style="width:100%;height:44px;padding:0 16px;border:0;background:none;{FLEX}gap:10px;text-align:left;color:{T["text"]};cursor:pointer">'
          f'<span style="display:flex;color:{T["faded"]}">{A["svg"](f"<path d=\"{chev}\"/>", 14, sw=2)}</span><span style="flex:none;width:9px;height:9px;border-radius:50%;background:{dot}"></span>'
          f'<span style="flex:1;font:{600 if opened else 500} 15px {A["SERIF"]}">{name}</span><span style="font:400 12px {A["MONO"]};color:{T["faded"]}">{count}</span></button>')
    def album(t, a, c):
        return (f'<div style="height:48px;padding:0 12px 0 42px;{FLEX}gap:10px"><span style="flex:none;width:36px;height:36px;border-radius:3px;background:{c}"></span>'
          f'<span style="flex:1;min-width:0"><span style="display:block;font:600 14px/1.35 {A["SERIF"]}">{t}</span><span style="display:block;font:400 12px/1.35 {SANS};color:{T["faded"]}">{a}</span></span>{btn(f"{t} 재생", A["svg"]("<path d=\"M8 5.5v13l10.5-6.5Z\"/>", 14, "currentColor", 1), T["text"], 40, 40)}</div>')
    head = f'<div style="height:52px;padding:0 8px 0 16px;{FLEX}"><div style="flex:1;font:600 18px {A["SERIF"]}">버킷에서 고르기</div>{btn("닫기", A["X"](18), T["text"], 40)}</div>'
    body = (row('대기열', '7곡', T['text']) + row('들을 앨범', '9장', T['faded'])
      + row('겨울에 다시 들을 것', '8장', '#24507a', True) + album('Slow Harbor', 'Mara Venn', '#4f8f87') + album('겨울 창고', '모래시계단', '#6f6a62') + album('Moth Season', 'Ilse Moreau', '#5d3f55')
      + f'<div style="padding:0 16px 4px 42px"><button type="button" style="height:36px;padding:0;border:0;background:none;color:{T["accent"]};font:600 13px {SANS};cursor:pointer">전체 재생</button></div>'
      + row('평론 쓸 앨범', '4장', T['accent']) + row('올해의 신인', '14장', '#c98a2e') + row('밤 운전', '21장', '#5b3f78') + row('한국 인디', '17장', '#1f7a4a'))
    mini_bar = (f'<div style="position:absolute;left:0;right:0;bottom:0;height:60px;box-sizing:border-box;padding:0 6px 0 14px;{FLEX}gap:10px;background:{T["paper"]};border-top:1px solid {T["line"]}">'
      f'{cover(40)}{names(14, 12)}{btn("일시정지", A["PAUSE"](22))}{btn("다음 곡", A["NEXT"]())}</div>')
    return window(640, f'<div style="height:544px;overflow:hidden">{head}{body}</div>' + mini_bar)

mini = A['mini']().replace('A2', 'D3')
OUT = [('D3Mini.dc.html', '모바일 · 작은 바', 390, 844, mini),
  ('D3Open.dc.html', '모바일 · 열린 플레이어', 390, 844, player(open_top())),
  ('D3Small.dc.html', '모바일 · 작은 화면(보이는 높이 664)', 390, 664, player(open_top(664), H=664)),
  ('D3Scroll.dc.html', '모바일 · 아래로 내린 모습', 390, 844, scroll()),
  ('D3Lyrics.dc.html', '모바일 · 가사', 390, 844, player(lyrics_top(), 'lyrics')),
  ('D3Queue.dc.html', '모바일 · 대기열', 390, 844, player(queue_top(), 'queue')),
  ('D3Menu.dc.html', '모바일 · ⋯ 메뉴', 390, 844, menu()),
  ('D3States.dc.html', '상태 모음', 390, 844, states()),
  ('D3Web.dc.html', '브라우저 · 떠 있는 바와 대기열', 1280, 720, A['web']()),
  ('D3Win.dc.html', '앱 · 창(360×640)', 360, 640, win()),
  ('D3WinLyrics.dc.html', '앱 · 가사', 360, 640, win('lyrics')),
  ('D3WinQueue.dc.html', '앱 · 대기열', 360, 640, win('queue')),
  ('D3WinPick.dc.html', '앱 · 버킷에서 고르기', 360, 640, win_pick()),
  ('D3WinStrip.dc.html', '앱 · 낮은 창, 가사 켬', 360, 200, win_strip()),
  ('D3WinRow.dc.html', '앱 · 낮은 창, 가사 끔', 360, 130, win_row())]
def write(n, s): io.open(os.path.join(HERE, n), 'w', encoding='utf-8', newline='\n').write(s)
for n, t, w, h, b in OUT: write(n, A['page'](t, b, w, h))
write('manifest.json', json.dumps([dict(file=n, title=t, w=w, h=h) for n, t, w, h, _ in OUT], ensure_ascii=False, indent=1))
write('check.html', f'<!doctype html><html lang="ko"><meta charset="utf-8">{A["FONTS"]}<style>a{{color:inherit}}</style><body style="margin:0;padding:16px;width:1680px;display:flex;flex-wrap:wrap;gap:16px;background:#999">' + ''.join(f'<div style="flex:none">{b}</div>' for n, t, w, h, b in OUT))
