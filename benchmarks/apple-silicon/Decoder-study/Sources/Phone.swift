#if os(iOS)
import Foundation
#if os(iOS)
import UIKit
#endif
final class StopReason: @unchecked Sendable {
    private var reason = ""
    private let lock=NSLock()
    func note(_ v:String) {
        lock.lock(); defer {lock.unlock()}
        if reason.isEmpty {reason=v}
    }
    func value()->String {
        lock.lock(); defer {lock.unlock()}
        return reason
    }
}
private let whyStopped=StopReason()
func runTrial(_ run:String, _ mode:String, _ root:URL, _ log:URL, _ completion:(String)->Void) {
    var rows=[[String:Any]]()
    func record(_ item:[String:Any]) throws {
        var row=item
        row["run"]=run
        rows.append(row)
        if row["phase"] as? String=="complete" || row["phase"] as? String=="error" || rows.count==1 {
            var blob=Data()
            for evt in rows {
                blob.append(try JSONSerialization.data(withJSONObject:evt,options:[.sortedKeys]))
                blob.append(0x0a)
            }
            try blob.write(to:log,options:.atomic)
        }
    }
    do {
        guard let (suite,arm) = parseMode(mode) else {throw Failure("invalid mode")}
        try execute(root,arm,suite,0,record)
        completion("Finished")
    } catch {
        try? record(["phase":"error","message":String(describing:error),"stopReason":whyStopped.value(),"status":(try? status()) ?? [:]])
        completion("Stopped")
    }
}
#if os(iOS)
import SwiftUI

@MainActor final class Runner: ObservableObject {
    @Published var status="Offline performance lab"
    var started=false
    var active:Task<String,Never>?
    func start() {
        guard !started, UIApplication.shared.applicationState == .active else {return}
        let args=ProcessInfo.processInfo.arguments
        guard let i=args.firstIndex(of:"--wn-bench"),args.count>i+2,
              let id=UUID(uuidString:args[i+1])?.uuidString,
              parseMode(args[i+2]) != nil else {return}
        let mode=args[i+2]
        let file=FileManager.default.urls(for:.documentDirectory,in:.userDomainMask)[0].appendingPathComponent("wn610-"+id+".jsonl")
        guard !FileManager.default.fileExists(atPath:file.path) else {return}
        started=true
        UIApplication.shared.isIdleTimerDisabled=true
        status="Testing public speech\nNo microphone access"
        let root=Bundle.main.bundleURL
        let task = Task.detached(priority:.userInitiated) {
            try? await Task.sleep(nanoseconds:1_000_000_000)
            var end="Stopped"
            runTrial(id,mode,root,file){end=$0}
            return end
        }
        active=task
        Task { [weak self] in
            let end=await task.value
            UIApplication.shared.isIdleTimerDisabled=false
            self?.status=end
            self?.active=nil
        }
    }
    func cancel(_ why:String){
        guard active != nil else {return}
        whyStopped.note(why)
        active?.cancel()
        UIApplication.shared.isIdleTimerDisabled=false
    }
}
@main
struct LabApp:App {
    @StateObject private var lab=Runner()
    @Environment(\.scenePhase) private var scenePhase
    var body: some Scene {
        WindowGroup {
            VStack(spacing:16) {
                Text("Whisper Notes").font(.headline)
                Text(lab.status).font(.subheadline).multilineTextAlignment(.center)
                Button("Stop"){lab.cancel("user")}
            }.frame(maxWidth:.infinity,maxHeight:.infinity)
            .preferredColorScheme(.dark)
            .onAppear{lab.start()}
            .onChange(of:scenePhase){_,phase in
                if phase == .active {lab.start()} else {lab.cancel("scene")}
            }
            .onReceive(NotificationCenter.default.publisher(for:UIApplication.didReceiveMemoryWarningNotification)) { _ in lab.cancel("memory") }
        }
    }
}
#endif
#endif
