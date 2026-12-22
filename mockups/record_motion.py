"""motion.html의 모든 장면을 프레임 단위로 그려 mp4로 만든다. macOS의 swift를 쓴다.
실행: python3 mockups/record_motion.py"""
import pathlib, subprocess, tempfile
from concurrent.futures import ProcessPoolExecutor
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent; FPS = 30; W, H = 1350, 1350
SWIFT = r'''
import AVFoundation
import AppKit
let a = CommandLine.arguments, dir = a[1], n = Int(a[2])!, fps = Int32(a[3])!, w = Int(a[4])!, h = Int(a[5])!
let url = URL(fileURLWithPath: a[6]); try? FileManager.default.removeItem(at: url)
let wr = try! AVAssetWriter(outputURL: url, fileType: .mp4)
let inp = AVAssetWriterInput(mediaType: .video, outputSettings: [AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: w, AVVideoHeightKey: h])
let ad = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: inp, sourcePixelBufferAttributes: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32ARGB, kCVPixelBufferWidthKey as String: w, kCVPixelBufferHeightKey as String: h])
wr.add(inp); wr.startWriting(); wr.startSession(atSourceTime: .zero)
for i in 0..<n { autoreleasepool {
  while !inp.isReadyForMoreMediaData { usleep(2000) }
  let img = NSImage(contentsOfFile: "\(dir)/\(i).jpg")!.cgImage(forProposedRect: nil, context: nil, hints: nil)!
  var pb: CVPixelBuffer?; CVPixelBufferPoolCreatePixelBuffer(nil, ad.pixelBufferPool!, &pb); CVPixelBufferLockBaseAddress(pb!, [])
  let c = CGContext(data: CVPixelBufferGetBaseAddress(pb!), width: w, height: h, bitsPerComponent: 8, bytesPerRow: CVPixelBufferGetBytesPerRow(pb!), space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue)!
  c.draw(img, in: CGRect(x: 0, y: 0, width: w, height: h)); CVPixelBufferUnlockBaseAddress(pb!, [])
  ad.append(pb!, withPresentationTime: CMTime(value: CMTimeValue(i), timescale: fps)) } }
inp.markAsFinished(); let s = DispatchSemaphore(value: 0); wr.finishWriting { s.signal() }; s.wait()
if wr.status != .completed { print(wr.error as Any); exit(1) }
'''
def page(pw):
    b = pw.chromium.launch(); p = b.new_page(viewport={"width": 900, "height": 900}, device_scale_factor=1.5)
    p.goto((HERE / "motion.html").as_uri())
    p.evaluate("Promise.all([400,600,700].map(w=>document.fonts.load(w+' 20px LevelUp','가A1')))")
    p.evaluate("demo.stop()"); p.add_style_tag(content=".opt{display:none!important}")
    return b, p

def scene(job):   # 장면 하나를 그림 파일로
    d, i, dur, start = job
    with sync_playwright() as pw:
        b, p = page(pw)
        for f in range(int((dur + .5) * FPS)):
            p.evaluate("([i,t])=>demo.show(i,t)", [i, min(dur, f / FPS)])
            p.screenshot(path=f"{d}/{start+f}.jpg", type="jpeg", quality=92)
        b.close()

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        with sync_playwright() as pw:
            b, p = page(pw); durs = p.evaluate("demo.S.map(s=>s[1])"); b.close()
        jobs, k = [], 0
        for i, dur in enumerate(durs): jobs.append((d, i, dur, k)); k += int((dur + .5) * FPS)
        with ProcessPoolExecutor(4) as ex: list(ex.map(scene, jobs))
        sw = pathlib.Path(d) / "enc.swift"; sw.write_text(SWIFT)
        subprocess.run(["swift", str(sw), d, str(k), str(FPS), str(W), str(H), str(HERE / "motion-preview.mp4")], check=True)
        print(k, "프레임")
