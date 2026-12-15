import Accelerate
import Foundation

// アプリ側のビルド設定が「既定のアクター分離 = MainActor」(Xcode 26 の新規アプリの既定)の場合、型に何も付けないと
// すべてメインスレッドで動いてしまう(Core ML の推論中に画面が固まる)。nonisolated で既定の分離から外す。
/// CohereAsrFeatureExtractor と同じ log-mel 特徴量を作る(dither は使わない)。
///
/// 手順(元実装どおり):
///   1. プリエンファシス y[0] = x[0], y[n] = x[n] - 0.97 x[n-1]
///   2. 前後に 256 サンプルのゼロ埋め(torch.stft center=True, pad_mode="constant")
///   3. 窓: 長さ 400 の対称 Hann(periodic=False)を 512 の中央に置く
///   4. 512 点 FFT のパワースペクトル → Slaney メルフィルタ(128)→ log(x + 2^-24)
///   5. 有効フレーム(= サンプル数 / 160)で、メル帯域ごとに平均0・標準偏差1に正規化(分散は n-1 で割る)
///   6. 有効フレーム以降は 0
nonisolated public final class CohereMelExtractor {
    public let nFFT = 512
    public let winLength = 400
    public let hop = 160
    public let preemphasis: Float = 0.97
    public let nMel: Int
    public let nBins: Int

    private let filtersT: [Float]      // [nBins * nMel](bin, mel)
    private let window: [Float]        // [nFFT]
    private let fft: vDSP.FFT<DSPSplitComplex>

    public init(melFilters: [Float], nMel: Int, nBins: Int) {
        self.nMel = nMel
        self.nBins = nBins
        // [mel, bin] → [bin, mel] に転置(パワー [frame, bin] × [bin, mel] で一気に掛けるため)
        var t = [Float](repeating: 0, count: nMel * nBins)
        for m in 0..<nMel {
            for b in 0..<nBins { t[b * nMel + m] = melFilters[m * nBins + b] }
        }
        filtersT = t

        var w = [Float](repeating: 0, count: 512)
        let left = (512 - 400) / 2
        for n in 0..<400 {
            w[left + n] = Float(0.5 - 0.5 * cos(2.0 * Double.pi * Double(n) / Double(400 - 1)))
        }
        window = w
        fft = vDSP.FFT(log2n: 9, radix: .radix2, ofType: DSPSplitComplex.self)!
    }

    /// - Parameters:
    ///   - samples: 16kHz モノラル
    ///   - maxFrames: 返す行数(エンコーダの窓。足りない分は 0 埋め)
    /// - Returns: features [maxFrames * nMel](行 = フレーム)と有効フレーム数
    public func extract(_ samples: [Float], maxFrames: Int) -> (features: [Float], validFrames: Int) {
        let n = samples.count
        var out = [Float](repeating: 0, count: maxFrames * nMel)
        let valid = min(n / hop, maxFrames)
        guard n > 0, valid > 1 else { return (out, max(valid, 0)) }

        // 1) プリエンファシス + 2) 前後ゼロ埋め
        let pad = nFFT / 2
        var padded = [Float](repeating: 0, count: n + 2 * pad)
        padded[pad] = samples[0]
        for i in 1..<n { padded[pad + i] = samples[i] - preemphasis * samples[i - 1] }

        // 3)4) フレームごとの FFT → パワー
        let frames = min(1 + n / hop, maxFrames)
        var power = [Float](repeating: 0, count: frames * nBins)
        var frame = [Float](repeating: 0, count: nFFT)
        var re = [Float](repeating: 0, count: nFFT / 2)
        var im = [Float](repeating: 0, count: nFFT / 2)
        for f in 0..<frames {
            let start = f * hop
            padded.withUnsafeBufferPointer { src in
                vDSP.multiply(UnsafeBufferPointer(rebasing: src[start..<(start + nFFT)]), window, result: &frame)
            }
            re.withUnsafeMutableBufferPointer { rp in
                im.withUnsafeMutableBufferPointer { ip in
                    var split = DSPSplitComplex(realp: rp.baseAddress!, imagp: ip.baseAddress!)
                    frame.withUnsafeBytes { raw in
                        vDSP_ctoz(raw.bindMemory(to: DSPComplex.self).baseAddress!, 2, &split, 1, vDSP_Length(nFFT / 2))
                    }
                    let input = split  // 同じ変数を入力と inout に同時に渡さない(排他アクセス違反になる)
                    fft.forward(input: input, output: &split)
                }
            }
            // vDSP の実数 FFT は 2 倍の値を返し、DC と Nyquist を re[0] / im[0] に詰める
            let base = f * nBins
            power[base] = (re[0] * 0.5) * (re[0] * 0.5)
            power[base + nFFT / 2] = (im[0] * 0.5) * (im[0] * 0.5)
            for k in 1..<(nFFT / 2) {
                let r = re[k] * 0.5, i = im[k] * 0.5
                power[base + k] = r * r + i * i
            }
        }

        // メルフィルタ → log
        var mel = [Float](repeating: 0, count: frames * nMel)
        vDSP_mmul(power, 1, filtersT, 1, &mel, 1, vDSP_Length(frames), vDSP_Length(nMel), vDSP_Length(nBins))
        mel = vDSP.add(Float(5.960464477539063e-08), mel)  // + 2^-24
        var count32 = Int32(mel.count)
        mel.withUnsafeMutableBufferPointer { p in vvlogf(p.baseAddress!, p.baseAddress!, &count32) }

        // 5) メル帯域ごとの正規化(有効フレームのみで平均・分散)
        for m in 0..<nMel {
            var sum = 0.0
            for f in 0..<valid { sum += Double(mel[f * nMel + m]) }
            let mean = sum / Double(valid)
            var sq = 0.0
            for f in 0..<valid {
                let d = Double(mel[f * nMel + m]) - mean
                sq += d * d
            }
            let std = (sq / Double(valid - 1)).squareRoot()
            let denom = std + 1e-5
            for f in 0..<valid {
                out[f * nMel + m] = Float((Double(mel[f * nMel + m]) - mean) / denom)
            }
        }
        return (out, valid)
    }
}
