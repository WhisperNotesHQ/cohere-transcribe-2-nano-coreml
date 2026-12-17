import AVFoundation
import CoreML
import Darwin
import Foundation
import os
enum AudioLoader {
    static func load16kMono(url: URL) throws -> [Float] {
        let file = try AVAudioFile(forReading: url)
        let srcFormat = file.processingFormat
        let frameCount = AVAudioFramePosition(file.length)
        guard frameCount > 0 else { return [] }

        let dstFormat = AVAudioFormat(
            commonFormat: .pcmFormatFloat32,
            sampleRate: 16_000,
            channels: 1,
            interleaved: false
        )!

        let needsConversion = srcFormat.sampleRate != 16_000
            || srcFormat.channelCount != 1
            || srcFormat.commonFormat != .pcmFormatFloat32
            || srcFormat.isInterleaved

        if !needsConversion {
            let count = AVAudioFrameCount(frameCount)
            guard let buf = AVAudioPCMBuffer(pcmFormat: srcFormat, frameCapacity: count) else { return [] }
            try file.read(into: buf)
            guard let ch = buf.floatChannelData?[0] else { return [] }
            return Array(UnsafeBufferPointer(start: ch, count: Int(buf.frameLength)))
        }

        guard let converter = AVAudioConverter(from: srcFormat, to: dstFormat) else {
            throw NSError(domain: "AudioLoader", code: 2, userInfo: [NSLocalizedDescriptionKey: "Cannot create AVAudioConverter"])
        }
        if srcFormat.channelCount == 2 {
            converter.downmix = true
        }

        let chunkFrames: AVAudioFrameCount = 16_000 * 30
        guard let srcBuf = AVAudioPCMBuffer(pcmFormat: srcFormat, frameCapacity: chunkFrames) else { return [] }
        let outCap = AVAudioFrameCount(Double(chunkFrames) * (16_000.0 / srcFormat.sampleRate) + 1024)
        guard let outBuf = AVAudioPCMBuffer(pcmFormat: dstFormat, frameCapacity: outCap) else { return [] }

        var result: [Float] = []
        result.reserveCapacity(Int(Double(frameCount) * (16_000.0 / srcFormat.sampleRate)) + 1024)

        var eof = false
        while !eof {
            outBuf.frameLength = 0
            var convError: NSError?
            let status = converter.convert(to: outBuf, error: &convError) { _, outStatus in
                if eof {
                    outStatus.pointee = .endOfStream
                    return nil
                }
                srcBuf.frameLength = 0
                do {
                    try file.read(into: srcBuf, frameCount: chunkFrames)
                } catch {
                    eof = true
                    outStatus.pointee = .endOfStream
                    return nil
                }
                if srcBuf.frameLength == 0 {
                    eof = true
                    outStatus.pointee = .endOfStream
                    return nil
                }
                outStatus.pointee = .haveData
                return srcBuf
            }
            if let convError { throw convError }
            if outBuf.frameLength > 0, let ch = outBuf.floatChannelData?[0] {
                result.append(contentsOf: UnsafeBufferPointer(start: ch, count: Int(outBuf.frameLength)))
            }
            if status == .endOfStream { break }
        }
        return result
    }
}

enum Footprint {
    static func currentAndPeakMB() -> (current: Double, peak: Double) {
        var info = task_vm_info_data_t()
        var count = mach_msg_type_number_t(MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<natural_t>.size)
        let kr = withUnsafeMutablePointer(to: &info) { p in
            p.withMemoryRebound(to: integer_t.self, capacity: Int(count)) {
                task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &count)
            }
        }
        guard kr == KERN_SUCCESS else { return (-1, -1) }
        let cur = Double(info.phys_footprint) / 1_048_576.0
        let peak = Double(info.ledger_phys_footprint_peak) / 1_048_576.0
        return (cur, peak)
    }

    static func cpuTimes() -> (user: Double, sys: Double) {
        var ru = rusage()
        getrusage(RUSAGE_SELF, &ru)
        let u = Double(ru.ru_utime.tv_sec) + Double(ru.ru_utime.tv_usec) / 1_000_000.0
        let s = Double(ru.ru_stime.tv_sec) + Double(ru.ru_stime.tv_usec) / 1_000_000.0
        return (u, s)
    }

    static func loadAvg1() -> Double {
        var avg: [Double] = [0, 0, 0]
        getloadavg(&avg, 3)
        return avg[0]
    }
}
