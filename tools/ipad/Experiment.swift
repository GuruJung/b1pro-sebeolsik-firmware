import UIKit

// Built only for the isolated experiment bundle. Window-level observation also
// sees events for which the text view isn't the first responder anymore.
final class ExperimentWindow: UIWindow {
    var observe: ((UIKey, Bool) -> Void)?
    var handlesEscape: (() -> Bool)?
    private var ownedEscape = false
    override func sendEvent(_ event: UIEvent) {
        if let event = event as? UIPressesEvent {
            for press in event.allPresses {
                if let k = press.key, [.began, .ended, .cancelled].contains(press.phase) {
                    let down = press.phase == .began
                    if k.keyCode.rawValue == 41 && down { ownedEscape = handlesEscape?() == true }
                    observe?(k, down)
                    // A sidebar dismisses itself. Do not deliver its Esc again
                    // to the newly focused shell. Editor events pass unchanged.
                    if k.keyCode.rawValue == 41 && ownedEscape {
                        if !down { ownedEscape = false }
                        if event.allPresses.count == 1 { return }
                    }
                }
            }
        }
        super.sendEvent(event)
    }
}

final class Experiment: NSObject, UITextViewDelegate {
    let window = ExperimentWindow(frame: UIScreen.main.bounds)
    let main = ProbeText(), side = ProbeText()
    let heading = UILabel(), progress = UILabel(), status = UILabel(), warning = UILabel()
    let panel = UIStackView()
    let folder = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    let session: String
    var trial = "", scene = "", lastMode = "", lastFocus = ""
    var events = [[String: Any]]()
    var dirty = true, closed = false, interrupted = false
    var active = false
    var lastWrite = 0.0
    var tick: Double { ProcessInfo.processInfo.systemUptime * 1000 }
    var focus: String { side.isFirstResponder ? "side" : main.isFirstResponder ? "main" : "none" }
    var language: String {
        let v = side.isFirstResponder ? side : main
        return v.isFirstResponder ? (v.textInputMode?.primaryLanguage ?? "?") : "?"
    }

    init(session: String) {
        self.session = session
        super.init()
        let root = UIViewController()
        root.view.backgroundColor = .systemGroupedBackground
        window.rootViewController = root
        let stack = UIStackView()
        stack.axis = .vertical
        stack.spacing = 15
        stack.translatesAutoresizingMaskIntoConstraints = false
        root.view.addSubview(stack)
        let safe = root.view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([
            stack.topAnchor.constraint(equalTo: safe.topAnchor, constant: 20),
            stack.leadingAnchor.constraint(equalTo: safe.leadingAnchor, constant: 24),
            stack.trailingAnchor.constraint(equalTo: safe.trailingAnchor, constant: -24)
        ])
        heading.font = .boldSystemFont(ofSize: 25)
        heading.text = "B1 Pro  /  IME 실험"
        status.font = .monospacedSystemFont(ofSize: 15, weight: .medium)
        warning.textColor = .systemOrange
        warning.numberOfLines = 2
        let row = UIStackView()
        row.spacing = 14
        row.distribution = .fillEqually
        for (v,label) in [(main,"Main Shell"), (side,"AI Chatting")] {
            let box = v === side ? panel : UIStackView()
            box.axis = .vertical
            box.spacing = 8
            let caption = UILabel()
            caption.text = label
            caption.font = .preferredFont(forTextStyle: .headline)
            v.accessibilityIdentifier = v === main ? "main" : "side"
            v.delegate = self
            v.autocorrectionType = .no
            v.autocapitalizationType = .none
            v.smartQuotesType = .no
            v.smartDashesType = .no
            v.font = .monospacedSystemFont(ofSize: 27, weight: .regular)
            v.heightAnchor.constraint(equalToConstant: 118).isActive = true
            v.layer.cornerRadius = 12
            box.addArrangedSubview(caption)
            box.addArrangedSubview(v)
            row.addArrangedSubview(box)
        }
        for v in [heading,progress,row,status,warning] { stack.addArrangedSubview(v) }
        window.handlesEscape = { [weak self] in self?.side.isFirstResponder == true }
        window.observe = { [weak self] key, down in self?.key(key, down) }
        let center = NotificationCenter.default
        center.addObserver(self, selector: #selector(modeChanged),
                           name: UITextInputMode.currentInputModeDidChangeNotification, object: nil)
        center.addObserver(self, selector: #selector(activation),
                           name: UIApplication.didBecomeActiveNotification, object: nil)
        center.addObserver(self, selector: #selector(deactivation),
                           name: UIApplication.willResignActiveNotification, object: nil)
        window.makeKeyAndVisible()
        let timer = Timer(timeInterval: 0.025, repeats: true) { [weak self] _ in self?.poll() }
        RunLoop.main.add(timer, forMode: .common)
    }

