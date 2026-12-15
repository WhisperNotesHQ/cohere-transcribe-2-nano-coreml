import Accelerate
import Foundation

// アプリ側のビルド設定が「既定のアクター分離 = MainActor」(Xcode 26 の新規アプリの既定)の場合、型に何も付けないと
// すべてメインスレッドで動いてしまう(Core ML の推論中に画面が固まる)。nonisolated で既定の分離から外す。
/// 単語の時刻(秒)。start/end は境界ヘッドで詰めた値(使えなかった場合は CTC の値)、
/// ctcStart/ctcEnd は CTC ヘッドだけの値(比較用)
nonisolated public struct CohereWordTime: CustomStringConvertible, Sendable {
    public let text: String
    public let start: Double
    public let end: Double
    public let ctcStart: Double
    public let ctcEnd: Double
    public var description: String { String(format: "[%.2f, %.2f] %@", start, end, text) }
}

/// processor._align_row と同じ整列処理(1 窓ぶん)
///
/// 1. CTC ロジットを log-softmax(float32)。ラベルが入りきらなければ各フレームを 2 つに複製
/// 2. torchaudio.functional.forced_align と同じ Viterbi(float32 で累積、同点は「留まる」を優先)
/// 3. merge_tokens で同じラベルの連続を区間にまとめ、メルフレーム(10ms)単位に直す
/// 4. 単語ごとに最初のラベルの開始〜最後のラベルの終了
/// 5. 境界ヘッドのロジットがあれば、log-sigmoid スコアと動的計画法で境界を詰める
nonisolated public struct CohereAligner {
    public let blankId: Int
    public let subsamplingFactor: Int
    public let windowFrames: Int
    public let penalty: Double
    public let minDurationFrames: Int
    public let hopSeconds: Double

    public init(assets: CohereAssets) {
        blankId = assets.ctcBlankId
        subsamplingFactor = assets.subsamplingFactor
        windowFrames = assets.boundaryWindowFrames
        penalty = assets.boundaryPenalty
        minDurationFrames = assets.boundaryMinDurationFrames
        hopSeconds = assets.hopSeconds
    }

    /// - Parameters:
    ///   - words: 単語とその CTC ラベル
    ///   - tsLogits: CTC ヘッドのロジット [encoderFrames * classes](行 = エンコーダフレーム)
    ///   - classes: CTC の語彙数(blank 込み)
    ///   - validMelFrames: 有効なメルフレーム数
    ///   - boundaryLogits: 境界ヘッドのロジット [melFrames * 2](start, end)。nil なら CTC の時刻のみ
    public func align(words: [(text: String, labels: [Int])], tsLogits: [Float], classes: Int,
                      validMelFrames: Int, boundaryLogits: [Float]?) -> (words: [CohereWordTime], error: String?) {
        let labels = words.flatMap { $0.labels }
        if labels.isEmpty { return ([], nil) }
        var repeats = 0
        for i in 1..<max(labels.count, 1) where labels[i] == labels[i - 1] { repeats += 1 }
        let numFrames = (validMelFrames + subsamplingFactor - 1) / subsamplingFactor
        guard let split = [1, 2].first(where: { numFrames * $0 >= labels.count + repeats }) else {
            return ([], "\(numFrames) frames are too few for \(labels.count) CTC labels with \(repeats) adjacent repeats")
        }

        // 1) log-softmax(+ 必要なら各フレームを複製)。
        //    Viterbi が使うのは blank と単語のラベルだけなので、正規化項(logsumexp)は全クラスで求め、
        //    値は使う列だけ取り出す(14965 列 → 数十列。Debug ビルドでの遅さもここが大半だった)
        var columnOf: [Int: Int] = [blankId: 0]
        var columns = [blankId]
        for l in labels where columnOf[l] == nil {
            columnOf[l] = columns.count
            columns.append(l)
        }
        let K = columns.count
        let T = numFrames * split
        var logProbs = [Float](repeating: 0, count: T * K)
        var work = [Float](repeating: 0, count: classes)
        tsLogits.withUnsafeBufferPointer { all in
            for t in 0..<numFrames {
                let row = UnsafeBufferPointer(rebasing: all[(t * classes)..<((t + 1) * classes)])
                let mx = vDSP.maximum(row)
                vDSP.add(-mx, row, result: &work)
                var n = Int32(classes)
                work.withUnsafeMutableBufferPointer { w in vvexpf(w.baseAddress!, w.baseAddress!, &n) }
                let lse = mx + logf(vDSP.sum(work))
                for s in 0..<split {
                    let dst = (t * split + s) * K
                    for (k, c) in columns.enumerated() { logProbs[dst + k] = row[c] - lse }
                }
            }
        }

        // 2) Viterbi(列番号で計算し、blank 列 = 0)→ 3) 区間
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

    /// torch.nn.functional.logsigmoid(float32)
    static func logSigmoid(_ x: Float) -> Float {
        min(x, 0) - log1pf(expf(-abs(x)))
    }

    /// torchaudio.functional.forced_align(CPU)と同じ結果を返す Viterbi。
    /// 状態は blank とラベルを交互に並べた 2L+1 個。float32 で累積する(float64 だと同点の扱いがずれる)。
    static func forcedAlign(logProbs: [Float], frames T: Int, classes C: Int, targets: [Int], blank: Int) -> [Int] {
        let L = targets.count
        let S = 2 * L + 1
        let neg = -Float.infinity
        func label(_ s: Int) -> Int { s % 2 == 0 ? blank : targets[s / 2] }

        var prev = [Float](repeating: neg, count: S)
        var cur = [Float](repeating: neg, count: S)
        var back = [Int8](repeating: 0, count: T * S)
        prev[0] = logProbs[blank]
        if S > 1 { prev[1] = logProbs[targets[0]] }
        for t in 1..<max(T, 1) {
            let row = t * C
            for s in 0..<S {
                let x0 = prev[s]
                let x1 = s > 0 ? prev[s - 1] : neg
                var x2 = neg
                if s % 2 == 1 && s > 1 && targets[s / 2] != targets[s / 2 - 1] { x2 = prev[s - 2] }
                var v: Float
                var b: Int8
                if x2 > x1 && x2 > x0 { v = x2; b = 2 }
                else if x1 > x0 && x1 > x2 { v = x1; b = 1 }
                else { v = x0; b = 0 }
                cur[s] = v + logProbs[row + label(s)]
                back[t * S + s] = b
            }
            swap(&prev, &cur)
        }
        var s = (S == 1 || prev[S - 1] > prev[S - 2]) ? S - 1 : S - 2
        var path = [Int](repeating: blank, count: T)
        for t in stride(from: T - 1, through: 0, by: -1) {
            path[t] = label(s)
            s -= Int(back[t * S + s])
        }
        return path
    }

    /// processor の _place_word_boundaries と同じ動的計画法。
    /// start_1 < end_1 <= start_2 < end_2 <= … を満たし、各単語は minDuration フレーム以上、各境界はアンカーから
    /// window 以内、という条件の下で「境界スコアの和 − アンカーからの距離 × penalty」を最大にする。
    static func placeWordBoundaries(startScores: [Double], endScores: [Double], anchors: [(Int, Int)],
                                    window: Double, penalty: Double, minDuration: Int) -> [(Int, Int)]? {
        if anchors.isEmpty { return [] }
        let numPositions = startScores.count
        let unreachable = -1e18
        var prevStart = 0
        var prevValues: [Double] = []
        var prevBest: [Double] = []
        var prevBestIndex: [Int] = []
        var backpointers: [(start: Int, index: [Int])?] = []

        for boundary in 0..<(2 * anchors.count) {
            let a = anchors[boundary / 2]
            let anchor = Double(boundary % 2 == 0 ? a.0 : a.1)
            let low = Int(max(0, (anchor - window).rounded(.down)))
            let high = Int(min(Double(numPositions - 1), (anchor + window).rounded(.up)))
            if low > high { return nil }
            let count = high - low + 1
            let src = boundary % 2 == 0 ? startScores : endScores
            var values = [Double](repeating: 0, count: count)
            for k in 0..<count {
                values[k] = src[low + k] - penalty * abs(Double(low + k) - anchor)
            }
            if boundary == 0 {
                backpointers.append(nil)
            } else {
                let gap = boundary % 2 == 1 ? minDuration : 0
                var index = [Int](repeating: 0, count: count)
                for k in 0..<count {
                    let latest = min(low + k - gap, prevStart + prevValues.count - 1) - prevStart
                    let reachable = latest >= 0
                    let l = max(latest, 0)
                    let best = reachable ? prevBest[l] : unreachable
                    values[k] = best > unreachable / 2 ? values[k] + best : unreachable
                    index[k] = reachable ? prevBestIndex[l] : 0
                }
                backpointers.append((start: prevStart, index: index))
            }
            if (values.max() ?? unreachable) < unreachable / 2 { return nil }
            prevStart = low
            prevValues = values
            // 累積最大と、同じ累積最大の中で最も後ろの位置
            prevBest = values
            prevBestIndex = [Int](repeating: 0, count: count)
            var runIdx = 0
            for k in 0..<count {
                if k > 0 { prevBest[k] = max(prevBest[k - 1], values[k]) }
                let cand = values[k] >= prevBest[k] ? k : 0
                runIdx = max(runIdx, cand)
                prevBestIndex[k] = runIdx
            }
        }

        // np.argmax は最初の最大値
        var argmax = 0
        for k in 1..<prevValues.count where prevValues[k] > prevValues[argmax] { argmax = k }
        var position = prevStart + argmax
        var path = [position]
        var windowStart = prevStart
        for boundary in stride(from: 2 * anchors.count - 1, to: 0, by: -1) {
            guard let bp = backpointers[boundary] else { break }
            position = bp.start + bp.index[position - windowStart]
            windowStart = bp.start
            path.append(position)
        }
        path.reverse()
        return (0..<anchors.count).map { (path[2 * $0], path[2 * $0 + 1]) }
    }
}
