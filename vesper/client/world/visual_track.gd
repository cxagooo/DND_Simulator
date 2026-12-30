extends Node3D
## Data-only visual tracks. Match the poses, angular units and timing in miniatures.js.
var frames=[]
var period=2.0
var phase=0.0

func configure(track):
    period=float(track.get("period",2))
    phase=float(track.get("phase",0))
    for f in track.get("poses",[{}]):
        var a=f.get("at",[0,0,0])
        var r=f.get("rotate",[0,0,0])
        frames.append([Vector3(a[0],a[1],a[2]),Vector3(r[0],r[1],r[2])*PI/180.,float(f.get("scale",1))])
    # Unclosed paths return to the first pose. Preserve intentional 360° spins.
    if frames.size()>1:
        var first=frames.front()
        var last=frames.back()
        var end_angles=first[1]+((last[1]-first[1])/TAU).round()*TAU
        if not (last[0].is_equal_approx(first[0]) and last[1].is_equal_approx(end_angles) and is_equal_approx(last[2],first[2])):
            frames.append([first[0],end_angles,first[2]])
    sample(0.0)
    set_process(frames.size()>1)

func sample(seconds):
    var u=fposmod(seconds/period+phase,1.)*(frames.size()-1)
    var index=floori(u)
    var a=frames[index]
    var b=frames[mini(index+1,frames.size()-1)]
    var mix=u-index
    position=a[0].lerp(b[0],mix)
    rotation=a[1].lerp(b[1],mix)
    scale=Vector3.ONE*lerpf(a[2],b[2],mix)

func swept_bounds(local:AABB)->AABB:
    var box=transform*local
    for pose in frames:
        var xf=Transform3D(Basis.from_euler(pose[1]).scaled(Vector3.ONE*pose[2]),pose[0])
        box=box.merge(xf*local)
    return box

func _process(_dt):
    if frames.size()>1 and is_visible_in_tree():
        sample(Time.get_ticks_msec()/1000.0)
