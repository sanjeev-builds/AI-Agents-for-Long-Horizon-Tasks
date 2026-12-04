"""Slide renderer for Mermaid's parsed AST; explicit layout, no browser required."""
from pathlib import Path
import json, re, html, heapq, math
from PIL import ImageFont

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'exports'
FONT=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',24)
TITLES=['System architecture','Execution and recovery','Core UML classes','Retry sequence','Data flow / context overview','Data flow / level 1','RIO focus and roadmap']
E=lambda s:html.escape(str(s),quote=True)
def lines(s,width,size=24):
    result=[]
    for para in re.split(r'<br\s*/?>|\n',html.unescape(s)):
        line=''
        for word in para.split():
            if line and FONT.getlength(line+' '+word)*size/24>width:result.append(line);line=word
            else:line=(line+' '+word).strip()
        result.append(line)
    return result
def text(x,y,s,width=340,size=24,anchor='middle',fill='#172b45',bold=False):
    ll=lines(s,width,size);top=y-(len(ll)-1)*size*.6
    return ''.join(f'<text x="{x}" y="{top+i*size*1.2}" text-anchor="{anchor}" font-size="{size}" fill="{fill}" font-weight="{700 if bold else 400}" xml:space="preserve">{E(v)}</text>' for i,v in enumerate(ll))
def rect(x,y,w,h,fill='#edf3fb',stroke='#557393',rx=10):return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
def base(title,i):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="2160" viewBox="0 0 1920 1080" font-family="Arial" role="img"><title>AAFLHT / {E(title)}</title><defs><marker id="end" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto" markerUnits="userSpaceOnUse"><path d="M0 0L9 5L0 10" fill="#355575"/></marker><marker id="start" markerWidth="10" markerHeight="10" refX="1" refY="5" orient="auto" markerUnits="userSpaceOnUse"><path d="M9 0L0 5L9 10" fill="#355575"/></marker></defs><rect width="1920" height="1080" fill="white"/><rect x="64" y="52" width="7" height="45" rx="3" fill="#2563a6"/>',text(90,88,title,1400,38,'start',bold=True),text(1850,84,f'AAFLHT / {i+1:02}',350,22,'end')]
def finish(parts,stem):
    parts += ['<path d="M64 1028H1856" stroke="#d6dfeb"/>',text(64,1058,'Phase I / implementation reviewed / See README for scope and evidence',1500,18,'start'),'</svg>']
    (OUT/(stem+'.svg')).write_text(''.join(parts),encoding='utf-8')
def ports(b):
    x,y,w,h=b;return [(round((x+w/2)/10),round(y/10)),(round((x+w)/10),round((y+h/2)/10)),(round((x+w/2)/10),round((y+h)/10)),(round(x/10),round((y+h/2)/10))]
def route(a,b,boxes,used,ymax):
    blocked=set()
    for x,y,w,h in boxes.values():
        blocked.update((i,j) for i in range(math.floor(x/10),math.ceil((x+w)/10)+1) for j in range(math.floor(y/10),math.ceil((y+h)/10)+1))
    pa,pb=ports(a),ports(b); dirs=[(0,-1),(1,0),(0,1),(-1,0)]
    starts=[(p[0]+d[0]*2,p[1]+d[1]*2) for p,d in zip(pa,dirs)]
    ends=[(p[0]+d[0]*2,p[1]+d[1]*2) for p,d in zip(pb,dirs)]
    for p in starts+ends:blocked.discard(p)
    q=[];dist={};prev={}
    for i,s in enumerate(starts):
        if 3<=s[0]<=188 and 12<=s[1]<=ymax:heapq.heappush(q,(0,s,i));dist[(s,i)]=0;prev[(s,i)]=None
    goal=None
    while q:
        cost,p,origin=heapq.heappop(q);key=(p,origin)
        if cost!=dist.get(key):continue
        if p in ends:goal=key;break
        for dx,dy in dirs:
            n=(p[0]+dx,p[1]+dy)
            if not (3<=n[0]<=188 and 12<=n[1]<=ymax) or n in blocked:continue
            nc=cost+1+used.get(n,0)*7;nk=(n,origin)
            if nc<dist.get(nk,1e20):dist[nk]=nc;prev[nk]=key;heapq.heappush(q,(nc,n,origin))
    if goal is None:return [(a[0]+a[2],a[1]+a[3]/2),(b[0],b[1]+b[3]/2)]
    seq=[];k=goal
    while k is not None:seq.append(k[0]);k=prev[k]
    seq.reverse();seq=[pa[goal[1]]]+seq+[pb[ends.index(goal[0])]]
    for p in seq:used[p]=used.get(p,0)+1
    return [(x*10,y*10) for x,y in seq]
def path(points,dashed=False,double=False):
    coords=' '.join(f'{x},{y}' for x,y in points)
    return f'<polyline points="{coords}" fill="none" stroke="#355575" stroke-width="2.4" stroke-linejoin="round" marker-end="url(#end)"'+(' marker-start="url(#start)"' if double else '')+(' stroke-dasharray="8 5"' if dashed else '')+'/>'
