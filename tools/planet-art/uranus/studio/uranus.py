"""Produce the self-contained Uranus studio. CLI instructions in README.md."""
from pathlib import Path
import sys
import json
import math
import hashlib
import os
from math import pi, radians, tan, cos, sin
import bpy as B
import numpy as np
from mathutils import Vector, Matrix

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from native import Graph, UNIT, RE, RP, Y, BLUE, TEAL, HONEY, WINE, bodies, object_in

ROOT = HERE.parents[3]
BAKE = Path(os.environ["URANUS_BAKE"]).resolve()
OUT = Path(os.environ.get("URANUS_STUDIO_OUT", BAKE / "studio")).resolve()
OUT.mkdir(exist_ok=True, parents=True)
manifest = json.loads((HERE / "views.json").read_text())
stations = manifest["preview"]
master = BAKE / "master.f32"
profile = ROOT / manifest["profile"]
assert hashlib.sha256(profile.read_bytes()).hexdigest() == manifest["profileSha256"]
ORDER = "north north150 brow cloud164 cloud188 limb dusk south epoch thread thread-crop system polar equator west south150 system150 bare bare-crop plane-bare".split()
ORDER += [p["key"] for p in manifest["crossing"] if p["key"] not in ORDER]
STEM = "Uranus-C22b"


def packed(label, data):
    """Lossless float32 data, native bottom-up order. Alpha is a separate quantity."""
    h, w, _ = data.shape
    im = B.data.images.new(label, w, h, alpha=True, float_buffer=True)
    im.colorspace_settings.name = "Non-Color"
    im.alpha_mode = "CHANNEL_PACKED"
    im.use_half_precision = False
    im.pixels.foreach_set(np.ascontiguousarray(data, dtype=np.float32).ravel())
    im.update()
    im.pack()
    return im


def active_field():
    return np.memmap(master, "float32", "r", shape=(2048, 4096, 4))


