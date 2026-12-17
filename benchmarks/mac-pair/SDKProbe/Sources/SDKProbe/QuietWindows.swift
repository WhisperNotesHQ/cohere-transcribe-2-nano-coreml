import Accelerate
enum QuietWindows {
    /// End of the window that starts at `pos` — `splitQuietChunks`' rule, reading only the
    /// last `searchSamples` before the nominal end through `read` (absolute sample range).
    public static func quietChunkEnd(
        pos: Int,
        total: Int,
        maxClipSamples: Int = 35 * 16_000,
        searchSamples: Int = 5 * 16_000,
        energyWindow: Int = 1_600,
        read: (Range<Int>) throws -> [Float]
    ) rethrows -> Int {
        if pos == 0 && total <= maxClipSamples { return total }
        var end = min(pos + maxClipSamples, total)
        guard end < total else { return end }
        let searchStart = max(pos + energyWindow, end - searchSamples)
        guard end - searchStart > energyWindow else { return end }
        let window = try read(searchStart..<end)
        var bestEnergy = Float.infinity
        var bestSplit = end
        var idx = searchStart
        window.withUnsafeBufferPointer { ptr in
            let base = ptr.baseAddress!
            while idx <= end - energyWindow {
                var ms: Float = 0
                vDSP_measqv(base.advanced(by: idx - searchStart), 1, &ms, vDSP_Length(energyWindow))
                if ms < bestEnergy {
                    bestEnergy = ms
                    bestSplit = idx
                }
                idx += energyWindow
            }
        }
        end = max(pos + 1, bestSplit)
        return end
    }
}
