import AppKit

func fail(_ message: String) -> Never {
    FileHandle.standardError.write(Data((message + "\n").utf8))
    exit(1)
}
struct State: Decodable {
    let session, trial, focus, scene: String
    let pid: Int
    let active, interrupted, closed: Bool
}
let args = CommandLine.arguments
guard args.count == 4, let pid = Int(args[2]), pid > 0, UUID(uuidString:args[3]) != nil
else { fail("expected probe folder, PID and session") }
let state = URL(fileURLWithPath:args[1]).appendingPathComponent("ime.json")
let apps = NSRunningApplication.runningApplications(withBundleIdentifier:"com.apple.dt.Devices")
guard apps.count == 1, let hub = apps.first, AXIsProcessTrusted(), CGPreflightPostEventAccess()
else { fail("Device Hub or event access unavailable") }
let ax = AXUIElementCreateApplication(hub.processIdentifier)
func ready(_ trial:String, afterEscape: Bool = false) -> Bool {
    guard hub.isActive, !hub.isTerminated else { fail("Device Hub inactive") }
    var wins: CFTypeRef?, title: CFTypeRef?
    AXUIElementCopyAttributeValue(ax,kAXWindowsAttribute as CFString,&wins)
    guard let arr = wins as? [AXUIElement], arr.count == 1 else { fail("unexpected window count") }
    AXUIElementCopyAttributeValue(arr[0],kAXTitleAttribute as CFString,&title)
    guard title as? String == "B1Pro-IME-iPadOS26 – iPadOS 26.5",
          let file = try? FileManager.default.attributesOfItem(atPath:state.path),
          let date = file[.modificationDate] as? Date else { fail("unexpected title or no state") }
    guard abs(date.timeIntervalSinceNow) < 1 else { fail("stale heartbeat \(date.timeIntervalSinceNow)") }
    guard
          let data = try? Data(contentsOf:state),
          let s = try? JSONDecoder().decode(State.self, from:data),
          s.session == args[3], s.pid == pid, s.trial == trial, s.active, !s.interrupted
          else { fail("inactive or changed probe") }
    return ["main","side"].contains(s.focus) ||
        (afterEscape && s.focus == "none" && (s.scene == "editor" || s.closed))
}

// This intentionally has no arbitrary key or destination interface.
struct Request: Decodable {
    let trial: String
    let keys: [String]
    let delay: Int
}
let vk: [String:CGKeyCode] = ["r":15,"k":40,"space":49,"esc":53,"eisu":102,
                              "kana":104,"caps":57,"control-space":49,"globe":63]
func emit(_ key:String,_ down:Bool) -> Double {
    guard let code = vk[key], let e = CGEvent(keyboardEventSource:nil,virtualKey:code,keyDown:down)
    else { fail("event unavailable") }
    e.flags = []
    if key == "globe" {
        e.type = .flagsChanged
        e.flags = down ? .maskSecondaryFn : []
    }
    if key == "caps" {
        e.type = .flagsChanged
        e.flags = down ? .maskAlphaShift : []
    }
    if key == "control-space" { e.flags = [.maskControl,CGEventFlags(rawValue:1)] }
    if key == "control-space" && down { control(true) }
    let t = ProcessInfo.processInfo.systemUptime * 1000
    e.postToPid(hub.processIdentifier)
    if key == "control-space" && !down { control(false) }
    return t
}
func control(_ down: Bool) {
    guard let e = CGEvent(keyboardEventSource:nil,virtualKey:59,keyDown:down)
    else { fail("control unavailable") }
    e.type = .flagsChanged
    e.flags = down ? [.maskControl,CGEventFlags(rawValue:1)] : []
    e.postToPid(hub.processIdentifier)
}
func run(_ line:String) {
    guard let q = try? JSONDecoder().decode(Request.self,from:Data(line.utf8)),
          UUID(uuidString:q.trial) != nil, (1...2).contains(q.keys.count),
          q.keys.allSatisfy({ vk[$0] != nil }), [0,10,30,50,100,200,500].contains(q.delay)
          else { fail("bad key sequence") }
    var events = [[String:Any]]()
    for (i,key) in q.keys.enumerated() {
        if i > 0 && q.delay > 0 { usleep(useconds_t(q.delay * 1000)) }
        guard ready(q.trial, afterEscape: i > 0 && q.keys[0] == "esc") else { fail("target lost before " + key) }
        let down = emit(key,true)
        usleep(10_000)
        // Release only to the same live process, even on interruption.
        guard !hub.isTerminated else { fail("Device Hub exited") }
        let up = emit(key,false)
        events.append(["key":key,"down":down,"up":up])
    }
    guard ready(q.trial, afterEscape: q.keys.contains("esc")) else { fail("target changed during sequence") }
    guard let data = try? JSONSerialization.data(withJSONObject:events) else { fail("event log") }
    FileHandle.standardOutput.write(data + Data([10]))
}
while let line = readLine() { autoreleasepool { run(line) } }
