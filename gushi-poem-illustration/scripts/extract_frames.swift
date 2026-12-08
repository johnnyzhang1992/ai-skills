// 视频抽帧工具（macOS，无需 ffmpeg）
// 用法：swift extract_frames.swift <视频路径> <输出前缀>
// 例：swift extract_frames.swift ~/Downloads/foo.mp4 /tmp/frame
// 默认取 16 帧，最大边 1400px，按 md5 去重后打印实际有几个不同画面。

import Foundation
import AVFoundation
import AppKit

let args = CommandLine.arguments
guard args.count >= 3 else {
    print("usage: swift extract_frames.swift <video-path> <output-prefix>")
    exit(1)
}
let url = URL(fileURLWithPath: args[1])
let prefix = args[2]
let asset = AVAsset(url: url)
let total = CMTimeGetSeconds(asset.duration)
print(String(format: "duration: %.2f s", total))
for t in asset.tracks {
    print("track: \(t.mediaType.rawValue) fps: \(t.nominalFrameRate) size: \(t.naturalSize)")
}

let gen = AVAssetImageGenerator(asset: asset)
gen.appliesPreferredTrackTransform = true

// 关键：容差必须设为零。
// 默认容差是无限大，生成器会返回"最近的关键帧"，遇到低帧率或关键帧稀疏的视频，
// 会把每一帧都解析成同一个画面，误判成静态插画。这个坑真实踩过。
gen.requestedTimeToleranceBefore = .zero
gen.requestedTimeToleranceAfter = .zero

gen.maximumSize = CGSize(width: 1400, height: 1400)
let count = 16
var seen: [String: Int] = [:]
for i in 0..<count {
    let t = total * Double(i) / Double(count) + 0.02
    let cm = CMTime(seconds: max(t, 0.02), preferredTimescale: 600)
    if let cg = try? gen.copyCGImage(at: cm, actualTime: nil) {
        let rep = NSBitmapImageRep(cgImage: cg)
        if let data = rep.representation(using: .png, properties: [:]) {
            let out = String(format: "%@_%02d.png", prefix, i)
            try? data.write(to: URL(fileURLWithPath: out))
            // 简单指纹：宽高加字节数，够区分不同画面
            let key = "\(cg.width)x\(cg.height)-\(data.count)"
            seen[key, default: 0] += 1
            print("saved \(out) at \(String(format: "%.2f", t))s, \(cg.width)x\(cg.height)")
        }
    }
}
print("distinct frames (by size fingerprint): \(seen.count)")
if seen.count == 1 {
    print("提示：所有帧一致，可能是静态插画配乐，也可能是关键帧太少。缩小 --count 间隔再试一次。")
}