def globe(ob, sun):
    g = Graph(ob, sun, "01   •   Polar haze and discrete clouds")
    m, add, sub, mul, div, pw = g.m, g.add, g.sub, g.mul, g.div, g.power
    plus, scale, vec, dot, split = g.plus, g.scale, g.vec, g.dot, g.split
    # In this native shader the geometric hit is in the common IAU frame.
    norm = vec("NORMALIZE", vec("MULTIPLY", g.P, (1., 1., (RE/RP)**2)), name="Oblate normal")
    normal_obj = g.node("VectorTransform", "Local geographic normal")
    normal_obj.vector_type = "NORMAL"
    normal_obj.convert_from, normal_obj.convert_to = "WORLD", "OBJECT"
    g.wire(normal_obj, 0, norm)
    x, y, z = split(normal_obj.outputs[0], "Local axes")
    u = add(.5, mul(1 / (2*pi), m("ARCTAN2", y, x)), "East from +X")
    lat = mul(180/pi, m("ARCSINE", z), "Graphic latitude   •   degrees")
    v = m("MINIMUM", 1-.5/2048, m("MAXIMUM", .5/2048, add(.5, div(lat, 180))), "Last valid row")
    uv = g.xyz((u, v, 0.), "Body coordinates")
    eye = g.node("CameraData", "Finite viewing distance")
    toward = vec("NORMALIZE", plus(g.P, scale(g.V, div(eye.outputs["View Distance"], UNIT))), name="Center to camera")
    tr = g.smooth(.005, .20, sub(1, dot(toward, g.L)), "Phase response")
    mu = g.pos(dot(g.V, norm), "View cosine")
    d = dot(g.L, norm, "Solar cosine")

    g.block("02    Rotation B    /    packed atmospheric fields", TEAL)
    weather = packed("10 Nov 2022 B   •   Δφ, fine structure, clouds, hood", active_field()[::-1])
    rgb, cap = g.image(weather, uv)
    warp, detail, cloud = split(rgb, "Displacement • detail • two clouds")
    lat = add(lat, mul(g.val("Contour displacement", 1.), warp), "Warped latitude")
    detail = mul(g.val("C22b contrast", 1.), detail)
    cloud = mul(g.val("Cloud strength", 1.), cloud)
    cap = mul(g.val("Northern haze", 1.), cap)
    def bell(center, width):
        return g.ext(mul(.5, pw(div(sub(lat, center), width), 2)), f"{center:g}°  /  width {width:g}°")

    g.block("03    Color    /    polar haze, collar and winter extension", BLUE)
    base = plus((.618,.874,1.), scale((.159,.071,-.009), cap), "Background + hood")
    base = plus(base, scale((.014,.008,.001), bell(30.8,3.8)))
    base = plus(base, scale((-.013,-.006,-.002), bell(36.8,2.0)))
    base = plus(base, scale((.018,.016,.013), mul(g.val("Collar strength",1.),bell(47.8,1.15))))
    winter = g.smooth(20.,67.,mul(-1,lat),"Southern wash")
    base = plus(base, scale((.036,.018,-.002),mul(winter,g.val("Southern haze",1.))))
    gray = dot(base, Y, "Linear luminance")
    base = g.blend(g.xyz([gray]*3), base, add(1.,mul(.145,tr)), "Shared ice-giant chroma")
    base = plus(base, scale((.049,.024,.005),mul(tr,sub(cap,.54))),"Haze in oblique light")
    oblique = add(mul(.019,bell(48,2.9)),mul(-.022,bell(37,2.4)))
    oblique = add(oblique,add(mul(.009,bell(29,2.1)),mul(-.008,bell(16,4.))))
    detail = add(detail,mul(tr,oblique),"Phase-conditioned contrast")

    g.block("04    Slant paths    /    colored attenuation", TEAL)
    day = add(g.pos(d),mul(.010,pw(g.pos(sub(1.,div(m("ABSOLUTE",d),.04))),2)), "Soft horizon")
    def column(a):
        return m("INVERSE_SQRT",add(.0025,mul(.9975,mul(a,a))))
    depth = sub(add(column(mu),column(day)),2.,"Excess path")
    keep = g.ext(mul(g.val("Extinction",.045,.2),depth),"Transmission")
    tex = plus(scale(base,add(1.,mul(detail,keep))),scale((.117,.060,.024),mul(cloud,keep)),"Cloud signal")
    haze = g.blend(tex,(.61,.823,.938),mul(.56,sub(1.,keep)),"Haze source")

    g.block("05    Reflected light    /    regularized Minnaert response", HONEY)
    view = m("MAXIMUM",mu,.12)
    inc = g.xyz([mul(pw(day,k),pw(view,mul((k-1.),sub(1.,mul(tr,.94))))) for k in (.755,.801,.839)],"Spectral incidence")
    limb = sub(1.,mul(g.val("Edge attenuation",.73,1.),g.ext(pw(div(mu,add(.142,mul(.11,tr))),1.6))),"Grazing path")
    out = scale(vec("MULTIPLY",haze,inc),mul(sub(.927,mul(.088,tr)),limb))
    out = plus(out,scale((.0002,.00052,.00078),g.smooth(-.1,0.,d,"Twilight")))

    g.block("06    Camera    /    nominal curve inversion before ring transit", WINE)
    h = vec("MAXIMUM",vec("SUBTRACT",out,.82),0.)
    t = plus(vec("MINIMUM",out,.82),vec("DIVIDE",scale(h,.098),plus(h,.098)),"Soft shoulder")
    a = plus(2.51,scale(t,-2.43))
    b = plus(.03,scale(t,-.59))
    root = g.xyz([m("SQRT",w) for w in split(plus(vec("MULTIPLY",b,b),scale(vec("MULTIPLY",a,t),.56)))],"Quadratic root")
    x = vec("DIVIDE",vec("SUBTRACT",root,b),scale(a,3.),"Outgoing light at standard intensity")
    g.finish(g.shader("Emission",scale(x,g.val("Incident flux",1.,3.)),"C22b incident response"))
    g.ma.diffuse_color = (.46,.72,.82,1.)


