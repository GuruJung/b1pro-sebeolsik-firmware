import SwiftUI
import AppKit
import UniformTypeIdentifiers

struct Stroke: Codable {
    let usage: UInt8
    let mods: UInt8
    let down: Bool
    let time: Int64
}

@MainActor final class Session: ObservableObject {
    @Published var strokes: [Stroke] = []
    @Published var recording = false
    @Published var source = ""
    @Published var target = ""
    @Published var expected = ""
    @Published var actual = ""
    @Published var pending = false
    @Published var modifiers: UInt8 = 0
    @Published var saved = ""
    private var held = RecordingKeys()
    private var monitor: Any?
    private var start = 0.0
    private var engine = sebeol_state()
    private var timer: Task<Void,Never>?
    private let usages: [UInt16:UInt8] = [
        0:4,1:22,2:7,3:9,4:11,5:10,6:29,7:27,8:6,9:25,11:5,
        12:20,13:26,14:8,15:21,16:28,17:23,18:30,19:31,20:32,21:33,
        22:35,23:34,24:46,25:38,26:36,27:45,28:37,29:39,30:48,
        31:18,32:24,33:47,34:12,35:19,37:15,38:13,39:52,40:14,
        41:51,42:49,43:54,44:56,45:17,46:16,47:55,49:44,50:53,51:42]
    func listen() {
        guard monitor == nil else { return }
        monitor = NSEvent.addLocalMonitorForEvents(matching:[.keyDown,.keyUp]) { [weak self] e in
            guard let self, self.recording, e.window?.isKeyWindow==true,
                  e.window?.title == "B1 Pro · 390",
                  let u = self.usages[e.keyCode] else {return e}
            let shortcut = !e.modifierFlags.intersection([.command,.control,.option]).isEmpty
            if e.isARepeat { return shortcut ? e : nil }
            guard self.held.accept(u,down:e.type == .keyDown,shortcut:shortcut) else {return e}
            do {
                let key = Stroke(usage:u,mods:e.modifierFlags.contains(.shift) ? 2 : 0,
                                 down:e.type == .keyDown,time:Int64((e.timestamp-self.start)*1000))
                self.strokes.append(key)
                self.process(key)
            }
            return nil
        }
    }
    func reset() {
        timer?.cancel()
        held = RecordingKeys()
        engine = sebeol_state()
        sebeol_set_mode(&engine,CONVERT_KO)
        source=""; target=""; actual=""; expected=""; saved=""; modifiers=0; pending=false
    }
    func toggle() {
        recording.toggle()
        if recording {
            strokes=[]; reset(); start=ProcessInfo.processInfo.systemUptime
        } else { finish() }
    }
    func compose(_ raw:String, _ layout:String) -> String {
        guard let ic = hangul_ic_new(layout) else {return "입력기 오류"}
        defer { hangul_ic_delete(ic) }
        hangul_ic_set_option(ic,0,false)
        hangul_ic_set_option(ic,1,false)
        hangul_ic_set_option(ic,2,true)
        var out = ""
        func add(_ p:UnsafePointer<UInt32>?) {
            guard let p else {return}
            var i=0
            while p[i] != 0 {
                if let u=UnicodeScalar(p[i]) {out.unicodeScalars.append(u)}
                i+=1
            }
        }
        for ch in raw.utf8 {
            if ch == 8 {
                if !hangul_ic_backspace(ic) && !out.isEmpty {out.removeLast()}
                continue
            }
            let ok=hangul_ic_process(ic,Int32(ch))
            add(hangul_ic_get_commit_string(ic))
            if !ok {out.unicodeScalars.append(UnicodeScalar(ch))}
        }
        add(hangul_ic_flush(ic))
        return out
    }
    func render(_ o:sebeol_output) {
        var keys=o.taps
        withUnsafeBytes(of:&keys) { bytes in
            for k in bytes.bindMemory(to:sebeol_tap.self).prefix(Int(o.count)) {
                let c=sebeol_ascii(k.usage,k.shift)
                if c>0 {target.unicodeScalars.append(UnicodeScalar(UInt8(c)))}
            }
        }
        pending=engine.pending != 0
        expected=compose(source,"39")
        actual=compose(target,"2")
    }
    func finish() {timer?.cancel(); let o=sebeol_flush(&engine);render(o)}
    func process(_ e:Stroke) {
        modifiers=e.mods
        let o=sebeol_process(&engine,sebeol_input(usage:e.usage,mods:e.mods,down:e.down,
                                                 action:TYPE_KEY,timestamp:e.time))
        guard e.down else {return}
        let c=sebeol_ascii(e.usage,e.mods != 0)
        if e.usage==42 {source.append("\u{8}")}
        else if c>0 {source.unicodeScalars.append(UnicodeScalar(UInt8(c)))}
        render(o)
        if !o.consume {
            if e.usage==42 {target.append("\u{8}")}
            else if c>0 {target.unicodeScalars.append(UnicodeScalar(UInt8(c)))}
            actual=compose(target,"2")
        }
        if recording && strokes.count >= 4096 {toggle(); saved="기록 한도 4096개"; return}
        if recording && pending {
            timer?.cancel()
            timer=Task {try? await Task.sleep(nanoseconds:400_000_000);if !Task.isCancelled {finish()}}
        }
    }
    func replay() {
        reset()
        var last:Int64=0
        for e in strokes {
            if pending && e.time-last>=400 {finish()}
            if e.down {last=e.time}
            process(e)
        }
        finish()
    }
    func loadTest() {
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [.json]
        if panel.runModal() == .OK, let url=panel.url {
            do {
                let events = try JSONDecoder().decode([Stroke].self,from:Data(contentsOf:url))
                guard events.count <= 4096, events.allSatisfy({ $0.time >= 0 }) else {
                    saved="기록의 길이나 시각을 확인하세요"
                    return
                }
                strokes=events
                replay()
                saved=url.lastPathComponent
            } catch {saved=error.localizedDescription}
        }
    }
    func save() {
        let panel=NSSavePanel()
        panel.allowedContentTypes=[.json]
        panel.nameFieldStringValue="390-test.json"
        if panel.runModal() == .OK, let url=panel.url {
            do {try JSONEncoder().encode(strokes).write(to:url,options:.atomic);saved=url.lastPathComponent}
            catch {saved=error.localizedDescription}
        }
    }
}

