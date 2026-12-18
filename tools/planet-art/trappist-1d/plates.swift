// Layout and native crops of unaltered render files in a black contact sheet.
// plates destination columns cellW cellH path=title[|cx,cy] ...
import AppKit
let args=CommandLine.arguments
let cols=Int(args[2])!,w=Int(args[3])!,h=Int(args[4])!
let shots=Array(args.dropFirst(5)), rows=(shots.count+cols-1)/cols
let caption=shots.contains{$0.contains("=")} ? max(19,min(w/10,44)) : 0
let width=cols*w,height=rows*(h+caption)
let buf=NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:width,pixelsHigh:height,bitsPerSample:8,samplesPerPixel:4,hasAlpha:true,isPlanar:false,colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
let ctx=NSGraphicsContext(bitmapImageRep:buf)!
NSGraphicsContext.current=ctx
ctx.imageInterpolation = .high
NSColor.black.setFill()
NSRect(x:0,y:0,width:width,height:height).fill()
for (i,arg) in shots.enumerated() {
  let chunks=arg.components(separatedBy:"|")
  let path=chunks[0].components(separatedBy:"=")
  let im=NSBitmapImageRep(data:try Data(contentsOf:URL(fileURLWithPath:path[0])))!
  let pic=NSImage(size:NSSize(width:im.pixelsWide,height:im.pixelsHigh))
  pic.addRepresentation(im)
  let box=NSRect(x:i%cols*w,y:height-(i/cols+1)*(h+caption)+caption,width:w,height:h)
  let orig=pic.size
  var k=min(box.width/orig.width,box.height/orig.height)
  var center=NSPoint(x:orig.width/2,y:orig.height/2)
  if chunks.count>1 {
    let c=chunks[1].split(separator:",").map{CGFloat(Double($0)!)}
    center=NSPoint(x:c[0],y:orig.height-c[1])
    k=c.count>2 ? c[2] : 1
  }
  ctx.saveGraphicsState()
  box.insetBy(dx:cols>1 ? 2:0,dy:0).clip()
  pic.draw(in:NSRect(x:box.midX-k*center.x,y:box.midY-k*center.y,width:k*orig.width,height:k*orig.height))
  ctx.restoreGraphicsState()
  if path.count>1 {
    let text=path[1] as NSString
    let style:[NSAttributedString.Key:Any]=[.font:NSFont.systemFont(ofSize:CGFloat(caption)*0.49,weight:.medium),.foregroundColor:NSColor(srgbRed:0.82,green:0.87,blue:0.9,alpha:1)]
    text.draw(at:NSPoint(x:box.midX-text.size(withAttributes:style).width/2,y:box.minY-CGFloat(caption)*0.7),withAttributes:style)
  }
}
NSGraphicsContext.current=nil
if ProcessInfo.processInfo.environment["GRAY"] == "1" {
  for y in 0..<height {
    let line=buf.bitmapData!.advanced(by:y*buf.bytesPerRow)
    for x in 0..<width {
      let p=line.advanced(by:x*4)
      let weighted=54*Int(p[0])+183*Int(p[1])+19*Int(p[2])
      let gray=UInt8((weighted+128) >> 8)
      p[0]=gray
      p[1]=gray
      p[2]=gray
    }
  }
}
try buf.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:args[1]))