def make_atlas():
    source = B.data.images.load(str(profile))
    source.colorspace_settings.name = "Non-Color"
    source.use_fake_user = True
    source.pack()
    pixels = np.empty(4096*4, np.float32)
    source.pixels.foreach_get(pixels)
    strip = pixels[1::4]
    assert np.count_nonzero(strip) == 48
    # Fraction blocked over each radial bin. Rows become successively coarser.
    data = np.zeros((13,4096,4),np.float32)
    for level in range(13):
        row = strip.reshape(-1,1<<level).mean(axis=1)
        data[level,:len(row),0:3] = row[:,None]
        data[level,:,3] = 1.
    return packed("Six to Epsilon   •   radial levels 0–12",data)


def rings(ob, sun):
    g = Graph(ob,sun,"02   •   Six to Epsilon")
    add, sub, mul, div, pw, m = g.add, g.sub, g.mul, g.div, g.power, g.m
    vec, dot, scale = g.vec, g.dot, g.scale
    radius = mul(RE,vec("LENGTH",g.P),"Radial hit in km")
    t = div(sub(radius,41500.),10000.)
    r_hat = vec("NORMALIZE",g.P,name="Outward in plane")
    v_z = dot(g.V,(0,0,1))
    # Analytic derivative of plane intersection in camera space. The angular
    # coordinate plays no role in filtering the one-dimensional opacity field.
    slope = vec("SUBTRACT",r_hat,scale((0,0,1),div(dot(r_hat,g.V),v_z)))
    camera = g.node("VectorTransform","Radial footprint on screen")
    camera.vector_type = "VECTOR"
    camera.convert_from, camera.convert_to = "WORLD","CAMERA"
    g.wire(camera,0,slope)
    dx,dy,_ = g.split(camera.outputs[0])
    scale_px = g.node("Value","Focal pixels   •   keyed")
    z = g.node("CameraData","Depth").outputs["View Z Depth"]
    footprint = div(mul((RE/UNIT)*(4096/10000),m("ABSOLUTE",z)),scale_px.outputs[0])
    size = mul(footprint,m("MAXIMUM",m("ABSOLUTE",dx),m("ABSOLUTE",dy)))
    level = m("MINIMUM",12.,m("LOGARITHM",m("MAXIMUM",size,1.),2.),"Radial level")
    g.block("02    Coverage    /    linear radial mip chain", BLUE)
    atlas = make_atlas()
    def sample(i):
        n = pw(2.,sub(12.,i))
        x = div(m("MINIMUM",sub(n,.5),m("MAXIMUM",.5,mul(t,n))),4096.)
        uv = g.xyz([x,div(add(i,.5),13.),0],"Atlas address")
        return g.split(g.image(atlas,uv)[0])[1]
    a = g.mix(sample(m("FLOOR",level)),sample(m("CEIL",level)),m("FRACT",level),"Trilinear coverage")
    alpha = m("MINIMUM",1.,mul(a,g.val("Coverage",1.)))
    g.block("03    Two faces    /    nominal diffuse, GGX and sky fill", TEAL)
    n = scale((0.,0.,1.),m("SIGN",v_z))
    nv,nl = m("ABSOLUTE",v_z), g.pos(dot(n,g.L))
    h = vec("NORMALIZE",g.plus(g.L,g.V))
    nh, vh = g.pos(dot(n,h)), g.pos(dot(g.V,h))
    # Untextured roughness 0.95, dielectric 0.04. GGX and correlated Smith.
    a2 = .95**4
    fresnel = add(.04,mul(.96,pw(2.,mul(add(mul(-5.55473,vh),-6.98316),vh))))
    D = div(a2/pi,pw(add(1.,mul(a2-1.,pw(nh,2))),2))
    denom = lambda x: m("SQRT",add(a2,mul(1.-a2,pw(x,2))))
    visibility = div(.5,add(mul(nl,denom(nv)),mul(nv,denom(nl))))
    specular = mul(mul(2.1,nl),mul(fresnel,mul(D,visibility)))
    diffuse = div(add(.45,mul(2.1,nl)),pi)
    tint = tuple(((code/255+.055)/1.055)**2.4 for code in (107,114,128))
    light = g.plus(scale(tint,diffuse),g.xyz([specular]*3))
    radiance = g.shader("Emission",scale(light,mul(alpha,g.val("Ring flux",1.,3.))),"Returned light")
    trans = g.shader("BsdfTransparent",sub(1.,alpha),"Transmitted ray")
    g.finish(g.sum(radiance,trans,"Ring transfer"))
    g.ma.diffuse_color = (.147,.168,.216,.3)
    return scale_px.outputs[0]