@main struct Lab: App {
    @StateObject var lab=Session()
    var body: some Scene {
        Window("B1 Pro · 390", id:"test") {
            VStack(alignment:.leading, spacing:20) {
                HStack {
                    Text("세벌식 390").font(.largeTitle.bold())
                    Spacer()
                    Text(lab.pending ? "입력 대기" : lab.source.isEmpty ? "준비" :
                         lab.expected==lab.actual ? "일치" : "다름")
                        .foregroundStyle(lab.expected==lab.actual ? Color.teal : Color.orange)
                }
                Text("이 창에서 기록을 시작한 동안만 키 위치와 시각을 수집합니다.")
                    .foregroundStyle(.secondary)
                Grid(alignment:.leading,horizontalSpacing:28,verticalSpacing:15) {
                    row("390 입력", lab.source)
                    row("참조 결과", lab.expected)
                    Divider()
                    row("두벌식 출력", lab.target)
                    row("변환 결과", lab.actual)
                }.padding(22).background(.quaternary,in:RoundedRectangle(cornerRadius:16))
                Text("이벤트 \(lab.strokes.count)     Shift \(lab.modifiers==0 ? "해제" : "적용")     \(lab.saved)")
                    .foregroundStyle(.secondary)
                HStack {
                    Button(lab.recording ? "기록 종료" : "새 기록 시작"){lab.toggle()}.buttonStyle(.borderedProminent)
                    Button("재생"){lab.replay()}.disabled(lab.recording || lab.strokes.isEmpty)
                    Button("열기"){lab.loadTest()}.disabled(lab.recording)
                    Button("테스트 저장"){lab.save()}.disabled(lab.recording || lab.strokes.isEmpty)
                    Spacer()
                    Button("초기화"){lab.strokes=[];lab.reset()}.disabled(lab.recording)
                }
            }.padding(32).frame(minWidth:620,minHeight:410).onAppear{NSApp.setActivationPolicy(.regular);NSApp.activate();lab.listen()}
            .onReceive(NotificationCenter.default.publisher(for:NSWindow.didResignKeyNotification)){
                _ in if lab.recording {lab.toggle()}
            }
        }
    }
    func row(_ name:String,_ value:String) -> some View {
        GridRow {
            Text(name).foregroundStyle(.secondary)
            Text(value.isEmpty ? "—" : value.replacingOccurrences(of:"\u{8}",with:"⌫"))
                .font(.system(size:21,design:.monospaced)).lineLimit(2).truncationMode(.head)
                .frame(maxWidth:.infinity,alignment:.leading)
        }
    }
}
