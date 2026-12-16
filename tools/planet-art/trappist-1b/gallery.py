"""Generate an offline image review next to the Blender and Orrery captures.

Pass the rebuild output directory as the only argument. Full-size
images are loaded unchanged from disk. Pillow is optional for inline thumbnails.
"""

import argparse
import base64
import json
import struct
from io import BytesIO
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None


# Ordering is intentional. The sequence moves from the globe into the basin,
# around the terminator, over the poles and finally to diagnostic passes.
SHOTS = {
    "matched": (
        "The Drowned Ring",
        "Follow the broken arc of copper highlands above the dark plain. The widest gap opens to the southwest.",
    ),
    "detail": (
        "Basin interior",
        "Look for the boundaries between successive layers of basalt and the older rock surrounded by them.",
    ),
    "breach": (
        "At the breach",
        "The dark plain extends through a gap in an older crater wall. A few isolated peaks mark the edge of the buried terrain.",
    ),
    "approach": (
        "Low approach",
        "A shallow line of sight compresses the distance between ridges and brings the horizon into view.",
    ),
    "limb": (
        "Across the breach",
        "Look along the flow sheets toward the curved horizon and the surviving crater rim.",
    ),
    "oblique": (
        "Southern margin",
        "The flooded plain intersects the older basin walls under a low sun.",
    ),
    "raking": (
        "Raking light",
        "Low-angle illumination across the broken ring and the northern uplands.",
    ),
    "arc": (
        "Northern remnants",
        "Fragments of the rim appear between the dark sheets and the old uplands.",
    ),
    "fracture": (
        "Inside the breach",
        "A close view of the flooded smaller crater and its interrupted western wall.",
    ),
    "vents": (
        "Volcanic rise",
        "An old collapse structure sits just north of a younger impact on the far side.",
    ),
    "rays": ("Southern ejecta", "Pale debris from a young impact crosses older terrain."),
    "crest": (
        "Rim crest",
        "Inspect the transition from the basin wall to the lowlands and the texture of the exposed rock.",
    ),
    "highlands": (
        "Ancient highlands",
        "Look for smaller impacts crossing older rims and for changes in the color of excavated material.",
    ),
    "default": (
        "Orrery preview",
        "The standard preview camera and neutral lighting at a phase angle of 65°.",
    ),
    "full": (
        "Full illumination",
        "With the light behind the camera, the outlines of the rock provinces come largely from differences in reflectance.",
    ),
    "quarter": (
        "Half-lit disk",
        "The star sits 90° from the camera. Compare the small shadows near the day–night boundary with the terrain near the limb.",
    ),
    "grazing": (
        "Grazing light",
        "A phase angle of 105° allows a narrow band of direct light to catch ridges and crater walls.",
    ),
    "reverse": (
        "Reverse light",
        "Illumination from the left reverses the shadows while the observer stays above the same hemisphere.",
    ),
    "east": ("Eastern view", "A quarter turn east of the main camera, looking down the prime meridian."),
    "far": (
        "Opposite hemisphere",
        "Half a rotation from the main camera, the older impact terrain meets a separate system of volcanic lowlands.",
    ),
    "west": ("Western view", "A quarter turn west of the main camera, looking down the 180° meridian."),
    "north": (
        "North pole",
        "The rotation axis points toward the observer. Inspect how the terrain continues across converging meridians.",
    ),
    "south": ("South pole", "A view up the rotation axis from the southern hemisphere."),
    "distant": (
        "At a distance",
        "At this scale, compare the outline of the dark plains with the surviving arc above them.",
    ),
    "seam": (
        "Map boundary",
        "The left and right edges of the surface maps meet at 180° longitude, down the center of this frame.",
    ),
    "seam-detail": (
        "Map boundary up close",
        "Inspect the center of the frame for a break in color, slope or surface texture.",
    ),
    "clay": (
        "Clay study",
        "A single gray material isolates the shape of the displaced terrain under directional light.",
    ),
    "albedo": (
        "Unlit albedo",
        "Base color on the sphere with light, shadows and surface shading removed.",
    ),
    "unlit-normal": (
        "Normal map off",
        "The preview retains the material and lighting while disabling the tangent-space normal map.",
    ),
}