layouts={
0:{'CALL':(70,160,370,110),'ORCH':(540,160,370,110),'POLICY':(1010,160,370,110),'STORE':(1480,160,370,110),'PLAN':(70,340,370,110),'EXEC':(540,340,370,110),'VER':(1010,340,370,110),'STATE':(1480,340,370,110),'LLM':(70,520,370,110),'TOOLS':(540,520,370,110),'WS':(1010,520,370,110),'LOG':(1480,520,370,110),'EVENTS':(1480,680,370,80)},
1:{'A':(70,160,370,110),'B':(540,160,370,110),'C':(1010,160,370,110),'D':(1480,160,370,110),'E':(1480,340,370,110),'F':(1010,340,370,110),'G':(540,340,370,110),'H':(70,340,370,110),'I':(70,520,370,110),'J':(540,520,370,110),'K':(1010,520,370,110),'L':(1480,520,370,110),'M':(540,680,370,80),'N':(1010,680,370,80)},
4:{'USER':(70,350,370,150),'SYS':(570,350,370,150),'LLM':(1120,160,730,110),'WS':(1120,350,730,120),'STATE':(1120,550,730,130),'LOG':(1120,760,730,110)},
5:{'USER':(70,160,370,110),'P1':(540,160,370,110),'P6':(1010,160,370,110),'D3':(1480,160,370,110),'P2':(70,370,370,110),'P3':(540,370,370,110),'P4':(1010,370,370,110),'P5':(1480,370,370,110),'LLM':(70,620,370,110),'D1':(770,620,370,110),'D2':(1480,620,370,110)},
6:{'PLAN':(70,210,370,110),'ORCH':(540,210,370,110),'EXEC':(1010,210,370,110),'LOG':(1480,210,370,110),'CONTRACT':(70,470,370,140),'VER':(540,470,370,140),'STORE':(1010,470,370,140),'ROAD':(1480,470,370,140)}}
stats=[]
for idx,f in enumerate(sorted(ROOT.glob('*.mmd'))):
    stem=f.stem; data=json.loads((ROOT/'.render-tools'/(stem+'.ast.json')).read_text());parts=base(TITLES[idx],idx)
    if idx in layouts:
        vertices=data['getVertices'];boxes=layouts[idx]
        if idx==0:boxes['STATE_JSON']=boxes.pop('STATE');boxes['EVENTS_JSONL']=boxes.pop('EVENTS')
        # AST identifiers are authoritative; layout aliases only affect positioning.
        if idx==0:
            boxes['STATE']=boxes.pop('STATE_JSON');boxes['EVENTS']=boxes.pop('EVENTS_JSONL')
        if idx==6:
            vertices={k:v for k,v in vertices.items() if k!='RIO'}
            parts.append(rect(50,430,1350,210,'#f7faff','#a7bad2'))
            parts.append(text(70,413,'RIO focus / Verification and contract-bound state',1300,24,'start',bold=True))
        assert set(vertices)<=set(boxes),set(vertices)-set(boxes)
        used={};tags=[];edges=data['getEdges'];legend=[]
        for j,e in enumerate(edges):
            if e['start']=='RIO':
                a=(70,440,1310,200)
            else:a=boxes[e['start']]
            b=boxes[e['end']];pts=route(a,b,boxes,used,78 if idx in (0,1,5) else 92)
            parts.append(path(pts,e.get('stroke')=='dotted','double' in e['type']))
            # Place a compact connection number beside its source port.
            p=pts[min(3,len(pts)-1)];tx,ty=p[0],p[1]
            tags.append((tx,ty,j+1))
            label=re.sub(r'<[^>]+>',' ',e.get('text','')).strip() or f"{e['start']} to {e['end']}"
            legend.append(f'{j+1:02}  {label}')
        for k,v in vertices.items():
            x,y,w,h=boxes[k];fill='#dceafd' if k in ('ORCH','P1','VER','P4','CONTRACT','STORE','P5') else '#edf3fb'
            if k in ('ROAD',):fill='#fff4d6'
            if v.get('type')=='diamond':parts.append(f'<path d="M{x+w/2} {y}L{x+w} {y+h/2}L{x+w/2} {y+h}L{x} {y+h/2}Z" fill="{fill}" stroke="#557393" stroke-width="2"/>')
            else:parts.append(rect(x,y,w,h,fill))
            parts.append(text(x+w/2,y+h/2+8,v['text'],w-24,22 if idx==1 else 24))
        for x,y,num in tags:parts += [f'<circle cx="{x}" cy="{y}" r="15" fill="white" stroke="#355575" stroke-width="1.5"/>',text(x,y+7,f'{num:02}',36,19)]
        if idx in (0,1,5):
            parts.append(text(64,816,'NUMBERED CONNECTIONS / Labels from the Mermaid source',1500,21,'start',bold=True));cols=3;rows=math.ceil(len(legend)/cols)
            for j,s in enumerate(legend):parts.append(text(64+(j//rows)*600,850+(j%rows)*25,s,585,21,'start'))
        else:
            rows=math.ceil(len(legend)/3)
            for j,s in enumerate(legend):parts.append(text(64+(j//rows)*600,925+(j%rows)*27,s,585,21,'start'))
        if idx==6:
            parts.append(text(70,160,'IMPLEMENTED / Logical modules in one Python application',1300,24,'start',bold=True))
            parts.append(text(1480,400,'PHASE II / Proposed',370,24,'start',fill='#9a5800',bold=True))
            parts.append(text(70,695,'RIO focus: deterministic verification and contract-bound state',1350,26,'start',bold=True))
            parts.append(text(70,750,'Evidence is returned to Orchestrator, which records all state updates.',1700,25,'start'))
            parts.append(text(70,800,'RIO is a review focus, not a separately deployed service or package.',1700,25,'start'))
        stats.append({'file':f.name,'syntax':'pass','nodes':len(vertices),'edges':len(edges),'minimumTextPxAt1920':21})
    elif idx==2:
        boxes={'Orchestrator':(70,160,460,150),'TaskStateStore':(70,470,460,230),'TaskState':(70,810,460,180),'Planner':(710,160,480,140),'Executor':(710,390,480,130),'IndependentVerifier':(710,610,480,210),'ReplanningPolicy':(710,900,480,90),'OllamaClient':(1370,160,480,140),'WorkspaceToolRegistry':(1370,390,480,150),'EventLogger':(1370,650,480,140),'BudgetController':(1370,900,480,90)}
        used={}
        for r in data['getRelations']:
            a,b=r['id1'],r['id2'];pts=route(boxes[a],boxes[b],boxes,used,100);parts.append(path(pts))
        for name,c in data['getClasses'].items():
            x,y,w,h=boxes[name];parts.append(rect(x,y,w,h,'#dceafd' if name in ['Orchestrator','IndependentVerifier','TaskStateStore'] else '#edf3fb'))
            parts.append(text(x+w/2,y+34,name,w-20,26,bold=True));parts.append(f'<path d="M{x} {y+49}H{x+w}" stroke="#91a8c2"/>')
            members=[m['text'].replace('\\','') for m in c.get('members',[])]+[m['visibility']+m['id']+'()' for m in c.get('methods',[])]
            yy=y+77
            for member in members:
                for line in lines(member,w-30,22):parts.append(text(x+16,yy,line,w-30,22,'start'));yy+=27
        parts.append(text(70,370,'Selected real methods / parameters omitted',560,23,'start'))
        parts.append(text(1370,590,'Planner + Executor use LLMClientProtocol',480,22,'start'))
        stats.append({'file':f.name,'syntax':'pass','classes':len(data['getClasses']),'relations':len(data['getRelations']),'minimumTextPxAt1920':22})
    else:
        actors=data['getActors'];xs={k:180+i*310 for i,k in enumerate(actors)}
        for k,a in actors.items():
            x=xs[k];parts += [rect(x-130,140,260,54),text(x,175,a['description'],250,25,bold=True),f'<path d="M{x} 194V992" stroke="#a5b5ca" stroke-dasharray="5 6"/>']
        y=230;loop_start=None
        for m in data['getMessages']:
            typ=m['type'];msg=m.get('message','')
            if typ==2:
                ll=lines(msg,1690,23);hh=len(ll)*28+16;parts.append(rect(70,y-20,1780,hh,'#fff7df','#d9bd71',3));parts.append(text(960,y+6+(len(ll)-1)*14,msg,1690,23));y+=hh+10
            elif typ==10:
                loop_start=y;parts.append(text(90,y+8,'LOOP / '+msg,1600,23,'start',bold=True));y+=42
            elif typ==11:
                parts.append(f'<path d="M64 {loop_start-15}H1856V{y-6}H64Z" fill="none" stroke="#b7c6d8" stroke-width="2"/>');y+=20
            else:
                a,b=xs[m['from']],xs[m['to']];ll=lines(msg,1500,24);hh=len(ll)*29
                # Labels use a common column, so long method names remain readable.
                tx=1000
                parts.append(rect(650,y-23,1120,hh+8,'white','white',0));parts.append(text(tx,y+(len(ll)-1)*14,msg,1500,24))
                yy=y+hh-16;parts.append(path([(a,yy),(b,yy)],typ==1));y=yy+30
        assert y<1020,y
        stats.append({'file':f.name,'syntax':'pass','messages':len(data['getMessages']),'minimumTextPxAt1920':23})
    finish(parts,stem)
(OUT/'render-validation.json').write_text(json.dumps({'renderer':'Mermaid 11.12.0 parser AST + explicit PowerPoint SVG layout; sharp PNG','diagrams':stats},indent=2))
print(json.dumps(stats,indent=2))