def display(sc):
    """Nominal viewer transform in Blender's native compositor, over black."""
    tree=B.data.node_groups.new("03   •   Sol camera and black surround","CompositorNodeTree")
    tree.interface.new_socket(name="Image",in_out="OUTPUT",socket_type="NodeSocketColor")
    sc.compositor_effects.new("Sol   •   standard 1.5 exposure").node_group=tree
    def node(kind,title,x,y=0):
        n=tree.nodes.new(kind)
        n.location=x*270,y*310
        n.name=n.label=title
        n.width=220
        return n
    def wire(sock,value):
        if isinstance(value,B.types.NodeSocket):
            tree.links.new(value,sock)
        else:
            sock.default_value=(value,)*3
    def vec(op,x,y,i,j,name):
        n=node("ShaderNodeVectorMath",name,i,j)
        n.operation=op
        wire(n.inputs[0],x)
        wire(n.inputs[1],y)
        return n.outputs[0]
    src=node("CompositorNodeRLayers","Linear foreground",0)
    x=vec("MULTIPLY",src.outputs["Image"],1.5,1,0,"Nominal exposure")
    a=vec("MULTIPLY",x,2.51,2,0,"2.51x")
    b=vec("ADD",a,.03,3,0,"2.51x + 0.03")
    num=vec("MULTIPLY",x,b,4,0,"Numerator")
    c=vec("MULTIPLY",x,2.43,2,-1,"2.43x")
    e=vec("ADD",c,.59,3,-1,"2.43x + 0.59")
    den=vec("ADD",vec("MULTIPLY",x,e,4,-1,"Denominator"),.14,5,-1,"Black shoulder")
    linear=vec("DIVIDE",num,den,6,0,"Narkowicz")
    encode=node("CompositorNodeConvertColorSpace","Display sRGB",7)
    encode.from_color_space,encode.to_color_space="Linear Rec.709","sRGB"
    tree.links.new(linear,encode.inputs[0])
    blend=vec("MULTIPLY",encode.outputs[0],src.outputs["Alpha"],8,0,"Sol foreground opacity")
    decode=node("CompositorNodeConvertColorSpace","Standard view input",9)
    decode.from_color_space,decode.to_color_space="sRGB","Linear Rec.709"
    tree.links.new(blend,decode.inputs[0])
    tree.links.new(decode.outputs[0],node("NodeGroupOutput","Black surround",10).inputs[0])