def photograph(folder, relative, key, title, note):
    file = folder / relative
    if not file.is_file():
        return None
    with file.open("rb") as stream:
        header = stream.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n" or len(header) != 24:
        raise ValueError(f"Invalid PNG {file}")
    width, height = struct.unpack(">II", header[16:])
    thumb = relative
    if Image:
        with Image.open(file) as image:
            image.thumbnail((144, 106), Image.Resampling.LANCZOS)
            data = BytesIO()
            image.convert("RGB").save(data, format="JPEG", quality=86)
            thumb = "data:image/jpeg;base64," + base64.b64encode(data.getvalue()).decode("ascii")
    return {
        "key": key,
        "title": title,
        "note": note,
        "src": relative,
        "thumb": thumb,
        "w": width,
        "h": height,
    }


def inventory(folder):
    groups = {}
    for source in ("blender", "orrery"):
        groups[source] = [
            photograph(folder, f"{source}/{key}.png", key, title, note)
            for key, (title, note) in SHOTS.items()
        ]
    groups["concept"] = [
        photograph(
            folder,
            "approved/A3-flooded-basin.png",
            "matched",
            "The Drowned Ring",
            "A3 is an imagined view of TRAPPIST-1 b. The surviving arc of the old basin sits above a sweep of dark lava.",
        ),
        photograph(
            folder,
            "approved/A3-breach-study.png",
            "breach",
            "Breach study",
            "This separate concept explores a smaller flooded crater at its own scale. Its individual features do not line up with the global image.",
        ),
    ]
    return {k: list(filter(None, v)) for k, v in groups.items() if any(v)}


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="dark">
<title>TRAPPIST-1 b · The Drowned Ring</title>
<style>
*{box-sizing:border-box}
:root{--ink:#f5f0ea;--muted:#a39e99;--line:#292625;--copper:#efb888;--black:#000;--gutter:clamp(24px,3vw,60px);
 font:15px/1.5 -apple-system,BlinkMacSystemFont,"Helvetica Neue",Arial,sans-serif;color:var(--ink);background:var(--black)}
