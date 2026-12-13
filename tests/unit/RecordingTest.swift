@main struct RecordingTest {
    static func main() {
        var keys = RecordingKeys()
        precondition(keys.accept(9, down:true, shortcut:false))
        precondition(keys.accept(9, down:false, shortcut:true))
        precondition(keys.accept(9, down:true, shortcut:false))
        precondition(keys.accept(9, down:false, shortcut:false))
        precondition(!keys.accept(9, down:true, shortcut:true))
        precondition(!keys.accept(9, down:false, shortcut:false))
        print("Mac modifier overlap passed")
    }
}