def frame():
    B.ops.wm.read_factory_settings(use_empty=True)
    sc=B.context.scene
    sc.name="Uranus   /   C22b   /   northern spring"
    sc.render.engine="CYCLES"
    c=sc.cycles
    c.device="CPU"
    c.samples=4
    c.preview_samples=4
    c.use_preview_denoising=False
    c.use_animated_seed=c.use_adaptive_sampling=c.use_denoising=False
    c.max_bounces=c.diffuse_bounces=c.glossy_bounces=0
    c.transparent_max_bounces=c.min_transparent_bounces=4
    c.pixel_filter_type="BOX"
    r=sc.render
    r.use_persistent_data=True
    r.threads_mode="FIXED"
    r.threads=8
    r.film_transparent=True
    r.compositor_precision="FULL"
    r.resolution_percentage=100
    r.image_settings.file_format="PNG"
    r.image_settings.color_depth="16"
    r.image_settings.color_mode="RGB"
    r.dither_intensity=0.
    sc.view_settings.view_transform="Standard"
    sc.view_settings.look="None"
    sc.view_settings.exposure=0.
    sc.world=B.data.worlds.new("Black")
    sc.world.color=(0,0,0)
    sc.world.node_tree.nodes.get("Background").inputs[0].default_value=(0,0,0,1)
    sc.unit_settings.system="METRIC"
    sc.unit_settings.scale_length=RE*1000/UNIT
    r.fps=1
    sc.frame_start,sc.frame_end=1,len(ORDER)
    r.filepath="//proof.png"
    sc["Weather"]="2022-11-10 • OPAL rotation B • fixed IAU_URANUS"
    sc["Figure (km)"]=[RE,RE,RP]
    sc["Field SHA256"]=hashlib.sha256(master.read_bytes()).hexdigest()
    sc["Ring SHA256"]=manifest["profileSha256"]
    display(sc)
    return sc


def build():
    sc=frame()
    ob,ring=bodies(sc,768)
    rig=B.data.collections.new("II    C22b   /   Sun direction and cameras")
    sc.collection.children.link(rig)
    sun=object_in(rig,"Sun   /   move to relight",None)
    sun.empty_display_type="SPHERE"
    sun.empty_display_size=1.
    globe(ob,sun)
    scale_px=rings(ring,sun)
    for i,key in enumerate(ORDER,1):
        s=stations[key]
        a=s["settings"]
        w,h=s["width"],s["height"]
        cam=B.data.cameras.new(f"{i:02d}  {key}  •  {w} × {h}")
        lens=object_in(rig,cam.name,cam)
        lens.location=Vector(s["position"])*(UNIT/s["radius"])
        back=lens.location.normalized()
        east=Vector((0.,0.,1.)).cross(back).normalized()
        north=back.cross(east)
        roll=radians(a["roll"])
        right=east*cos(roll)-north*sin(roll)
        top=east*sin(roll)+north*cos(roll)
        lens.rotation_mode="QUATERNION"
        lens.rotation_quaternion=Matrix([right,top,back]).transposed().to_quaternion()
        focal=.5*h/tan(.5*radians(a["fov"]))
        cam.sensor_fit="HORIZONTAL"
        cam.sensor_width=36.
        cam.lens=36*focal/w
        cam.shift_x=a["offsetX"]/w
        cam.shift_y=-a["offsetY"]/w
        cam.clip_start=max(.1,lens.location.length-3*UNIT)
        cam.clip_end=lens.location.length+3*UNIT
        cam.display_size=.25
        lens["Output pixels"]=[w,h]
        lens["Sun vector"]=s["light"]
        lens["Focal pixels"]=focal
        lens["Phase degrees"]=s["measuredPhase"]
        card=sc.timeline_markers.new(key,frame=i)
        card.camera=lens
        sun.location=Vector(s["light"])*50.
        sun.keyframe_insert("location",frame=i)
        scale_px.default_value=focal
        scale_px.keyframe_insert("default_value",frame=i)
        ring.hide_render=ring.hide_viewport=a["layer"]=="clear"
        ring.keyframe_insert("hide_render",frame=i)
        ring.keyframe_insert("hide_viewport",frame=i)
    sc.frame_set(1)
    sc.camera=sc.timeline_markers["north"].camera
    sc.render.resolution_x,sc.render.resolution_y=sc.camera["Output pixels"]
    for area in B.context.screen.areas:
        if area.type=="VIEW_3D":
            v=area.spaces.active
            v.overlay.show_overlays=False
            v.clip_end=5000.
            v.region_3d.view_perspective="CAMERA"
    B.data.texts.new("00   •   Read me first").write((HERE/"START.md").read_text())
    B.data.texts.new("Cameras.json").write(json.dumps({k:stations[k] for k in ORDER},indent=2))
    for f in ["native.py","uranus.py"]:
        B.data.texts.new(f).write((HERE/f).read_text())
    B.context.preferences.filepaths.save_version=0
    B.ops.wm.save_as_mainfile(filepath=str(OUT/(STEM+".blend")),compress=True)


