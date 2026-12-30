extends SceneTree

func _initialize():
    var found=0
    for dir in ["scripts","ui","world"]:
        for filename in DirAccess.get_files_at("res://"+dir):
            if not filename.ends_with(".gd"):
                continue
            var scr=load("res://"+dir+"/"+filename)
            if scr==null or not scr.can_instantiate():
                quit(1)
                return
            found+=1
    var die=load("res://ui/die.gd")
    for n in [4,6,8,10,12,20]:
        var solid=die.shape(n)
        if solid.size()!=n:
            push_error("Die %d has %d faces"%[n,solid.size()])
            quit(1)
            return
    print("Godot · ",found," scripts parsed, all six polyhedra verified")
    quit()
