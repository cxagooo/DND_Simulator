extends RefCounted
## Slice of the area visible from a doorway, in door-local coordinates.
## Nothing exists outside the observed cells. Rotating won't expose the room.
const K=preload("res://world/kit.gd")
const Models=preload("res://world/pieces.gd")

static func build(root,door):
    var view=door.outlook
    var b=K.new(root)
    var gate=K.pivot(root)
    Models.make(gate,door)
    for i in range(int(view.extent)+1):
        var w=1.53+floori(i*.51)*1.6
        b.box(0,-.105,-i,w,.19,.994,"302422","wood")
        b.box(0,-.133,-i,w+.026,.024,1.003,K.BRASS,"metal")
        if view.stone:
            for j in range(4):
                b.box(((j%2)-.5)*w*.5,-.022,-i+(floori(j/2.)-.5)*.494,w*.5-.01,.042,.489,"545966" if (j+i)%2 else "67616a")
        else:
            for j in range(5):
                b.box(0,-.022,-i+(j-2)*.2,w,.042,.196,["88583c","754930","694532","865236","9c6641"][(i*2+j)%5],"wood")
        for s in [-1,1]:
            b.box(s*(w*.5-.025),.002,-i,.021,.02,.942,K.BRASS,"metal")
            b.cyl(s*(w*.5-.067),.01,-i+.416,.018,.018,.019,K.BRASS,"metal",8)
    # Small brass marks along the centre of the boards denote 5-foot steps.
    for i in range(int(view.extent)):
        for s in [-1,1]:
            b.beam([0,.017,-i-.584],[s*.086,.017,-i-.497],.019,.019,"eec88e","metal")
    b.flush()
    for obj in view.objects:
        var piece=K.pivot(root,Vector3(obj.right,obj.height,-obj.depth),deg_to_rad(obj.yaw))
        piece.scale=Vector3.ONE*float(obj.get("scale",1.))
        Models.make(piece,obj)