body{margin:0;height:100vh;height:100dvh;display:grid;grid-template-rows:auto minmax(0,1fr)}
button,a{font:inherit;color:inherit;cursor:pointer;-webkit-tap-highlight-color:transparent}
button{border:0;background:none;padding:0}
a{text-decoration:none}
button:focus-visible,a:focus-visible,[tabindex]:focus-visible{outline:2px solid var(--copper);outline-offset:-2px}
[hidden]{display:none!important}
svg{fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round;vertical-align:middle;flex:none}
header,.brand,nav,.sources,.toolbar,.row,.sequence,.tools,.credits{display:flex;align-items:center}
header{padding:0 var(--gutter);justify-content:space-between;border-bottom:1px solid var(--line)}
.brand{gap:14px;font-size:13px;white-space:nowrap;letter-spacing:.07em}
.brand strong{letter-spacing:.22em;font-size:12px;font-weight:600}
.brand svg{color:var(--copper)}
.brand span{color:#c8c3bd;border-left:1px solid #45413d;padding-left:17px}
nav{gap:clamp(25px,3vw,60px)}
nav button{font-size:14px;font-weight:450;height:74px;color:var(--muted);letter-spacing:.005em;position:relative}
nav button[aria-selected=true]{color:var(--ink)}
nav button[aria-selected=true]:after{content:"";position:absolute;inset:auto 0 -1px;height:2px;background:var(--copper)}
main{display:grid;grid-template-columns:minmax(0,1fr) clamp(324px,27vw,430px);min-height:0}
#viewer{position:relative;min-width:0;min-height:0;display:grid;grid-template-rows:auto minmax(0,1fr) auto}
.sources,.toolbar{justify-content:space-between;gap:8px;min-height:57px;padding:0 var(--gutter)}
.sources a{display:flex;align-items:center;gap:8px;font-size:13px;color:#c6c1bb}
.sources small{font:11px ui-monospace,"SF Mono",Menlo,monospace;color:var(--muted)}
.sources svg{width:14px;height:14px}
#stage{position:relative;overflow:hidden;touch-action:pan-y;user-select:none;-webkit-user-select:none;min-height:0}
#field{position:absolute;isolation:isolate}
#field .frame{position:absolute;inset:0;overflow:hidden}
#field img{display:block;position:absolute;inset:0;width:100%;height:100%;pointer-events:none;object-fit:contain}
#field.pair .frame{width:calc(50% - 4px)}
#field.pair .frame:first-child{left:auto}
#field.pair img{left:var(--px);top:var(--py);width:var(--pw);height:var(--ph)}
#field.split #left{clip-path:inset(0 calc(100% - var(--cut)) 0 0)}
#stage.swipe{cursor:ew-resize;touch-action:none}
#stage.zoom{cursor:grab;touch-action:none}
#stage.moving{cursor:grabbing}
#divider{position:absolute;inset:0 auto 0 var(--cut);width:38px;transform:translateX(-50%);cursor:ew-resize;touch-action:none}
#divider:before{content:"";position:absolute;left:50%;width:1px;inset-block:0;background:#fffaf2a8;box-shadow:0 0 2px #0006}
#grip{position:absolute;top:var(--grip,85%);left:50%;transform:translate(-50%,-50%);width:34px;height:34px;
 border-radius:50%;display:grid;place-items:center;background:#161514eb;color:#fcf6ef;border:1px solid #e8d4bd;box-shadow:0 2px 15px #0007}
#divider:focus-visible{outline:none}
#divider:is(:hover,:focus-visible) #grip{color:#1b1008;background:var(--copper);border-color:var(--copper)}
.toolbar{color:var(--muted);min-height:67px;font-size:13px}
.tools{gap:16px}
.tools button{height:42px;min-width:32px;display:inline-flex;align-items:center;gap:8px}
.tools svg{width:18px;height:18px}
.tools button[aria-pressed=true]{color:var(--copper)}
.tools .rule{height:15px;width:1px;background:#383838}
#hint{font-size:12px;color:#9a9691}
aside{border-left:1px solid var(--line);display:flex;flex-direction:column;min-height:0;min-width:0;background:#090909}
.intro{padding:clamp(20px,4vh,56px) var(--gutter) clamp(14px,3vh,32px)}
.caption,.count{font:11px/1.5 ui-monospace,"SF Mono",Menlo,monospace;letter-spacing:.1em;text-transform:uppercase}
.caption{color:var(--copper)}
h1{font-family:"Iowan Old Style","Palatino Linotype",Georgia,serif;font-weight:400;line-height:1.04;font-size:clamp(32px,3.05vw,50px);letter-spacing:-.035em;margin:16px 0;text-wrap:balance}
p{margin:0;color:#b6b2ae;font-size:14px;line-height:1.55;text-wrap:pretty}
.sequence{padding:0 var(--gutter) 8px;justify-content:space-between;color:#b0a9a3}
.sequence .count{letter-spacing:.07em}
.sequence button{width:36px;height:36px;color:var(--ink);border:1px solid #363433;border-radius:50%;margin-left:6px}
.sequence button svg{width:20px;height:20px}
.rail{position:relative;min-height:0;overflow:auto;padding:0 var(--gutter) 16px;scrollbar-width:thin;scrollbar-color:#52473e transparent}
.row{width:100%;text-align:left;border-top:1px solid var(--line);min-height:70px;position:relative;gap:14px;color:#c3bfb9}
.row:last-child{border-bottom:1px solid var(--line)}
.row[aria-current=true]{color:var(--copper)}
.row[aria-current=true]:after{content:"";position:absolute;right:0;top:calc(50% - 3px);width:6px;height:6px;border-radius:50%;background:var(--copper)}
.tile{position:relative;width:58px;height:52px;flex:none;display:flex;align-items:center;background:black;overflow:hidden}
.tile img{display:block;width:100%;height:100%;object-fit:contain}
.tile img+img{position:absolute;inset:0;clip-path:inset(0 0 0 50%)}
.tile:has(img+img):after{content:"";position:absolute;left:50%;inset-block:4px;width:1px;background:#f6e1cd77}
.row span:last-child{font-size:14px;font-weight:450;line-height:1.35;padding-right:9px}
.credits{margin-top:auto;padding:16px var(--gutter);min-height:66px;font-size:12px;line-height:1.4;color:#948f89;border-top:1px solid var(--line);gap:12px}
.credits .arrows{display:flex;align-items:center;gap:4px}
kbd{padding:2px 6px;background:#141414;border:1px solid #393635;border-radius:4px;font:12px system-ui}
body.focus{grid-template-rows:1fr}
body.focus header,body.focus aside,body.focus #hint{display:none}
body.focus main{display:grid;grid-template-columns:1fr}
body.focus #viewer{display:block;height:100dvh}
body.focus #stage{height:100%}
body.focus .toolbar,body.focus .sources{z-index:2;position:absolute;left:0;right:0;padding:0 20px;pointer-events:none}
body.focus .toolbar{bottom:0;justify-content:flex-end}
body.focus .sources{top:0}
body.focus .tools,body.focus .sources a{pointer-events:auto;padding:2px 10px;background:#000b}
@media(hover:hover){button:hover,a:hover,.row:hover,.sources a:hover{color:var(--copper)}
 .sequence button:hover{border-color:var(--copper)}}
@media(max-height:710px) and (min-width:821px){
 nav button{height:51px}.intro{padding-block:16px}h1{font-size:32px;margin:10px 0}
 .sources,.toolbar{min-height:46px}p{font-size:13px}.credits{display:none}
 .row{min-height:60px}.tile{width:51px;height:46px}
}
@media(max-width:820px),(max-height:480px){
 :root{--gutter:20px}
 body{height:auto;display:block}header{padding-top:14px;flex-wrap:wrap;justify-content:center;gap:2px 38px}
 nav{gap:clamp(14px,5vw,34px)}nav button{height:48px;font-size:13px}
 .brand{font-size:12px}.brand svg{width:27px;height:27px}
 main{display:block}#viewer{grid-template-rows:44px min(99vw,55dvh) 46px}
 .sources,.toolbar{min-height:0}.sources a{font-size:12px;gap:6px}.sources small{display:none}
 .tools{gap:14px}.tools button{gap:6px}.toolbar{justify-content:center}#hint,.credits{display:none}
 aside{border:0;border-top:1px solid var(--line);position:relative;padding-bottom:max(10px,env(safe-area-inset-bottom))}
 .intro{padding-block:21px 14px}.intro h1{font-size:31px;margin:11px 0 8px}.intro p{font-size:13px}
 .sequence{position:absolute;right:0;top:11px;padding-bottom:0;gap:8px}
 .sequence .count{font-size:10px}.sequence button{width:34px;height:34px}
 .rail{display:flex;gap:12px;scroll-snap-type:x proximity;scroll-padding:var(--gutter);padding-bottom:12px}
 .row{width:118px;flex:none;display:block;height:auto;border-top:0;scroll-snap-align:start}
 .row[aria-current=true]:after{bottom:auto;top:0;width:100%;height:2px;border-radius:0}
 .row:last-child{border:0}.tile{width:100%;height:86px}.row span:last-child{font-size:12px;display:block;margin-top:7px;padding:0}
 body.focus .toolbar{justify-content:center}body.focus .sources,body.focus .toolbar{min-height:48px;padding:0 8px}
}
@media(max-width:380px){:root{--gutter:12px}.caption{font-size:10px;letter-spacing:.045em}.sequence .count{display:none}.tools{gap:10px}}
@media(max-height:480px){#viewer{grid-template-rows:40px 74dvh 44px}header{padding-top:0}}
</style>
</head>
<body>
<header>
 <div class="brand">
  <svg width="34" height="34" viewBox="0 0 36 36" aria-hidden="true">
   <circle cx="18" cy="18" r="11.7" stroke-width="1.25"/><ellipse cx="18" cy="18" rx="18" ry="5" stroke-width="1.25" transform="rotate(-35 18 18)"/>
   <circle cx="29" cy="7" r="2.5" fill="currentColor" stroke="black"/>
  </svg>
  <strong>ORRERY</strong><span>TRAPPIST-1 b</span>
 </div>
 <nav role="tablist" aria-label="Image source"></nav>
</header>
<main id="panel" role="tabpanel">
 <section id="viewer" aria-label="Image viewer">
  <div class="sources"></div>
  <div id="stage">
   <div id="field">
    <div class="frame"><img id="right" alt=""></div><div class="frame"><img id="left" alt=""></div>
    <div id="divider" tabindex="0" role="slider" aria-valuemin="0" aria-valuemax="100" aria-label="Comparison divider">
     <div id="grip"><svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="m8 8-4 4 4 4m8-8 4 4-4 4"/></svg></div>
    </div>
   </div>
  </div>
  <div class="toolbar">
   <div id="hint"></div>
   <div class="tools">
    <button id="split" title="Drag across the image"><svg viewBox="0 0 24 24"><path d="M12 2v20M8 5H3v14h5m8 0h5V5h-5"/></svg>Split</button>
    <button id="pair" title="Show images side by side"><svg viewBox="0 0 24 24"><path d="M2 5h8v14H2zM14 5h8v14h-8z"/></svg>Pair</button>
    <span class="rule"></span>
    <button id="zoom" aria-pressed="false">1:1</button>
    <button id="focus" aria-label="Expand viewer" title="Expand viewer (F)" aria-pressed="false"><svg viewBox="0 0 24 24"><path d="M4 10V4h6m4 0h6v6m0 4v6h-6m-4 0H4v-6"/></svg></button>
   </div>
  </div>
 </section>
 <aside aria-label="Image index">
  <div class="intro" aria-live="polite" aria-atomic="true">
   <div class="caption"></div><h1></h1><p></p>
  </div>
  <div class="sequence">
   <div class="count"></div>
   <div><button id="prev" aria-label="Previous image" title="Previous (←)"><svg viewBox="0 0 24 24"><path d="m14 6-6 6 6 6"/></svg></button>
   <button id="next" aria-label="Next image" title="Next (→)"><svg viewBox="0 0 24 24"><path d="m10 6 6 6-6 6"/></svg></button></div>
  </div>
  <div class="rail"></div>
  <div class="credits"><span class="arrows"><kbd>←</kbd><kbd>→</kbd></span><span>Browse views</span><kbd>F</kbd><span>Expand</span></div>
 </aside>
</main>
<noscript>Enable JavaScript to use the image viewer.</noscript>
<script>
'use strict'
const library=__LIBRARY__
const names={concept:'Concept A3',blender:'Blender Cycles',orrery:'Orrery · Three.js'}
const sections={compare:'Compare',blender:'Blender',orrery:'Three.js',concept:'Concepts'}
const $=q=>document.querySelector(q)
const tabs=$('nav'),rail=$('.rail'),stage=$('#stage'),field=$('#field'),divider=$('#divider')
const left=$('#left'),right=$('#right'),zoom=$('#zoom'),focusButton=$('#focus')
const selected=(el,value)=>el.setAttribute('aria-pressed',String(value))
const byKey=(source,key)=>library[source]?.find(s=>s.key===key)
const shapeNote='Compare the arc of exposed rock and the edges of the lava plains at the same globe size. The concept and the model differ in local detail.'
const pairs=[
 ['concept','blender','matched','A3 × Blender','Matched view',shapeNote],
 ['blender','orrery','matched','Blender × Three.js','Matched view','Compare the relief near the terminator in Cycles with the brighter night side in the stock Orrery preview.'],
 ['concept','orrery','matched','A3 × Three.js','Matched view',shapeNote],
 ['concept','blender','breach','Breach × Blender','Regional study','The A3 study and the Blender view are at independent scales. Their landmarks do not line up. Compare the shapes of the lava fronts and the gaps in the crater rim.'],
 ['blender','orrery','far','Far side × Three.js','Opposite hemisphere','Compare the isolated highlands and their margins in Cycles and the stock preview, half a turn from the main view.'],
 ['blender','orrery','quarter','Half-lit × Three.js','Quarter phase','At a phase angle of 90°, compare the shadows along the terminator and the contrast between smooth plains and crater walls.'],
 ['blender','orrery','detail','Interior × Three.js','Basin detail','The two cameras share the same central ground scale. Their fields of view differ slightly, so the outer edges can drift apart.']
].filter(([a,b,key])=>byKey(a,key)&&byKey(b,key))
 .map(([a,b,key,label,caption,note])=>({label,a,b,caption,note,left:byKey(a,key),right:byKey(b,key)}))
const collections={}
if(pairs.length)collections.compare=pairs
for(const source in library) if(source in sections) collections[source]=library[source].map(s=>({label:s.title,a:source,left:s}))
let mode,index=0,split=true,cut=50,native=false,expanded=false,panX=0,panY=0,drag=null
const active=()=>collections[mode][index]
const clamp=(n,min,max)=>Math.max(min,Math.min(max,n))
function position(value){
 cut=clamp(value,0,100)
 field.style.setProperty('--cut',cut+'%')
 divider.setAttribute('aria-valuenow',Math.round(cut))
 divider.setAttribute('aria-valuetext',Math.round(cut)+'% of '+names[active().a])
}
function layout(){
 if(!mode)return
 const {left:a,right:b}=active(),paired=b&&!split
 const vw=stage.clientWidth,vh=stage.clientHeight
 const ratio=a.w/a.h,slot=paired?(vw-8)/2:vw
 const h=native?Math.max(a.h,b?.h||0):Math.min(vh,slot/ratio),w=h*ratio
 const maxX=Math.max(0,(w-slot)/2),maxY=Math.max(0,(h-vh)/2)
 panX=clamp(panX,-maxX,maxX)
 panY=clamp(panY,-maxY,maxY)
 const x=(slot-w)/2+panX,y=(vh-h)/2+panY
 if(paired){
  // Keep pans synchronized at native scale, with both centers visible.
  Object.assign(field.style,{width:vw+'px',height:vh+'px',left:'0',top:'0'})
  for(const [key,val] of Object.entries({px:x,py:y,pw:w,ph:h}))field.style.setProperty('--'+key,val+'px')
  return
 }
 Object.assign(field.style,{width:w+'px',height:h+'px',left:x+'px',top:y+'px'})
 field.style.setProperty('--grip',Math.min(.90*h,vh-y-(expanded?76:25))+'px')
 if(native&&b&&split)position(clamp(cut,-x/w*100,(vw-x)/w*100))
}
function tools(){
 const c=active(),comparison=!!c.right
 for(const btn of [$('#split'),$('#pair'),$('.rule')]) btn.hidden=!comparison
 selected($('#split'),split)
 selected($('#pair'),!split)
 selected(zoom,native)
 selected(focusButton,expanded)
 zoom.title=native?'Fit image (Z)':comparison?'Show larger source at native size (Z)':'Show native size (Z)'
 focusButton.title=expanded?'Return to gallery (Esc)':'Expand viewer (F)'
 focusButton.setAttribute('aria-label',focusButton.title)
 $('#hint').textContent=native?'Drag to pan':comparison&&split?'Drag the divider to compare':'Select a source name to open the original'
 divider.hidden=!comparison||!split
 field.className=!comparison?'single':split?'split':'pair'
 stage.classList.toggle('swipe',comparison&&split)
 stage.classList.toggle('zoom',native)
 document.body.classList.toggle('focus',expanded)
 layout()
}
function sourceLink(source,image){
 const link=document.createElement('a')
 link.href=image.src;link.target='_blank';link.rel='noopener'
 link.title='Open original · '+image.w+' × '+image.h+' pixels'
 link.innerHTML=names[source]+' <small>'+image.w+' × '+image.h+'</small><svg viewBox="0 0 20 20"><path d="M4 16 16 4M6 4h10v10"/></svg>'
 return link
}
function show(next){
 const items=collections[mode]
 index=(next+items.length)%items.length
 const c=active()
 panX=panY=0
 left.src=c.left.src;left.alt=names[c.a]+' · '+c.left.title
 right.hidden=!c.right
 if(c.right){right.src=c.right.src;right.alt=names[c.b]+' · '+c.right.title}
 else{right.removeAttribute('src');right.alt=''}
 $('.sources').replaceChildren(sourceLink(c.a,c.left))
 if(c.right)$('.sources').append(sourceLink(c.b,c.right))
 $('.caption').textContent=c.caption||names[c.a]
 $('h1').textContent=c.left.title
 $('.intro p').textContent=c.note||c.left.note
 $('.count').textContent=String(index+1).padStart(2,'0')+' / '+String(items.length).padStart(2,'0')
 $('#prev').disabled=$('#next').disabled=items.length<2
 Array.from(rail.children).forEach((el,i)=>el.setAttribute('aria-current',String(i===index)))
 const btn=rail.children[index]
 if(btn.offsetTop<rail.scrollTop||btn.offsetTop+btn.offsetHeight>rail.scrollTop+rail.clientHeight)rail.scrollTop=btn.offsetTop
 if(btn.offsetLeft<rail.scrollLeft||btn.offsetLeft+btn.offsetWidth>rail.scrollLeft+rail.clientWidth)rail.scrollLeft=btn.offsetLeft-20
 position(cut)
 tools()
}
function choose(source){
 const key=mode?active().left.key:'matched'
 const previous=mode
 mode=source
 const items=collections[mode]
 const to=items.findIndex(c=>c.left.key===key&&(mode!=='compare'||c.a===previous||c.b===previous))
 for(const el of tabs.children){
  const on=el.dataset.mode===mode
  el.setAttribute('aria-selected',String(on));el.tabIndex=on?0:-1
  if(on)$('#panel').setAttribute('aria-labelledby',el.id)
 }
 rail.replaceChildren()
 for(const [idx,c] of items.entries()){
  const btn=document.createElement('button')
  btn.className='row'
  const tile=document.createElement('span'),label=document.createElement('span')
  tile.className='tile';label.textContent=c.label
  for(const sample of [c.left,c.right].filter(Boolean)){
   const thumb=new Image();thumb.alt='';thumb.loading='lazy';thumb.src=sample.thumb
   tile.append(thumb)
  }
  btn.append(tile,label)
  btn.onclick=()=>show(idx)
  rail.append(btn)
 }
 rail.scrollLeft=rail.scrollTop=0
 native=false
 if(source==='compare')cut=50
 show(Math.max(0,to))
}
for(const key of Object.keys(collections)){
 const btn=document.createElement('button')
 btn.dataset.mode=key;btn.id='tab-'+key;btn.textContent=sections[key]
 btn.setAttribute('role','tab');btn.setAttribute('aria-controls','panel')
 btn.onclick=()=>choose(key)
 tabs.append(btn)
}
$('#prev').onclick=()=>show(index-1)
$('#next').onclick=()=>show(index+1)
$('#split').onclick=()=>{split=true;cut=50;native=false;tools()}
$('#pair').onclick=()=>{split=false;native=false;tools()}
zoom.onclick=()=>{native=!native;panX=panY=0;tools()}
focusButton.onclick=()=>{
 expanded=!expanded;tools()
 if(expanded)window.scrollTo(0,0)
}
document.addEventListener('keydown',e=>{
 if(e.metaKey||e.ctrlKey||e.altKey)return
 const dir=e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0
 if(e.key==='Escape'){
  if(expanded)focusButton.click()
  else if(native)zoom.click()
 }else if(e.key.toLowerCase()==='f')focusButton.click()
 else if(e.key.toLowerCase()==='z')zoom.click()
 else if(dir){
  e.preventDefault()
  if(e.target===divider){position(cut+dir*(e.shiftKey?10:1));layout()}
  else if(!expanded&&tabs.contains(e.target)){
   const all=Array.from(tabs.children)
   const tab=all[(all.indexOf(e.target)+all.length+dir)%all.length]
   tab.focus();tab.click()
  }else{
   show(index+dir)
   if(rail.contains(e.target))rail.children[index].focus({preventScroll:true})
  }
 }
})
function move(e){
 if(!drag||e.pointerId!==drag.id)return
 if(drag.swipe){
  const rect=field.getBoundingClientRect()
  position((e.clientX-rect.left)/rect.width*100)
 }else if(native){
  const rect=field.getBoundingClientRect()
  panX=drag.panX+e.clientX-drag.x;panY=drag.panY+e.clientY-drag.y
  if(!divider.hidden)position(drag.cut-(panX-drag.panX)/rect.width*100)
 }
 layout()
}
stage.onpointerdown=e=>{
 if(e.button!==0||!e.isPrimary)return
 const swipe=!divider.hidden&&(!native||divider.contains(e.target))
 drag={id:e.pointerId,x:e.clientX,y:e.clientY,panX,panY,cut,swipe}
 if(native&&!swipe) stage.classList.add('moving')
 stage.setPointerCapture(e.pointerId)
 move(e)
}
stage.onpointermove=move
stage.onpointerup=e=>{
 if(!drag||drag.id!==e.pointerId)return
 const dx=e.clientX-drag.x,dy=e.clientY-drag.y
 if(!native&&!drag.swipe&&Math.abs(dx)>50&&Math.abs(dx)>Math.abs(dy))show(index+(dx<0?1:-1))
 drag=null;stage.classList.remove('moving')
}
stage.onpointercancel=()=>{drag=null;stage.classList.remove('moving')}
new ResizeObserver(layout).observe(stage)
choose(Object.keys(collections)[0])
</script>
</body>
</html>"""


def build(folder):
    groups = inventory(folder)
    if not groups:
        raise SystemExit(f"No matching reference or production images found for {folder}")
    data = json.dumps(groups, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    output = folder / "review.html"
    output.write_text(PAGE.replace("__LIBRARY__", data), encoding="utf-8")
    print(output, {name: len(items) for name, items in groups.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    build(parser.parse_args().folder)
