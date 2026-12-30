extends Node
const Connection=preload("res://scripts/connection.gd")
const Tabletop=preload("res://world/tabletop.gd")
const Player=preload("res://ui/player.gd")

var world
var client
var ui
func _ready():
    var address=OS.get_environment("VESPER_URL")
    if not address:
        address="http://127.0.0.1:8274"
    var seats=[]
    if OS.has_environment("VESPER_SEATS"):
        seats=JSON.parse_string(OS.get_environment("VESPER_SEATS"))
    world=Tabletop.new()
    add_child(world)
    client=Connection.new()
    add_child(client)
    var layer=CanvasLayer.new()
    add_child(layer)
    ui=Player.new()
    layer.add_child(ui)
    ui.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    ui.setup(world,client,seats)
    ui.start(address,OS.get_environment("VESPER_NAME"),int(OS.get_environment("VESPER_ROLE")))