def audit(sc,dest):
    """Verify decoded packed weather, mesh, Sun, camera, sheet and hidden states."""
    src=next(im for im in B.data.images if im.name.startswith("10 Nov"))
    decoded=np.empty(2048*4096*4,dtype=np.float32)
    src.pixels.foreach_get(decoded)
    fresh=decoded.reshape((2048,4096,4))[::-1]
    assert np.array_equal(fresh,active_field()),np.abs(fresh-active_field()).max()
    data={"blender":B.app.version_string,"fieldSHA256":hashlib.sha256(fresh.tobytes()).hexdigest(),
          "profileSHA256":hashlib.sha256(B.data.images[profile.name].packed_file.data).hexdigest(),
          "nodes":{g.name:len(g.nodes) for g in B.data.node_groups},
          "packed":[x.name for x in B.data.images if x.packed_file]}
    assert data["profileSHA256"]==manifest["profileSha256"]
    globe,ring=[next(o for o in sc.objects if o.name.startswith(n)) for n in ("Uranus","Rings")]
    def points(ob):
        xyz=np.empty(len(ob.data.vertices)*3,dtype=np.float32)
        ob.data.vertices.foreach_get("co",xyz)
        return xyz.reshape(-1,3).astype(float)*RE/UNIT
    xyz=points(globe)
    r=points(ring)
    err=np.max(np.abs(np.linalg.norm(xyz/[RE,RE,RP],axis=1)-1))*RE
    assert err<.005
    data["maxVertexErrorM"]=float(err*1000)
    assert np.max(np.abs(r[:,2]))==0
    radii=np.linalg.norm(r,axis=1)
    assert np.max(np.abs(radii-np.where(radii>46000.,51500.,41500.)))<.005
    data["ringRadiiKm"]=[float(radii.min()),float(radii.max())]
    data["frames"]={}
    sun=next(o for o in sc.objects if o.name.startswith("Sun"))
    for key in ORDER:
        marker=sc.timeline_markers[key]
        sc.frame_set(marker.frame)
        row=stations[key]
        settings=row["settings"]
        assert ring.hide_render==(settings["layer"]=="clear")
        assert sc.camera==marker.camera
        assert (sun.location.normalized()-Vector(row["light"])).length<2e-6
        assert abs(sc.camera.location.length/UNIT-settings["distance"])<5e-5
        c=sc.camera
        phase=math.degrees(c.location.angle(sun.location))
        assert abs(phase-row["measuredPhase"])<.01,phase
        data["frames"][key]={"phase":phase,"showRings":not ring.hide_render}
    (dest/"audit.json").write_text(json.dumps(data,indent=2)+"\n")
    print("STUDIO AUDIT PASS",data["fieldSHA256"],len(data["frames"]),flush=True)


def shoot(keys):
    sc=B.context.scene
    audit(sc, OUT)
    for key in keys:
        mark=sc.timeline_markers[key]
        sc.frame_set(mark.frame)
        sc.camera=mark.camera
        sc.render.resolution_x,sc.render.resolution_y=sc.camera["Output pixels"]
        dst=OUT/"frames"/(key+".png")
        dst.parent.mkdir(exist_ok=True,parents=True)
        sc.render.filepath=str(dst)
        B.ops.render.render(write_still=True)
        print("STUDIO RENDER",key,flush=True)


if __name__=="__main__":
    mode,*keys=sys.argv[sys.argv.index("--")+1:]
    if mode=="build":
        build()
    elif mode!="reopen":
        raise ValueError(mode)
    shoot(keys)
