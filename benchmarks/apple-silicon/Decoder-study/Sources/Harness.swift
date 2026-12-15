import CoreML
import Foundation
import CryptoKit
import Darwin
#if os(iOS)
import os
#endif
let arms = "ABCDRSELFPYTGIJabcdefghijklmnopqrstuvwxyz123456789"
let fixedSuites = (0..<8).map{"corpus"+String($0)} + ["lab","confirm","stressPilot","slim","bench","smoke","probe","without","short","timing","drift","quality","extra","stress"]
func parseMode(_ value: String) -> (String, String)? {
    guard value.count >= 2, let c = value.last, arms.contains(c) else { return nil }
    let mode = String(value.dropLast())
    if fixedSuites.contains(mode) || multiModes.contains(mode) || prefixModes.contains(mode) { return (mode, String(c)) }
    if mode.count == 3, let n = Int(mode.suffix(2)), n >= 0,
       (mode.hasPrefix("q") && n < 17 || mode.hasPrefix("f") && n < 20 || mode.hasPrefix("h") && n < 30),
       String(format: "%02d", n) == mode.suffix(2) { return (mode, String(c)) }
    return nil
}
func freeMemory() -> UInt64 {
    #if os(iOS)
    return UInt64(os_proc_available_memory())
    #else
    return 0
    #endif
}

