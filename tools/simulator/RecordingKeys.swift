// Filter new shortcuts, but always balance a key we already recorded.
struct RecordingKeys {
    private var held = Set<UInt8>()

    mutating func accept(_ usage: UInt8, down: Bool, shortcut: Bool) -> Bool {
        if !down { return held.remove(usage) != nil }
        guard !shortcut else { return false }
        return held.insert(usage).inserted
    }
}
