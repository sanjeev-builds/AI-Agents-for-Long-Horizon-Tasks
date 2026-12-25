"""Generate Agent World assets with Blender 4.5 in background/factory mode.
One Blender unit = 100 logical px horizontally, 55 px in floor depth.
Run from the project root. No external textures or add-ons required.
"""
import bpy, bmesh, math, sys
from math import cos, sin, pi, atan2
from pathlib import Path
from mathutils import Vector
from functools import lru_cache

bpy.ops.wm.read_factory_settings(use_empty=True)
out = Path(__file__).resolve().parents[1] / 'public' / 'lab'
out.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 12
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 3
scene.render.film_transparent = True
scene.render.image_settings.file_format = 'WEBP'
scene.render.image_settings.quality = 95
scene.render.image_settings.color_mode = 'RGBA'
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
prefs = bpy.context.preferences.addons['cycles'].preferences
try:
    prefs.compute_device_type = 'CUDA'
    prefs.refresh_devices()
    for d in prefs.devices:
        d.use = d.type == 'CUDA'
    if any(d.use for d in prefs.devices):
        scene.cycles.device = 'GPU'
except (TypeError, RuntimeError):
    pass

def add(data, name):
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    return obj

camera = add(bpy.data.cameras.new('Lens'), 'Lab camera')
camera.data.type = 'ORTHO'
camera.rotation_euler.x = math.acos(.55)
camera.location = (0, -30 * math.sqrt(1-.55**2), 16.5)
scene.camera = camera
scene.world = bpy.data.worlds.new('Ambient')
scene.world.color = (.22, .28, .46)

def light(x,y,z,energy,color,width):
    lamp = add(bpy.data.lights.new('Softbox','AREA'),'Softbox')
    lamp.location = (x,y,z)
    lamp.rotation_euler = (-lamp.location).to_track_quat('-Z','Y').to_euler()
    lamp.data.energy = energy
    lamp.data.size = width
    lamp.data.color = color
light(-4,-6,10,1100,(1,.91,.85),7)
light(4,3,6,830,(.53,.78,1),5)
light(2,-4,4,260,(.74,.84,1),5)

ink = '101724'
dark = '243247'
steel = '56697E'
slate = '39495F'
silver = 'B0BEC9'
ivory = 'ECF1F5'
colors = ['FF743C','3E94FF','A477FF','FFB330','2BE495','13CDBF']
ids = ['orchestrator','planner','executor','recovery','verifier','state_store']
places = [(600,200),(320,315),(880,315),(320,517),(880,517),(600,640)]
def world(x,y):
    return ((x-600)/100,(385-y)/55)
def glow(col):
    return '+'+col

@lru_cache(None)
def material(col):
    mat = bpy.data.materials.new(col)
    rgb = [pow(int(col[-6:][i:i+2],16)/255,2.2) for i in (0,2,4)]+[1]
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = rgb
    shader.inputs['Roughness'].default_value = .34
    shader.inputs['Metallic'].default_value = .32 if col in [steel,slate,dark,ink] else .08
    if col.startswith('+'):
        shader.inputs['Emission Color'].default_value = rgb
        shader.inputs['Emission Strength'].default_value = 2.7
    mat.diffuse_color = rgb
    return mat

@lru_cache(None)
def mesh(w,d,h,col,r,n):
    bm = bmesh.new()
    if n:
        bmesh.ops.create_cone(bm,cap_ends=True,segments=n,radius1=.5,radius2=.5,depth=1)
    else:
        bmesh.ops.create_cube(bm,size=1)
    bmesh.ops.scale(bm,vec=(w,d,h),verts=bm.verts[:])
    if r:
        bmesh.ops.bevel(bm,geom=bm.edges[:],offset=min(r,min(w,d,h)*.485),segments=5 if r>.07 else 2,affect='EDGES',clamp_overlap=True)
    m = bpy.data.meshes.new('Module')
    bm.to_mesh(m)
    bm.free()
    m.materials.append(material(col))
    return m

origin = (0,0,0)
angle = 0
group = 'deck'
def base(x=0,y=0,z=0,a=0):
    global origin,angle
    origin = x,y,z
    angle = a