func stamp() -> Double { Double(DispatchTime.now().uptimeNanoseconds) / 1e9 }
var firstClock=0.0
struct Failure: Error { let note:String; init(_ note:String){self.note=note} }
func require(_ ok:Bool,_ note:String) throws { if !ok {throw Failure(note)} }
func hash(_ b:Data)-> String {SHA256.hash(data:b).map{String(format:"%02x",$0)}.joined()}
func status() throws->[String:Any] {
    var t=task_vm_info_data_t()
    var size=mach_msg_type_number_t(MemoryLayout.size(ofValue:t)/MemoryLayout<Int32>.stride)
    let rc=withUnsafeMutablePointer(to:&t) { p in
        p.withMemoryRebound(to:integer_t.self,capacity:Int(size)) {
            task_info(mach_task_self_,task_flavor_t(TASK_VM_INFO),$0,&size)
        }
    }
    try require(rc==KERN_SUCCESS,"taskInfo")
    let pi=ProcessInfo.processInfo
    return ["memory":freeMemory(),"peak":UInt64(t.ledger_phys_footprint_peak),"footprint":t.phys_footprint, "low":pi.isLowPowerModeEnabled,"thermal":pi.thermalState.rawValue]
}
func check(_ expected:Int)throws {
    try Task.checkCancellation()
    let pi=ProcessInfo.processInfo
    try require(!pi.isLowPowerModeEnabled && pi.thermalState.rawValue==expected,"thermal")
}
struct BenchClip: Decodable {
    let id:String
    let file:String
    let frames:Int
    let sha256:String
    let lang:String
    func samples(_ root:URL)throws->[Float] {
        try require(!file.contains("/") && !file.contains("..") && frames<=560000 && frames>=320,"bad filename or frame count")
        let bytes=try Data(contentsOf:root.appendingPathComponent(file))
        let offset=file.hasSuffix(".pcm") ? 0:44
        try require(bytes.count==offset+frames*2 && hash(bytes)==sha256,"PCM digest")
        return bytes.dropFirst(offset).withUnsafeBytes { p in
            (0..<frames).map{Float(p.loadUnaligned(fromByteOffset:$0*2,as:Int16.self)) * (1/32768)}
        }
    }
}
struct Hypothesis {
    let end:Double
    let text:String
    let tokens:Int
    let bucket:String
    let words:[(String,Double,Double)]
    let note:String
    let cap:Bool
    let protocolPhase:String
    let ids:[Int]
    let probabilities:[Float]
    let stages:[String:Double]
    let ctc:[[Double]]
}
typealias Infer=([Float],String,Bool)throws->Hypothesis
func create(_ tag:String, root:URL)throws->Infer {
    let model=root.appendingPathComponent("data/model")
    if tag.first?.isLowercase==true {
        let runner=try Forward(tag,root:root)
        return runner.run
    }
    if tag=="A" {
        func url(_ name:String)->URL {model.appendingPathComponent(name+".mlmodelc",isDirectory:true)}
        let vocabulary=try Vocabulary(directory:model)
        let frontend=try Frontend(directory:model)
        let recognizer=try Recognizer(directory:model,encoderURL:url("CohereEncoder"),projectionURL:url("NanoCrossKV"),decoderURL:url("NanoDecoderStep"),boundaryURL:url("NanoBoundary"))
        return {samples,lang,timestamps in
            let prompt=try vocabulary.prompt(lang)
            let window=try Window(samples:samples.count)
            let mel=try frontend.features(samples,window:window)
            let (answer,heads)=try recognizer.decode(mel,window:window,prompt:prompt)
            let text=try vocabulary.transcript(answer.ids)
            let beforeAlignment=stamp()
            let alignment=timestamps ? recognizer.timer.align(heads,words:vocabulary.timing.targets(text,language:lang)) : nil
            let end=stamp()
            return Hypothesis(end:end,text:text.text,tokens:answer.ids.count,bucket:"\(window.slots/100)s",words:alignment?.words.map{($0.text,$0.start,$0.end)} ?? [],note:alignment?.warning ?? "",cap:answer.truncated,protocolPhase:alignment?.status.rawValue ?? "off",ids:answer.ids,probabilities:[],stages:["align":end-beforeAlignment],ctc:alignment?.words.map{[$0.ctc_start,$0.ctc_end]} ?? [])
        }
    }
    let variants = ["I":"hclip6_mixed_ane","J":"lin6_compact_ane","B":"int8_pure_ane","C":"hclip6_mixed_ane","D":"lin6_compact_ane"]
    guard tag.count == 1 && arms.contains(tag) else{ throw Failure("tag") }
    let variant=variants[tag] ?? "int8_pure_ane"
    let dir=root.appendingPathComponent("compare/pinned").appendingPathComponent(variant)
    if "BCD".contains(tag) {
        let runner=try CohereTranscriber(modelDirectory:dir,assetsDirectory:dir.appendingPathComponent("assets"),computeUnits:.cpuAndNeuralEngine)
        return {samples,lang,timestamps in
            let answer=try runner.transcribe(samples:samples,language:lang,mode:.verbatim,computeTimestamps:timestamps)
            let end=stamp()
            return Hypothesis(end:end,text:answer.text,tokens:answer.tokens.count,bucket:answer.bucket,words:answer.words.map{($0.text,$0.start,$0.end)},note:answer.alignmentError ?? "",cap:answer.tokens.count>=448,protocolPhase:timestamps ? "requested":"off",ids:answer.tokens,probabilities:answer.tokenProbs,stages:answer.timings,ctc:answer.words.map{[$0.ctcStart,$0.ctcEnd]})
        }
    }
    if tag=="R" {
        let runner=try RowTranscriber(modelDirectory:dir,assetsDirectory:dir.appendingPathComponent("assets"),computeUnits:.cpuAndNeuralEngine)
        return {samples,lang,timestamps in
            let answer=try runner.transcribe(samples:samples,language:lang,mode:.verbatim,computeTimestamps:timestamps)
            let end=stamp()
            return Hypothesis(end:end,text:answer.text,tokens:answer.tokens.count,bucket:answer.bucket,words:answer.words.map{($0.text,$0.start,$0.end)},note:answer.alignmentError ?? "",cap:answer.tokens.count>=448,protocolPhase:timestamps ? "requested":"off",ids:answer.tokens,probabilities:answer.tokenProbs,stages:answer.timings,ctc:answer.words.map{[$0.ctcStart,$0.ctcEnd]})
        }
    }
    let runner=try CombinedTranscriber(modelDirectory:dir,assetsDirectory:dir.appendingPathComponent("assets"),ctcRowsFile:model.appendingPathComponent("NanoCTC.bf16"),options:.init(tag),computeUnits:.cpuAndNeuralEngine)
    return {samples,lang,timestamps in
        let answer=try runner.transcribe(samples:samples,language:lang,mode:.verbatim,computeTimestamps:timestamps)
        let end=stamp()
        return Hypothesis(end:end,text:answer.text,tokens:answer.tokens.count,bucket:answer.bucket,words:answer.words.map{($0.text,$0.start,$0.end)},note:answer.alignmentError ?? "",cap:answer.tokens.count>=448,protocolPhase:timestamps ? "requested":"off",ids:answer.tokens,probabilities:answer.tokenProbs,stages:answer.timings,ctc:answer.words.map{[$0.ctcStart,$0.ctcEnd]})
    }
}
func execute(_ root:URL,_ tag:String,_ suite:String,_ thermal:Int,_ log:([String:Any])throws->Void) throws {
    if multiModes.contains(suite) || prefixModes.contains(suite) {
        return try frontier(root,tag,suite,thermal,log)
    }
    try require(tag.first?.isNumber != true,"disabled tag")
    let data=root.appendingPathComponent("data"), refs=root.appendingPathComponent("refs")
    let items=try JSONDecoder().decode([BenchClip].self,from:Data(contentsOf:data.appendingPathComponent("items.json")))
    let base=try items.map{ ($0,try $0.samples(data)) }
    try require(items.count==8,"8 comparable waveforms")
    try check(thermal)
    try log(["phase":"begin","mode":suite+tag,"tag":tag,"suite":suite,"status":try status()])
    let start=stamp()
    let inference=try create(tag,root:root)
    let load=stamp()-start
    try log(["phase":"load","seconds":load,"status":try status()])
    func run(_ phase:String,_ clip:BenchClip,_ pcm:[Float],_ align:Bool)throws {
        try check(thermal)
        firstClock = 0
        let c0=clock(), t=stamp()
        let x=try inference(pcm,clip.lang,align)
        let cpu=Double(clock()-c0)/Double(CLOCKS_PER_SEC)
        try require(firstClock>=t && firstClock<=x.end,"probe")
        let span=Double(clip.frames)/16000
        let words=x.words.map{ [$0.1,$0.2] }
        let ends=words.filter { $0[0]<0 || $0[1]<$0[0] || $0[1] > span+0.011 || !$0[0].isFinite || !$0[1].isFinite }.count
        let flips=zip(words,words.dropFirst()).filter { $0[0]>$1[0] }.count
        let probs=x.probabilities
        let ids=x.ids
        let wordLabels=x.words.map{$0.0}
        let probSha=probs.withUnsafeBytes {hash(Data($0))}
        let idsSha=ids.withUnsafeBytes {hash(Data($0))}
        let labelsSha=hash(try JSONEncoder().encode(wordLabels))
        try require(probs.allSatisfy{$0.isFinite && $0>=0 && $0<=1.000001} && (probs.count==x.tokens || probs.isEmpty && (tag=="A" || tag.first?.isLowercase==true)),"invalid probabilities")
        var row:[String:Any]=["stages":x.stages,"idsSha":idsSha,"probSha":probSha,"labelsSha":labelsSha,"phase":phase,"lang":clip.lang,"id":clip.id,"audio":span,"sha":clip.sha256,"seconds":x.end-t,"ttft":firstClock-t,"cpu":cpu,"text":x.text,"count":x.tokens,"bucket":x.bucket,"truncated":x.cap,"words":words,"status":try status(),"bounds":ends,"order":flips,"note":x.note,"alignment":x.protocolPhase]
        if phase.hasPrefix("pilot") || phase=="qa" || phase=="extra" || phase=="timing" || phase=="drift" || phase=="stress" || phase=="measured" {
            row["labels"]=wordLabels
            row["ctc"]=x.ctc
            row["prob"]=probs
        }
        try log(row)
    }
    guard let selected=parseMode(suite+tag), selected.0==suite else {throw Failure("suite")}
    let on=suite != "without"
    let second=suite.dropFirst()
    let number=Int(second)
    if number==nil || number==0 {
        for (clip,audio) in base { try autoreleasepool{try run("warm",clip,audio,on)} }
    }
    func trials(_ folder:URL,_ manifest:String,_ phase:String,_ times:Int=1)throws {
        let batch=try JSONDecoder().decode([BenchClip].self,from:Data(contentsOf:folder.appendingPathComponent(manifest)))
        for pass in 0..<times {
            for clip in (pass % 2 == 0 ? batch : Array(batch.reversed())) {
                try autoreleasepool {
                    try run(phase+(times>1 ? String(pass):""),clip,clip.samples(folder),true)
                }
            }
        }
    }
    let extra=root.appendingPathComponent("compare/twin/inputs")
    switch suite {
    case "bench","smoke","without":
        for (clip,audio) in base { try autoreleasepool{try run("measured",clip,audio,on)} }
        try log(["phase":"primary","status":try status()])
        if suite=="smoke" {
            for (clip,audio) in base { try autoreleasepool{try run("without",clip,audio,false)} }
        }
    case "corpus0","corpus1","corpus2","corpus3","corpus4","corpus5","corpus6","corpus7":
        let f=root.appendingPathComponent("compare/twin/search/inputs")
        try trials(f,"confirm"+suite.suffix(1)+".json","qa")
    case "lab","confirm","stressPilot","slim":
        let f=root.appendingPathComponent("compare/twin/search/inputs")
        if suite=="lab" || suite=="slim" {try trials(f,"pilot.json","pilot",suite=="lab" ? 2:1)}
        else if suite=="stressPilot"{try trials(f,"stressPilot.json","qa")}
        else {try trials(f,"confirm.json","qa")}
    case "quality":
        for i in 0...16 {try trials(refs,String(format:"qa%02d.json",i),"qa")}
    case "extra":
        for i in 0...19 {try trials(extra,String(format:"f%02d.json",i),"extra")}
    case "probe":
        try trials(root.appendingPathComponent("compare/probe"),"cases.json","probe",4)
    case "short":
        try trials(extra,"short.json","short",4)
    case "timing","drift","stress":
        try trials(extra,suite+".json",suite)
    default:
        if suite.hasPrefix("q") {try trials(refs,"qa"+second+".json","qa")}
        else {try trials(extra,suite+".json",suite.hasPrefix("h") ? "timing":"extra")}
    }
    try check(thermal)
    try log(["phase":"complete","status":try status()])
}
#if !os(iOS)
@main enum Side {
    static func main() {
        let a=CommandLine.arguments
        guard a.count==6, !FileManager.default.fileExists(atPath:a[4]), ["0","1"].contains(a[5]),
              FileManager.default.createFile(atPath:a[4],contents:nil),
              let f=FileHandle(forWritingAtPath:a[4]) else{exit(70)}
        func emit(_ row:[String:Any]) throws {
            var out=try JSONSerialization.data(withJSONObject:row,options:[.sortedKeys])
            out.append(10)
            try f.write(contentsOf:out)
        }
        do {
            try execute(URL(fileURLWithPath:a[1],isDirectory:true),a[2],a[3],Int(a[5])!,emit)
            try f.close()
        } catch {
            try? emit(["phase":"error","message":String(describing:error)])
            try? f.close()
            exit(1)
        }
    }
}
#endif
