// Opt-in, local test only. Never post globally or to the frontmost process.
import AppKit

func stop(_ reason: String) -> Never {
    FileHandle.standardError.write(Data(("Replay stopped: " + reason + "\n").utf8))
    exit(1)
}

struct Snapshot: Decodable {
    let pid: Int
    let focused: Bool
    let mode, actual: String
    let downs, shiftUsages: [Int]
    let shift: [Bool]
    let observed: [String]
}

guard CommandLine.arguments.count == 3, let pid = Int(CommandLine.arguments[2])
else { stop("expected probe folder and fresh PID") }
let file = URL(fileURLWithPath: CommandLine.arguments[1]).appendingPathComponent("replay.json")
func current() -> Snapshot? {
    guard let data = try? Data(contentsOf: file),
          let state = try? JSONDecoder().decode(Snapshot.self, from: data),
          state.pid == pid && state.focused else { return nil }
    return state
}

// Each token from the native Zephyr test is "modifiers:first-key-usage".
// Check the complete trace before posting even the first key.
let lines = try String(contentsOfFile: "build/hid/ON.log", encoding: .utf8)
    .split(separator: "\n").filter { $0.hasPrefix("DIGIT_ROW ") }
guard lines.count == 2 else { stop("expected two fresh HID rows") }
let digits = Array(31...39)
let rk = [21,14]
let row = rk + digits + rk
let expectedKeys = row + row
var reports = [(Int, Int)]()
for (side, line) in lines.enumerated() {
    let tokens = line.split(separator: " ")
    let mask = side == 0 ? 2 : 32
    let ends = ["0:21","0:0","0:14","0:0"]
    let held = digits.flatMap { ["\(mask):\($0)", "\(mask):0"] }
    let expected = ends + ["\(mask):0"] + held + ["0:0"] + ends
    guard tokens.count == expected.count + 2, tokens[1] == (side == 0 ? "225" : "229"),
          tokens.dropFirst(2).map(String.init) == expected else { stop("unexpected HID report") }
    for token in tokens.dropFirst(2) {
        let parts = token.split(separator: ":")
        reports.append((Int(parts[0])!,Int(parts[1])!))
    }
}

let apps = NSRunningApplication.runningApplications(withBundleIdentifier: "com.apple.dt.Devices")
guard apps.count == 1, let app = apps.first, AXIsProcessTrusted(), CGPreflightPostEventAccess()
else { stop("Device Hub and Mac accessibility access are required") }
func targetReady() -> Bool {
    var wins: CFTypeRef?
    let device = AXUIElementCreateApplication(app.processIdentifier)
    AXUIElementCopyAttributeValue(device,kAXWindowsAttribute as CFString,&wins)
    guard let list = wins as? [AXUIElement], list.count == 1 else { return false }
    var title: CFTypeRef?
    AXUIElementCopyAttributeValue(list[0],kAXTitleAttribute as CFString,&title)
    return (title as? String) == "B1Pro-IME-iPadOS26 – iPadOS 26.5"
        && app.isActive && !app.isTerminated && current()?.mode == "ko-KR"
}

for _ in 0..<40 {
    if targetReady() { break }
    usleep(100_000)
}
guard targetReady(), let initial = current(), initial.downs.isEmpty && initial.actual.isEmpty
else { stop("focus the dedicated iPadOS 26.5 window with a fresh Korean probe") }

let virtual: [Int:CGKeyCode] = [21:15,14:40,31:19,32:20,33:21,34:23,35:22,36:26,37:28,38:25,39:29]
func post(_ key:CGKeyCode, _ down:Bool, _ mods:Int, modifier:Bool = false) {
    guard let event = CGEvent(keyboardEventSource:nil, virtualKey:key, keyDown:down)
    else { stop("CGEvent unavailable") }
    if modifier { event.type = .flagsChanged }
    // CGEvent device-dependent flags distinguish left and right Shift.
    let side:UInt64 = mods == 32 ? 4 : 2
    event.flags = mods == 0 ? [] : [.maskShift, CGEventFlags(rawValue:side)]
    event.postToPid(app.processIdentifier)
    usleep(85_000)
}

var previous = (0,0)
for (mods,key) in reports {
    let (oldMods,oldKey) = previous
    if !targetReady() {
        if oldKey != 0 { post(virtual[oldKey]!,false,oldMods) }
        if oldMods != 0 { post(oldMods == 2 ? 56 : 60,false,0,modifier:true) }
        stop("test window lost focus")
    }
    if mods != oldMods {
        post(max(mods,oldMods) == 2 ? 56 : 60,mods != 0,mods,modifier:true)
    } else {
        post(virtual[max(key,oldKey)]!,key != 0,mods)
    }
    previous = (mods,key)
}
usleep(400_000)
guard let result = current() else { stop("no fresh observation") }
print("UIKit",result.actual,"Shift usages",result.shiftUsages)
let shifted = row.map { digits.contains($0) }
let goal = "가@#$%^&*()가"
guard result.mode == "ko-KR", result.actual == goal + goal,
      result.downs == expectedKeys, result.shift == shifted + shifted,
      result.observed.contains(goal), result.observed.last == result.actual
else { stop("UIKit text, usages or modifiers differ. Check Simulate Hardware Keyboard.") }
print("PASS: 26 key presses, Shift flags and Korean text. Simulated input only.")
if result.shiftUsages != [225,229] {
    print("UNVERIFIED: UIKit did not distinguish left and right Shift. Test on a physical iPad.")
}