def box(x,y,z,w,d,h,col,r=.016,n=0,a=0,tilt=0):
    obj = add(mesh(round(w,4),round(d,4),round(h,4),col,r,n),group)
    obj.location = (origin[0]+x*cos(angle)-y*sin(angle),origin[1]+x*sin(angle)+y*cos(angle),origin[2]+z)
    obj.rotation_euler = (tilt,0,a+angle)
    return obj
def disk(x,y,z,w,h,c,n=24):
    return box(x,y,z,w,w,h,c,.009,n)
def line(a,b,z,w,c,h=.014):
    dx,dy = b[0]-a[0],b[1]-a[1]
    box((a[0]+b[0])/2,(a[1]+b[1])/2,z,math.hypot(dx,dy),w,h,c,0,a=atan2(dy,dx))

def shell(points,z,h,col,bevel):
    bm = bmesh.new()
    face = bm.faces.new([bm.verts.new((x,y,z)) for x,y in points])
    geo = bmesh.ops.extrude_face_region(bm,geom=[face])['geom']
    bmesh.ops.translate(bm,vec=(0,0,h),verts=[v for v in geo if isinstance(v,bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:])
    bmesh.ops.bevel(bm,geom=bm.edges[:],offset=bevel,segments=2,affect='EDGES')
    m = bpy.data.meshes.new('Foundation')
    bm.to_mesh(m)
    bm.free()
    m.materials.append(material(col))
    add(m,group)

def rack(x,y,h,c):
    box(x,y,h/2,.44,.49,h,dark,.035)
    box(x,y-.25,h/2,.37,.03,h-.10,ink)
    for j in range(int((h-.09)/.135)):
        z=.1+j*.135
        box(x,y-.27,z,.33,.042,.092,steel,.008)
        box(x-.042,y-.294,z,.20,.01,.038,ink,0)
        box(x+.115,y-.294,z,.044,.01,.039,glow(c) if j%3 else glow('FFB24F'),0)
    box(x,y,h,.37,.43,.045,steel)
    for j in range(5):
        box(x,y-.12+j*.056,h+.025,.24,.024,.008,ink,0)

def lab():
    rim = [(-5.8,-1.78),(-4.72,-3.5),(-2.12,-5.95),(2.12,-5.95),(4.72,-3.5),(5.8,-1.78),(5.8,2.28),(3.38,4.35),(-3.38,4.35),(-5.8,2.28)]
    shell(rim,-.51,.44,dark,.06)
    shell(rim,-.22,.055,steel,.012)
    shell(rim,-.14,.14,slate,.025)
    for i in range(-9,10):
        for j in range(-9,8):
            x,y=i*.59,j*.59
            if abs(x)<5.54 and abs(x)+max(0,-y-1.5)*.97<5.74 and abs(x)+max(0,y-1.9)*1.15<5.65:
                box(x,y,.007,.582,.582,.023,slate if (i+j)%4 else '42526A',.006)
    for side in [-1,1]:
        for k in range(8):
            box(side*(.26+.47*k),-5.959,-.33,.36,.03,.12,ink)
            if k%3==1:
                box(side*(.26+.47*k),-5.982,-.33,.23,.02,.045,glow(colors[5]))
        for j in range(7):
            x=side*(.18+.45*j)
            box(x,4.21,.635,.44,.30,1.27,dark,.025)
            box(x,4.045,.69,.363,.08,1.09,steel)
            box(x,3.994,.76,.29,.036,.84,ink)
            box(x,3.97,.86,.042,.025,.52,glow('9CDBFF'))
        for j in range(4):
            base(side*(3.61+j*.59),3.88-j*.51,0,-side*.69)
            rack(0,0,1.49-j*.045,colors[1 if side<0 else 2])
        base()
        box(5.59*side,0,.29,.26,4.52,.58,dark,.032)
        box(5.59*side,0,.59,.17,4.42,.04,silver)
        for sign in [-1,1]:
            rack(5.18*side,1.54*sign,1.28,'9CD7FF')
            rack(4.68*side,1.54*sign,1.12,colors[1 if side<0 else 2])
            for j in range(4):
                box(side*4.57,sign*.94+j*.042,.04,.42,.022,.017,ink,0)
        for j in range(2):
            x=side*(3.08+.76*j)
            box(x,-3.83+j*.33,.192,.65,.55,.37,dark,.046)
            box(x,-3.83+j*.33,.39,.62,.51,.071,steel)
            for m in [-1,1]:
                box(x+.19*m,-3.83+j*.33,.418,.069,.52,.041,'ECB15A')
        disk(side*4.74,-.4,.14,.86,.26,ink,8)
        disk(side*4.74,-.4,.285,.76,.051,steel,8)
        disk(side*4.74,-.4,.33,.59,.051,glow('FFB658' if side<0 else '98C9FF'),8)
        disk(side*4.74,-.4,.38,.52,.05,ink,8)
    for i,gate in enumerate([(600,305),(450,380),(750,380),(450,432),(750,432),(600,507)]):
        points=[world(*places[i]),world(*gate),world(600,406)]
        for u,v in zip(points,points[1:]):
            line(u,v,.034,.154,ink)
            line(u,v,.05,.034,glow(colors[i]))
        x,y=points[0]
        base(x,y)
        c=colors[i]
        disk(0,.15,.057,2.86,.072,dark,8)
        disk(0,.15,.10,2.83,.039,glow(c),8)
        disk(0,.15,.148,2.78,.06,'566379',8)
        disk(0,0,.18,1.28,.043,dark)
        disk(0,0,.21,1.12,.015,glow(c))
        disk(0,0,.222,1.03,.018,slate)
        for s in [-1,1]:
            base(x+s*.836,y+.79,.18,s*.48)
            if i==5 or (i==2 and s==1):
                for k in range(4):
                    disk(0,0,.14+k*.255,.59,.245,dark)
                    disk(0,0,.22+k*.255,.60,.049,glow(c))
                disk(0,0,1.045,.48,.043,steel)
                continue
            box(0,0,.178,.925,.55,.36,dark,.045)
            box(0,0,.37,.96,.61,.077,silver,.025)
            box(0,-.16,.419,.60,.192,.024,ink)
            for j in range(6):
                box(-.22+.079*j,-.16,.434,.057,.108,.014,steel if j!=5 else glow(c),0)
            box(0,.14,.64,.12,.10,.495,ink)
            box(0,.13,.89,.98,.14,.609,ink,.043)
            box(0,.054,.89,.892,.015,.52,'19314B')
            box(0,.04,1.086,.77,.013,.03,glow(c),0)
            for j in range(6):
                w=.12+.042*((j*7+i)%5)
                box(-.38+w/2,.04,.70+.061*j,w,.012,.018,glow(c if j%2 else '76AAD3'),0)
            if i==4:
                for a,b in [((.06,.89),(.158,.76)),((.158,.76),(.34,1.013))]:
                    dx,dz=b[0]-a[0],b[1]-a[1]
                    check=box((a[0]+b[0])/2,.04,(a[1]+b[1])/2,math.hypot(dx,dz),.02,.04,glow(c),0)
                    check.rotation_euler.y=-atan2(dz,dx)
            else:
                for j in range(5):
                    h=.065+.046*((j*3+i)%6)
                    box(.067+j*.069,.04,.69+h/2,.043,.012,h,glow(c),0)
        base(x,y,.18)
        if i==0:
            box(0,1.18,.81,1.19,.14,1.08,ink,.06)
            for j in range(3):
                box(0,1.09,1.149-j*.129,.56-.1*j,.04,.058,glow(c))
        if i==3:
            box(-1.11,-.28,.21,.437,.46,.425,c,.048)
            for w,h in [(.23,.062),(.062,.23)]:
                box(-1.11,-.517,.21,w,.02,h,ink)
        base()
    for w,z,c in [(1.37,.085,ink),(1.19,.16,steel),(.99,.206,ink),(.835,.236,glow('A0DCFC')),(.78,.25,dark)]:
        disk(0,-.38,z,w,.077,c,8)
    for j in range(3):
        line((-.19+j*.123,-.534),(-.038+j*.123,-.212),.304,.063,glow('C5DEFF'))

def robot(i,pose):
    c=colors[i]
    lift=pose==3
    stride=1 if pose==1 else -1 if pose==2 else 0
    dz=.045 if stride else 0
    for side in [-1,1]:
        box(side*.133,-.075+side*stride*.123,.11+max(0,side*stride)*.07,.223,.352,.214,ink,.071)
        box(side*.133,-.155+side*stride*.123,.124+max(0,side*stride)*.07,.211,.26,.145,silver,.061)
        h=.385+dz+(.126 if lift or pose==4 and side==1 else 0)
        box(side*.31,-.052-side*stride*.164,h,.16,.215,.329,c,.076,tilt=side*stride*.54)
        box(side*.31,-.074-side*stride*.18,h-.133,.16,.214,.136,dark,.05)
    box(0,0,.391+dz,.487,.396,.43,ivory,.112)
    box(0,-.168,.39+dz,.382,.123,.252,c,.048)
    box(0,-.234,.406+dz,.22,.032,.112,ink,.025)
    box(0,-.259,.406+dz,.125,.016,.033,glow(c),0)
    z=.787+dz-(.085 if pose==5 else 0)
    box(0,0,z,.73,.598,.565,c if i in (2,3) else ivory,.18)
    box(0,-.23,z,.699,.244,.413,ink,.118)
    box(0,-.337,z,.566,.071,.269,'142539',.034)
    for s in [-1,1]:
        box(.36*s,0,z,.095,.268,.297,c,.043)
        box(.366*s,-.116,z,.081,.053,.153,glow(c),.023)
        if pose==5:
            for j in [-1,1]:
                o=box(s*.125,-.381,z,.036,.023,.158,glow('FF253E'))
                o.rotation_euler.y=.77*j
        else:
            box(s*.128,-.381,z,.079 if pose!=6 else .141,.037,.164 if pose!=6 else .04,glow('B0F8FF' if i==0 else c),.017)
        if i==2:
            o=box(.289*s,.035,z+.27,.103,.147,.247,c,.047)
            o.rotation_euler.y=.38*s
        if i==4:
            diskx=box(.128*s,-.377,z,.235,.235,.031,steel,.01,24,tilt=pi/2)
            box(.128*s,-.403,z,.19,.19,.034,ink,.008,24,tilt=pi/2)
            box(.128*s,-.426,z,.088,.021,.117,glow('FF3C45' if pose==5 else c))
    if i==0:
        disk(0,0,z+.329,.049,.179,ink)
        disk(0,0,z+.412,.13,.122,glow(c))
        box(0,-.142,z+.257,.30,.166,.063,c)
    if i in [1,3]:
        box(0,0,z+.248,.644,.54,.157,c,.075)
        box(0,-.226,z+.21,.768,.355,.059,c)
    if i==3:
        for w,d in [(.203,.066),(.066,.203)]:
            box(0,0,z+.333,w,d,.02,ink)
    if i==5:
        disk(0,0,z+.277,.39,.082,dark)
        disk(0,0,z+.333,.335,.039,glow(c))
    if pose==4:
        box(.326,-.266,.53,.374,.092,.305,dark,.04,tilt=-.24)
        box(.326,-.323,.549,.294,.036,.207,glow(c),.012,tilt=-.24)
    if pose==3:
        box(0,-.295,.487,.602,.156,.134,ink,.043)
        box(0,-.38,.49,.51,.019,.064,glow(c))

def render(name,width,height,scale):
    camera.data.ortho_scale = scale
    scene.render.resolution_x, scene.render.resolution_y = width,height
    scene.render.resolution_percentage = 100
    scene.render.filepath = str(out/(name+'.webp'))
    bpy.ops.render.render(write_still=True)

def join():
    # Consolidate geometry before export so three.js only needs one mesh per actor.
    bpy.ops.object.select_all(action='DESELECT')
    objects=[o for o in scene.objects if o.type=='MESH' and o.name.startswith(group)]
    for o in objects:
        o.select_set(True)
    active=objects[0]
    active.data=active.data.copy()
    bpy.context.view_layer.objects.active=active
    bpy.ops.object.join()
    active.name=group
    return active

lab()
deck=join()
render('deck',2160,1386,12)
for i,key in enumerate(ids):
    group=key
    base(*world(*places[i]),.22)
    robot(i,0)
    join()
render('model',1200,770,12)
bpy.ops.export_scene.gltf(filepath=str(out/'studio.glb'),export_format='GLB',export_animations=False,export_cameras=False,export_lights=False,export_yup=True)
for o in list(scene.objects):
    if o.type=='MESH':
        bpy.data.objects.remove(o,do_unlink=True)
group='frame'
mesh.cache_clear()
for i in range(6):
    for j in range(7):
        base((i-2.5)*1.48,((3-j)*1.48-.48)/.55)
        robot(i,j)
render('robots',1440,1680,7*1.48)
