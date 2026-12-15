// One build per platform, same audio bytes, loading and clock boundaries for all arms.
import Foundation
import Darwin
import PVoice
import PInference
import PSymphonics

private typealias PanelResult = (String,[(String,Double,Double)],Bool)
private typealias PanelCall = ([Float],String)async throws -> PanelResult
private func openPanel(_ root:URL,_ arm:String)async throws -> PanelCall {
    let d=root.appendingPathComponent("compare/twin/search/inputs/external/"+arm,isDirectory:true)
    switch arm {
    case "U":
        let fn=try VoiceRunner.open(d)
        return { x,l in try autoreleasepool {try fn(x,l)} }
    case "F":
        return try await InferenceRunner.open(d)
    case "S":
        let fn=try SymphonicsRunner.open(d)
        return { x,l in try autoreleasepool {try fn(x,l)} }
    case "A","V","B":
        #if os(iOS)
        let profile="x"
        #else
        let profile="b"
        #endif
        let fn=try create(arm=="V" ? profile : arm,root:root)
        return { x,l in
            try autoreleasepool {
                let r=try fn(x,l,true)
                return (r.text,r.words,r.cap || !r.note.isEmpty)
            }
        }
    default:throw Failure("unknown arm")
    }
}

func panelExecute(_ root:URL,_ arm:String,_ suite:String,_ thermal:Int,_ log:([String:Any])throws->Void)async throws {
    try require((0..<8).map({ "corpus"+String($0) }).contains(suite) && arm.count==1 && "AVBUFS".contains(arm),"mode")
    let folder=root.appendingPathComponent("compare/twin/search/inputs")
    let items=try JSONDecoder().decode([BenchClip].self,from:Data(contentsOf:folder.appendingPathComponent("confirm"+String(suite.suffix(1))+".json")))
    let base=try items.map{($0,try $0.samples(folder))}
    try require(base.count==28 && Set(items.map{$0.lang}).count==14,"inputs")
    func gate()throws {
        try check(thermal)
        #if os(iOS)
        try require(freeMemory()>256*1024*1024,"memory")
        #endif
    }
    try gate()
    try log(["phase":"begin","mode":suite+arm,"tag":arm,"status":try status()])
    let start=stamp()
    let transcribe=try await openPanel(root,arm)
    let load=stamp()-start
    try gate()
    try log(["phase":"load","seconds":load,"status":try status()])
    for phase in ["reference_test"] {
        for (clip,pcm) in base {
            try gate()
            firstClock=0
            typealias Observation = (PanelResult,Double,Double)
            let observed = try await withThrowingTaskGroup(of:Observation.self) { group -> Observation in
                group.addTask {
                    let c0=clock(),t=stamp()
                    let output=try await transcribe(pcm,clip.lang)
                    let elapsed=stamp()-t
                    let cpu=Double(clock()-c0)/Double(CLOCKS_PER_SEC)
                    return (output,elapsed,cpu)
                }
                guard let value=try await group.next() else {throw Failure("interrupted")}
                return value
            }
            let ((text,words,flag),elapsed,cpu)=observed
            try gate()
            let snap=try status()
            let valid=words.allSatisfy{ !$0.0.isEmpty && $0.1.isFinite && $0.2.isFinite && $0.1 >= 0 && $0.2>$0.1 && $0.2 <= Double(clip.frames)/16000+0.011 }
            let sorted=zip(words,words.dropFirst()).allSatisfy{ $0.0.2 <= $0.1.1+0.00001 }
            let wordHash=hash(try JSONEncoder().encode(words.map{$0.0}))
            let timeHash=hash(try JSONEncoder().encode(words.map{[$0.1,$0.2]}))
            let row:[String:Any]=["phase":phase,"id":clip.id,"lang":clip.lang,"sha":clip.sha256,"frames":clip.frames,
                "seconds":elapsed,"cpu":cpu,"transcript_local":text,"text":hash(Data(text.utf8)),"labels":wordHash,"times":timeHash,
                "missing":words.isEmpty,"words":words.count,"empty":text.trimmingCharacters(in:.whitespacesAndNewlines).isEmpty,
                "flag":flag,"valid":valid,"ordered":sorted,"status":snap]
            try log(row)
        }
    }
    try gate()
    try log(["phase":"complete","status":try status()])
}
