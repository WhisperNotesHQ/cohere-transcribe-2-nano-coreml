// Modified by Whisper Notes, 2026-12-14. CTC alignment using the WN BF16 rows for active labels only.
// Based on typealias 1ed7600 and SYMPHONICS Swift code. See LICENSE and notices.
import Accelerate
import CoreML
import Foundation

extension CohereAligner {
    func alignSparse(words: [(text: String, labels: [Int])], hidden: MLMultiArray, projection: SparseProjection,
                     validMelFrames: Int, boundaryLogits: [Float]?) throws -> (words: [CohereWordTime], error: String?) {
        let labels = words.flatMap { $0.labels }
        if labels.isEmpty { return ([], nil) }
        var repeats = 0
        for i in 1..<max(labels.count, 1) where labels[i] == labels[i - 1] { repeats += 1 }
        let numFrames = (validMelFrames + subsamplingFactor - 1) / subsamplingFactor
        guard let split = [1, 2].first(where: { numFrames * $0 >= labels.count + repeats }) else {
            return ([], "\(numFrames) frames are too few for \(labels.count) CTC labels with \(repeats) adjacent repeats")
        }

        // Select the blank and labels in transcript order.
        var columnOf: [Int: Int] = [blankId: 0]
        var columns = [blankId]
        for l in labels where columnOf[l] == nil {
            columnOf[l] = columns.count
            columns.append(l)
        }
        let K = columns.count
        let T = numFrames * split
        // typealias late-encoder tap uses NCHW. Read valid positions only.
        let dims = hidden.shape.map(\.intValue)
        let strides = hidden.strides.map(\.intValue)
        guard dims.count == 4, dims[0] == 1, dims[1] == 768, dims[2] == 1,
              hidden.dataType == .float16, numFrames > 0, numFrames <= dims[3],
              numFrames <= 438, strides[1] > 0, strides[3] > 0,
              blankId == 14964, labels.allSatisfy({ $0 >= 0 && $0 < blankId }) else {
            throw ExampleError("Incompatible sparse input")
        }
        var matrix = [Float](repeating: 0, count: numFrames * 768)
        try hidden.withUnsafeBytes { data in
            let p = data.bindMemory(to: Float16.self)
            guard 767 * strides[1] + (numFrames - 1) * strides[3] < p.count else {
                throw ExampleError("Short layer-8 tensor")
            }
            for c in 0..<768 {
                let base = c * strides[1]
                for t in 0..<numFrames {
                    matrix[t * 768 + c] = Float(p[base + t * strides[3]])
                }
            }
        }
        let scores = try projection.logits(matrix, classes: columns)
        var logProbs = scores
        // The omitted log-sum-exp is constant across paths at a frame.
        // These numbers are Viterbi scores, not calibrated token probabilities.
        if split != 1 {
            logProbs = [Float](repeating: 0, count: T * K)
            for t in 0..<numFrames {
                for u in 0..<split {
                    for k in 0..<K { logProbs[(t * split + u) * K + k] = scores[t * K + k] }
                }
            }
        }
        let targetColumns = labels.map { columnOf[$0]! }
        let path = Self.forcedAlign(logProbs: logProbs, frames: T, classes: K, targets: targetColumns, blank: 0)
        let step = subsamplingFactor / split
        var spans: [(Int, Int)] = []
        var i = 0
        while i < path.count {
            var j = i
            while j < path.count && path[j] == path[i] { j += 1 }
            if path[i] != 0 { spans.append((i * step, j * step)) }
            i = j
        }

        // 4) 単語の区間
        var wordSpans: [(text: String, start: Int, end: Int)] = []
        var k = 0
        for w in words {
            guard !w.labels.isEmpty else { continue }
            guard k + w.labels.count <= spans.count else { break }
            wordSpans.append((w.text, spans[k].0, spans[k + w.labels.count - 1].1))
            k += w.labels.count
        }
        let ctcTimes = wordSpans.map { ($0.text, Double($0.start) * hopSeconds, Double(min($0.end, validMelFrames)) * hopSeconds) }
        func ctcOnly(_ error: String?) -> (words: [CohereWordTime], error: String?) {
            (ctcTimes.map { CohereWordTime(text: $0.0, start: $0.1, end: $0.2, ctcStart: $0.1, ctcEnd: $0.2) }, error)
        }
        guard let boundaryLogits else { return ctcOnly(nil) }

        // 5) 境界ヘッド: log-sigmoid(float32)に、最後の単語が終われる位置を1つ足す
        var startScores = [Double](), endScores = [Double]()
        startScores.reserveCapacity(validMelFrames + 1)
        endScores.reserveCapacity(validMelFrames + 1)
        for f in 0..<validMelFrames {
            startScores.append(Double(Self.logSigmoid(boundaryLogits[f * 2])))
            endScores.append(Double(Self.logSigmoid(boundaryLogits[f * 2 + 1])))
        }
        startScores.append(startScores.last ?? 0)
        endScores.append(endScores.last ?? 0)
        guard let boundaries = Self.placeWordBoundaries(
            startScores: startScores, endScores: endScores,
            anchors: wordSpans.map { ($0.start, $0.end) },
            window: Double(windowFrames), penalty: penalty, minDuration: minDurationFrames)
        else {
            return ctcOnly("Infeasible word boundary placement; the words keep the CTC times.")
        }
        var out: [CohereWordTime] = []
        for (n, b) in boundaries.enumerated() {
            out.append(CohereWordTime(text: wordSpans[n].text,
                                      start: Double(b.0) * hopSeconds, end: Double(b.1) * hopSeconds,
                                      ctcStart: ctcTimes[n].1, ctcEnd: ctcTimes[n].2))
        }
        return (out, nil)
    }

}
