extends SceneTree
## Export a neutral catalogue of primitive transforms. Never load an adventure or a save.
const Kit=preload("res://world/kit.gd")
const House=preload("res://world/house.gd")
const Models=preload("res://world/pieces.gd")
const Person=preload("res://world/figures.gd")
var output={}

func vec(p):
    return [p.x,p.y,p.z]

func matrix(t):
    return vec(t.basis.x)+vec(t.basis.y)+vec(t.basis.z)+vec(t.origin)

func capture(node,groups):
    var blocks=node.get_meta("blocks",[])
    for key in groups:
        var rows=[]
        for pair in groups[key]:
            rows.append(matrix(pair[0])+[pair[1].to_html()])
        blocks.append([key.get_slice("|",0),key.get_slice("|",1),rows])
    if blocks:
        node.set_meta("blocks",blocks)

func encode(node):
    var row={}
    if node.transform!=Transform3D.IDENTITY:
        row.t=matrix(node.transform)
    if node.name in ["LeafL","LeafR","Lid"]:
        row.hinge=str(node.name)
    if node.has_meta("blocks"):
        row.b=node.get_meta("blocks")
    if node is OmniLight3D:
        row.light=[node.light_color.to_html(false),node.light_energy,node.omni_range]
    for child in node.get_children():
        if not row.has("c"):
            row.c=[]
        row.c.append(encode(child))
    return row

func _initialize():
    var args=OS.get_cmdline_user_args()
    var catalog=JSON.parse_string(FileAccess.get_file_as_string(args[0]))
    Kit.geometry_sink=capture
    for key in catalog:
        var spec=catalog[key]
        var base=Node3D.new()
        var b=Kit.new(base)
        if spec.get("tile",false):
            var h=House.new()
            h.style=spec.tile
            h.rng.seed=1178
            match h.style:
                "stone": h.masonry(b,0)
                "terrace": h.railing(b,0)
                "attic": h.rafters(b,0,0)
                _: h.panel(b,0,0)
        elif spec.get("token",false):
            Person.token(b,spec)
        elif spec.model in Models.PEOPLE and spec.get("skin")!="ivory":
            Person.build(b,spec)
        else:
            Models.make(base,spec,spec.get("close",false))
        b.flush()
        output[key]=encode(base)
        base.free()
    Kit.geometry_sink=Callable()
    var file=FileAccess.open(args[1],FileAccess.WRITE)
    file.store_string(JSON.stringify(output))
    file.close()
    print("Art · ",output.size()," sets of miniature and wall components")
    quit()
