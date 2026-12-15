// Comparison bridge. Uses the earlier v4 model through the frozen adapter, not the full SDK.
import CoreML
import Foundation
func labLoadModel(contentsOf url:URL,configuration:MLModelConfiguration)async throws -> MLModel {
    try Task.checkCancellation()
    return try await MLModel.load(contentsOf:url,configuration:configuration)
}
public enum InferenceRunner {
    public static func open(_ url:URL)async throws -> ([Float],String)async throws -> (String,[(String,Double,Double)],Bool) {
        let models=try await CoherePipeline.loadModels(encoderDir:url,decoderDir:url,vocabDir:url,model:.transcribe2Nano,
            decoderVariant:.v4,encoderComputeUnits:.cpuAndNeuralEngine,decoderComputeUnits:.cpuAndNeuralEngine,
            wordTimestamps:true,alignmentComputeUnits:.cpuOnly)
        guard models.model == .transcribe2Nano, models.decoderVariant == .v4, models.cacheLength==256,
              models.alignment?.computeUnits == .cpuOnly else {throw CocoaError(.fileReadCorruptFile)}
        let pipeline=CoherePipeline()
        return { samples,lang in
            guard let language=CohereAsrConfig.Language(rawValue:lang) else {throw CocoaError(.fileReadCorruptFile)}
            let r=try await pipeline.transcribe(audio:samples,models:models,language:language,transcriptMode:.verbatim)
            return (r.text,(r.wordTimings ?? []).map{($0.word,Double($0.startTime),Double($0.endTime))},
                       r.cappedWindows>0 || r.alignmentError != nil)
        }
    }
}
