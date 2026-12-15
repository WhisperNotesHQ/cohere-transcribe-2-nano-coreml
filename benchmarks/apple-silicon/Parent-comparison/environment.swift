// Standalone macOS sampler. One JSON object per line. No subprocess or model access.
// VM counters are pages. Differences cover exactly the two adjacent samples.
// Missing data (including the initial differences) is JSON null, never a fabricated zero.
import Darwin
import Foundation

private func jsonValue<T>(_ value: T?) -> Any {
    if let value = value { return value }
    return NSNull()
}

private func cpuSnapshot(_ host: host_t) -> host_cpu_load_info_data_t? {
    var value = host_cpu_load_info_data_t()
    let words = MemoryLayout<host_cpu_load_info_data_t>.size / MemoryLayout<integer_t>.stride
    var count = mach_msg_type_number_t(words)
    let status = withUnsafeMutablePointer(to: &value) { ptr in
        ptr.withMemoryRebound(to: integer_t.self, capacity: words) {
            host_statistics(host, host_flavor_t(HOST_CPU_LOAD_INFO), $0, &count)
        }
    }
    guard status == KERN_SUCCESS, Int(count) == words else { return nil }
    return value
}

private func vmSnapshot(_ host: host_t) -> vm_statistics64_data_t? {
    var value = vm_statistics64_data_t()
    let words = MemoryLayout<vm_statistics64_data_t>.size / MemoryLayout<integer_t>.stride
    var count = mach_msg_type_number_t(words)
    let status = withUnsafeMutablePointer(to: &value) { ptr in
        ptr.withMemoryRebound(to: integer_t.self, capacity: words) {
            host_statistics64(host, host_flavor_t(HOST_VM_INFO64), $0, &count)
        }
    }
    // Darwin HOST_VM_INFO64_REV1 ends at total_uncompressed_pages_in_compressor.
    // Newer SDKs append fields. Accept older kernels returning just the valid prefix.
    let requiredWords = 38
    guard status == KERN_SUCCESS, Int(count) >= requiredWords else { return nil }
    return value
}

private func idlePercent(_ previous: host_cpu_load_info_data_t?,
                         _ current: host_cpu_load_info_data_t?) -> Double? {
    guard let a = previous?.cpu_ticks, let b = current?.cpu_ticks else { return nil }
    // Darwin CPU_STATE order: user, system, idle, nice. Each counter is UInt32.
    let idle = UInt64(b.2 &- a.2)
    let busy = UInt64(b.0 &- a.0) + UInt64(b.1 &- a.1) + UInt64(b.3 &- a.3)
    guard idle + busy > 0 else { return nil }
    return 100 * Double(idle) / Double(idle + busy)
}

private func pressureLevel() -> Int32? {
    var value: Int32 = 0
    var length = MemoryLayout<Int32>.size
    guard sysctlbyname("kern.memorystatus_vm_pressure_level", &value, &length, nil, 0) == 0,
          length == MemoryLayout<Int32>.size else { return nil }
    return value
}

private func loadOneMinute() -> Double? {
    var value = 0.0
    guard getloadavg(&value, 1) == 1, value.isFinite else { return nil }
    return value
}

private func sampleEnvironment() {
    let process = ProcessInfo.processInfo
    let host = mach_host_self() // Acquire a single send right for the entire process.
    let pageBytes = Int(getpagesize())
    let timestamp = ISO8601DateFormatter()
    timestamp.timeZone = TimeZone(secondsFromGMT: 0)
    timestamp.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
    var priorCPU: host_cpu_load_info_data_t?
    var priorVM: vm_statistics64_data_t?
    var priorTime: TimeInterval?
    var sequence: UInt64 = 0
    var deadline = process.systemUptime
    while true {
        let remaining = deadline - process.systemUptime
        if remaining > 0 {
            Thread.sleep(forTimeInterval: remaining)
            continue
        }
        autoreleasepool {
            let time = process.systemUptime
            let wall = Date()
            let cpu = cpuSnapshot(host)
            let vm = vmSnapshot(host)
            var row: [String: Any] = [
                "seq": sequence, "uptime_s": time, "utc": timestamp.string(from: wall),
                "interval_s": jsonValue(priorTime.map { time - $0 }),
                "idle_pct": jsonValue(idlePercent(priorCPU, cpu)),
                "load1": jsonValue(loadOneMinute()),
                "thermal": process.thermalState.rawValue, "pressure_level": jsonValue(pressureLevel()),
                "page_bytes": pageBytes,
                "compressor_pages": jsonValue(vm?.compressor_page_count),
                "compressed_MiB": jsonValue(vm.map { Double($0.compressor_page_count) * Double(pageBytes) / 1048576 }),
                "uncompressed_pages_in_compressor": jsonValue(vm?.total_uncompressed_pages_in_compressor)
            ]
            if #available(macOS 12.0, *) {
                row["lowPower"] = process.isLowPowerModeEnabled
            } else {
                row["lowPower"] = NSNull()
            }
            func counter(_ name: String, _ value: UInt64?, _ previous: UInt64?) {
                row[name] = jsonValue(value)
                if let v = value, let p = previous, v >= p {
                    row[name + "_delta"] = v - p
                } else {
                    row[name + "_delta"] = NSNull()
                }
            }
            counter("pageins", vm?.pageins, priorVM?.pageins)
            counter("pageouts", vm?.pageouts, priorVM?.pageouts)
            counter("swapins", vm?.swapins, priorVM?.swapins)
            counter("swapouts", vm?.swapouts, priorVM?.swapouts)
            counter("compressions", vm?.compressions, priorVM?.compressions)
            counter("decompressions", vm?.decompressions, priorVM?.decompressions)

            guard let data = try? JSONSerialization.data(withJSONObject: row) else { exit(1) }
            // puts appends one LF. Flush immediately even if stdout is redirected to a pipe.
            guard puts(String(decoding: data, as: UTF8.self)) >= 0, fflush(stdout) == 0 else { exit(1) }
            priorTime = time
            priorCPU = cpu
            priorVM = vm
            sequence &+= 1
        }
        // Anchor to uptime, not wall time. Skip missed samples after stalls instead of bursts.
        let now = process.systemUptime
        deadline = now - deadline > 0.05 ? now + 1 : deadline + 1
    }
}

sampleEnvironment()