    func record(_ kind: String, _ code: Int = 0) {
        if events.count >= 160 { interrupted = true; return }
        events.append(["t":tick, "event":kind, "hid":code, "focus":focus, "mode":language,
                       "main":sample(main),"side":sample(side)])
        dirty = true
    }
    // Never export arbitrary text typed or pasted during a run.
    func sample(_ v: UITextView) -> String {
        let s = v.text ?? ""
        let safe = s.replacingOccurrences(of:"UIKeyInputEscape", with:"")
        if s.count > 96 || !safe.allSatisfy({ "rk가ㄱㅏ각ㅑ ".contains($0) }) {
            interrupted = true
            return "[redacted]"
        }
        return s
    }
    @objc func modeChanged() { record("mode-notification") }
    @objc func activation() { active = true; dirty = true }
    @objc func deactivation() { active = false; interrupted = true; publish() }
    func textViewDidBeginEditing(_ v: UITextView) { record("begin") }
    func textViewDidEndEditing(_ v: UITextView) { record("end") }
    func textViewDidChange(_ v: UITextView) { record("text") }

    func key(_ k: UIKey, _ down: Bool) {
        let hid = k.keyCode.rawValue
        // Keep only probe keys and system events seen during language changes.
        // Drop unexpected physical keys before writing a HID usage to disk.
        guard [3, 14, 21, 41, 44, 57, 144, 145, 224].contains(hid) else {
            interrupted = true
            dirty = true
            return
        }
        record(down ? "down" : "up", hid)
        guard down, hid == 41, side.isFirstResponder, scene.hasPrefix("sidebar-"),
              !closed else { return }
        closed = true
        side.resignFirstResponder()
        panel.isHidden = true
        record("closed")
        if scene == "sidebar-auto" {
            main.becomeFirstResponder()
        } else {
            let id = trial
            DispatchQueue.main.asyncAfter(deadline: .now() + 1) { [weak self] in
                guard let self, self.trial == id, self.active else { return }
                self.main.becomeFirstResponder()
                self.record("refocus")
            }
        }
    }

    func poll() {
        let url = folder.appendingPathComponent("command.json")
        if let data = try? Data(contentsOf: url),
           let cmd = try? JSONDecoder().decode([String:String].self, from:data),
           cmd["session"] == session, let id = cmd["trial"], trial != id,
           let next = cmd["scene"], ["editor","sidebar-auto","sidebar-refocus"].contains(next) {
            trial = id
            scene = next
            closed = false
            events.removeAll()
            window.endEditing(true)
            main.text = ""
            side.text = ""
            panel.isHidden = next == "editor"
            (panel.isHidden ? main : side).becomeFirstResponder()
            heading.text = "B1 Pro  /  " + scene
            progress.text = cmd["progress"]
            warning.text = cmd["warning"]
            events.removeAll()
            record("ready")
        }
        if lastMode != language || lastFocus != focus {
            lastMode = language
            lastFocus = focus
            record("state")
        }
        if dirty || tick - lastWrite > 240 { publish() }
    }
    func publish() {
        let a = sample(main), b = sample(side)
        let live = active && window.isKeyWindow && UIApplication.shared.applicationState == .active
        status.text = "IME \(language)    Focus \(focus)    HID \(events.last?["hid"] ?? 0)"
        let payload: [String:Any] = [
            "session":session, "trial":trial, "scene":scene, "pid":ProcessInfo.processInfo.processIdentifier,
            "active":live, "interrupted":interrupted, "focus":focus, "mode":language, "t":tick,
            "main":a, "side":b, "closed":closed, "events":events,
            "languages":UITextInputMode.activeInputModes.compactMap(\.primaryLanguage)
        ]
        do {
            try JSONSerialization.data(withJSONObject:payload).write(
                to:folder.appendingPathComponent("ime.json"),options:.atomic)
            dirty = false
            lastWrite = tick
        } catch { warning.text = error.localizedDescription }
    }
}
