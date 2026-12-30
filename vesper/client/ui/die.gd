extends Control
## Orthographic projections of polyhedra. The server has already rolled each
## value. This control only animates its arrival, including the discarded d20.
const T=preload("res://ui/theme.gd")
static var solids={}
var number=""
var sides=20
var elapsed=0.
var radius=41.
var phase=0.
var kept=true
var reported=false
var faces=[]
var landing=Basis.IDENTITY

static func vertices(n):
    var out=[]
    var phi=(1.+sqrt(5.))*.5
    match n:
        4,6:
            for x in [-1.,1.]:
                for y in [-1.,1.]:
                    for z in [-1.,1.]:
                        if n==6 or x*y*z>0:
                            out.append(Vector3(x,y,z).normalized())
        8:
            for v in [Vector3.UP,Vector3.RIGHT,Vector3.BACK]:
                out.append(v)
                out.append(-v)
        10:
            # Staggered pentagons around the long axis of a trapezohedron.
            var tip=1.29
            var h=tip*(1.-cos(PI/5.))/(1.+cos(PI/5.))
            out=[Vector3.UP,Vector3.DOWN]
            for i in range(10):
                var a=i*PI/5.
                out.append(Vector3(cos(a),h if i%2==0 else -h,sin(a))/tip)
        12,20:
            if n==12:
                out=vertices(6)
            for s in [-1.,1.]:
                for t in [-1.,1.]:
                    var a=s/phi if n==12 else s
                    var b=t*phi
                    for v in [Vector3(0,a,b),Vector3(a,b,0),Vector3(b,0,a)]:
                        out.append(v.normalized())
    return out

static func shape(n):
    if solids.has(n):
        return solids[n]
    # A face is a supporting plane. Group co-planar triples, then sort the
    # vertices around their centroid to preserve the d12's pentagonal facets.
    var points=vertices(n)
    var drawn={}
    var mesh=[]
    for i in points.size():
        var p=points[i]
        for j in range(i+1,points.size()):
            for k in range(j+1,points.size()):
                var normal=(points[j]-p).cross(points[k]-p).normalized()
                if normal.dot(p)<0:
                    normal=-normal
                if normal.dot(p)<.001:
                    continue
                var edge=[]
                var mask=0
                var centre=Vector3.ZERO
                for l in points.size():
                    var height=normal.dot(points[l]-p)
                    if height>.0002:
                        mask=0
                        break
                    if absf(height)<.0002:
                        mask|=1<<l
                        edge.append(points[l])
                        centre+=points[l]
                if mask and not drawn.has(mask):
                    drawn[mask]=true
                    centre/=edge.size()
                    var u=(p-centre).normalized()
                    var v=normal.cross(u)
                    edge.sort_custom(func(a,b): return atan2(v.dot(a-centre),u.dot(a-centre))<atan2(v.dot(b-centre),u.dot(b-centre)))
                    mesh.append([normal,edge])
    solids[n]=mesh
    return mesh

func _ready():
    mouse_filter=Control.MOUSE_FILTER_IGNORE
    faces=shape(sides)
    if faces:
        var face=faces[(maxi(1,int(number))-1)%faces.size()]
        landing=Basis(Quaternion(face[0],Vector3.BACK))
        landing=Basis.from_euler(Vector3(.184,.238,.06+phase*.2))*landing
    if reported:
        elapsed=1.
        set_process(false)

func _process(dt):
    elapsed+=dt
    queue_redraw()
    if elapsed>.98:
        set_process(false)

func _draw():
    var t=clampf((elapsed-phase*.055)/.71,0.,1.)
    var a=pow(1.-t,2.4)*10.
    var center=size*.5-Vector2(0,absf(sin(t*TAU*1.5))*22.*(1.-t))
    var rot=Basis.from_euler(Vector3(a,-a*(.85+phase*.04),a*.27))*landing
    var stroke=Color(T.GOLD if kept else T.QUIET)
    var low=Color("102026")
    var high=Color("946139" if kept else "4f5255")
    var light=Vector3(-.56,-.75,.55).normalized()
    if not faces:
        # Non-standard dice use a numbered token.
        draw_circle(center,radius*.88,low,true,-1.,true)
        draw_arc(center,radius*.88,0,TAU,48,stroke,1.54,true)
    for face in faces:
        var normal=rot*face[0]
        if normal.z<.001:
            continue
        var pts=PackedVector2Array()
        for p in face[1]:
            var v=rot*p
            pts.append(center+Vector2(v.x,v.y)*radius)
        draw_colored_polygon(pts,low.lerp(high,.145+maxf(0.,normal.dot(light))*.77))
        pts.append(pts[0])
        draw_polyline(pts,stroke,1.65,true)
    if t>.435:
        var fs=27 if number.length()<3 else 20
        draw_circle(center,19.,Color("111a1df7"),true,-1.,true)
        draw_string(T.latin(),center+Vector2(-31,fs*.33),number,HORIZONTAL_ALIGNMENT_CENTER,62,fs,Color(T.STRAW if kept else T.MUTED))
