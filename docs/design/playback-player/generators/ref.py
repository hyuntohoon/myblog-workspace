import io, json
exec(io.open('gen.py',encoding='utf-8').read())   # tokens, page(), first-page boards

INK='#1a1a1a'; GREY='#e4e1da'; MID='#8a857c'; RED='#c8332b'
def B(x,y,w,h,label='',kind='',r=6,size=13):
    st = f'background:{GREY};border:1.5px solid transparent'
    if 'new' in kind: st = f'background:#fff;border:2px solid {RED}'
    if 'u' in kind.split(): st = st.split(';')[0]+f';border:1.5px dashed {MID}'
    if 'bar' in kind: st = f'background:#d3cfc6;border:1.5px solid transparent'
    return (f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;box-sizing:border-box;{st};border-radius:{r}px;display:flex;align-items:center;justify-content:center;text-align:center;white-space:pre-line;font:500 {size}px/1.35 {SANS};color:{INK};overflow:hidden">{label}</div>')
def T(x,y,w,label,size=12,color=MID,weight=400):
    return f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;font:{weight} {size}px/1.4 {SANS};color:{color};white-space:pre-line">{label}</div>'
def frame(w,h,inner,title,note):
    return (f'<div style="position:relative;width:{w}px;height:{h}px;background:#f7f6f2;overflow:hidden">'
      f'{T(16,10,w-32,title,16,INK,600)}{T(16,34,w-32,note,12)}{inner}</div>')
LEG = '빨간 테두리 = buckit에 없는 기능 · 점선 = 공식 자료로 위치를 확인 못 함'

# ── mobile ──
sp = (B(16,64,44,32,'닫기') + B(70,64,250,32,'재생 중인 목록 이름') + B(330,64,44,32,'⋯','new')
  + B(45,106,300,270,'앨범 표지\n좌우로 밀면 곡 넘김','new')
  + B(16,388,300,46,'제목 · 가수') + B(326,388,48,46,'저장')
  + B(16,444,358,24,'진행 막대 · 시간')
  + B(16,478,62,48,'셔플') + B(90,478,62,48,'이전') + B(164,478,62,48,'재생') + B(238,478,62,48,'다음') + B(312,478,62,48,'반복')
  + B(16,538,176,40,'기기 연결') + B(198,538,176,40,'대기열\n(셔플·반복·잠자기 타이머)',size=11)
  + T(16,590,358,'↓ 아래로 스크롤하면',12,INK,600)
  + B(16,612,358,66,'가사 미리보기 → 누르면 전체 가사 · 가사 공유','new')
  + B(16,686,176,52,'크레딧\n(작사·작곡·프로듀서)','new') + B(198,686,176,52,'아티스트 소개\n(위치 미확인)','new u')
  + T(16,752,358,'닫기: 아래로 쓸어내리기(미확인)\n\n작은 바(화면 아래): 누르면 이 화면이 열림',12)
  + B(8,806,374,30,'작은 바 · 좌우로 밀어 곡 넘김(외부 자료)','bar',size=12))
ap = (B(165,66,60,8,'') + T(150,80,90,'쓸어내려 닫기',11)
  + B(45,102,300,300,'앨범 표지')
  + B(16,416,262,46,'제목 · 가수') + B(284,416,44,46,'★\n좋아요',size=11) + B(332,416,44,46,'⋯','new')
  + B(16,474,358,26,'진행 막대 · 시간')
  + B(60,514,80,52,'이전') + B(155,514,80,52,'재생') + B(250,514,80,52,'다음')
  + B(40,582,310,26,'음량 막대')
  + B(30,624,100,48,'가사') + B(145,624,100,48,'AirPlay\n(기기)') + B(260,624,100,48,'대기열')
  + T(16,688,358,'대기열 안: 순서 변경 · 밀어서 삭제 · 지난 곡 · 셔플 · 반복 · 자동 재생\n⋯ 안: 크레딧 보기 · 전체 가사 등',12,INK)
  + B(8,806,374,30,'작은 바: 제목 · 일시정지 · 다음 · 좌우로 밀어 곡 넘김','bar',size=12)
  + T(16,752,358,'작은 바를 누르면 이 화면이 열림',12))

# ── browser / desktop 960×600 ──
def bottom_bar(extra_right):
    s = B(0,520,960,80,'','bar',0) + B(12,532,190,56,'표지 · 제목 · 저장')
    s += B(330,530,44,32,'셔플') + B(380,530,44,32,'이전') + B(430,530,44,32,'재생') + B(480,530,44,32,'다음') + B(530,530,44,32,'반복')
    s += B(300,568,270,22,'진행 막대')
    x = 960-12-sum(w+4 for _,w,_ in extra_right)
    for label,w,k in extra_right:
        s += B(x,540,w,40,label,k,size=11); x += w+4
    return s
spweb = (B(12,62,190,446,'내 라이브러리','u') + B(210,62,480,446,'보고 있는 페이지')
  + B(698,62,250,446,'"지금 재생" 패널 (오른쪽)\n\n아티스트 소개 · 공연 · 굿즈\n크레딧 · 다음 곡','new')
  + bottom_bar([('패널',40,'new'),('가사',40,''),('대기열',50,''),('기기',40,''),('음량',60,''),('작은 창',50,'u')]))
spdesk = (B(12,62,190,446,'내 라이브러리') + B(210,62,480,446,'보고 있는 페이지')
  + B(698,62,250,250,'"지금 재생" / 대기열 패널\n(오른쪽, 폭 조절 가능)','new')
  + B(698,322,250,186,'작은 창 (항상 위에 뜸)\n\n표지 · 재생/이전/다음\n셔플 · 반복 · 저장\n크기 3가지 · 가사는 없음','')
  + bottom_bar([('패널',40,'new'),('가사',40,''),('대기열',50,''),('기기',40,''),('음량',60,''),('작은 창',50,''),('전체 화면',56,'')]))
apweb = (B(12,62,700,446,'보고 있는 페이지\n\n표지를 누르면 → 전체 화면 플레이어\n(큰 표지 + ★ · ⋯ · 진행 · 재생 · 음량)\n창을 좁히면 → 작은 창 형태(가사 · 대기열)')
  + B(720,62,228,446,'대기열 (오른쪽)\n\n다음 곡 · 모두 지우기')
  + B(90,514,780,70,'','bar',35)
  + B(112,532,40,34,'셔플',size=11)+B(156,532,40,34,'이전',size=11)+B(200,532,40,34,'재생',size=11)+B(244,532,40,34,'다음',size=11)+B(288,532,40,34,'반복',size=11)
  + B(348,526,300,46,'표지 · 제목 · 진행 · ⋯') + B(660,532,60,34,'가사','u',size=11)+B(726,532,60,34,'대기열',size=11)+B(792,532,60,34,'음량',size=11)
  + T(16,588,928,'⋯ 안: 크레딧 · 링크 복사 · 삽입 (로그아웃 상태에서 확인)',11))
apwin = (B(0,62,960,56,'','bar',0) + B(130,72,240,36,'셔플 · 이전 · 재생 · 다음 · 반복','u',size=12) + B(384,70,330,40,'표지 · 제목 · 진행','u',size=12) + B(726,72,100,36,'음량') + B(838,72,110,36,'대기열 버튼')
  + B(12,128,190,460,'보관함 메뉴','u') + B(210,128,480,460,'보고 있는 페이지')
  + B(698,128,250,280,'가사 / 대기열 패널 (오른쪽)\n\n지난 곡 · 자동 재생')
  + B(698,418,250,170,'작은 창 (표지를 누르면)\n\n진행 · 음량 · 가사 · 대기열\n⋯ · 전체 화면'))

# ── feature table ──
ROWS = [('재생 · 이전 · 다음 · 셔플 · 반복','O','O','O'),('진행 막대로 이동 · 음량','O','O','O'),('좋아요 / 저장','O','O','O'),('재생 기기 고르기','O','O','O'),
 ('대기열 보기 · 순서 변경 · 삭제','O','O','O'),('가사','O (한국어 번역)','O','O'),('작은 창 (항상 위)','O (데스크톱 앱)','O','O'),
 ('⋯ 메뉴','X','O','O'),('크레딧 (만든 사람)','X','O','O'),('플레이어 안 가사 미리보기','X','O','확인 못 함'),
 ('좌우로 밀어 곡 넘김','X','O','O'),('아티스트 소개','플레이어 안에는 X','O','확인 못 함'),('잠자기 타이머','X','O','확인 못 함'),('지난 곡 목록','X','확인 못 함','O')]
def cell(v,w,head=False):
    color = RED if v.startswith('X') or v.startswith('플레이어 안에는') else INK
    return f'<div style="width:{w}px;font:{600 if head else 400} 13px/1.3 {SANS};color:{color}">{v}</div>'
table = ''.join(f'<div style="height:44px;display:flex;align-items:center;border-bottom:1px solid rgba(26,26,26,.14)">{cell(a,330)}{cell(b,190)}{cell(c,150)}{cell(d,150)}</div>' for a,b,c,d in ROWS)
thead = f'<div style="height:36px;display:flex;align-items:center;border-bottom:2px solid {INK}">{cell("기능",330,True)}{cell("buckit 지금",190,True)}{cell("Spotify",150,True)}{cell("Apple Music",150,True)}</div>'
feat = f'<div style="width:880px;height:844px;box-sizing:border-box;background:#fff;padding:30px 30px;overflow:hidden"><div style="font:600 20px {SERIF};color:{INK};margin-bottom:18px">기능 비교</div>{thead}{table}</div>'

ref = {
 'RefFeatures.dc.html': ('기능 비교표', feat, 880, 844, 940, 0),
 'RefSpMobile.dc.html': ('Spotify · 모바일', frame(390,844,sp,'Spotify · 모바일 앱','빨간 테두리 = buckit에 없음 · 점선 = 위치 미확인'), 390,844,0,0),
 'RefApMobile.dc.html': ('Apple Music · 아이폰', frame(390,844,ap,'Apple Music · 아이폰','빨간 테두리 = buckit에 없음 · 점선 = 위치 미확인'), 390,844,470,0),
 'RefSpWeb.dc.html': ('Spotify · 웹 브라우저', frame(960,610,spweb,'Spotify · 웹 브라우저',LEG), 960,610,0,964),
 'RefApWeb.dc.html': ('Apple Music · 웹 브라우저', frame(960,610,apweb,'Apple Music · 웹 브라우저',LEG), 960,610,1040,964),
 'RefSpDesk.dc.html': ('Spotify · 데스크톱 앱', frame(960,610,spdesk,'Spotify · 데스크톱 앱',LEG), 960,610,0,1694),
 'RefApDesk.dc.html': ('Apple Music · 윈도우 앱', frame(960,610,apwin,'Apple Music · 윈도우 앱',LEG), 960,610,1040,1694),
}
canvas['pages'] = [{'id':'bar','name':'바 시안'},{'id':'ref','name':'Spotify·Apple Music'}]
canvas['launch'] = {'view':'canvas','page':'ref'}
canvas['notes']['refhead'] = {'x':0,'y':-220,'text':'Spotify · Apple Music 기능 배치 (실제 화면이 아닌 배치도)','kind':'title1','maxW':2000,'page':'ref'}
for f,(title,body,w,h,x,y) in ref.items():
    io.open('project/'+f,'w',encoding='utf-8',newline='\n').write(page(title, body, w, h))
    canvas['boards'][f] = {'x':x,'y':y,'w':w,'h':h,'title':title,'page':'ref'}
    canvas['order'].append(f)
io.open('project/canvas.json','w',encoding='utf-8',newline='\n').write(json.dumps(canvas, ensure_ascii=False))

cells = ''.join(f'<div style="position:absolute;left:{x}px;top:{y}px;outline:1px solid #777">{body.strip()}</div>' for f,(t,body,w,h,x,y) in ref.items())
io.open('refcheck.html','w',encoding='utf-8').write(f'<!doctype html><meta charset="utf-8">{FONTS}<body style="margin:0;width:2000px;height:2320px;position:relative;background:#999">{cells}')
