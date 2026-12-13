import UIKit

final class ProbeText: UITextView {
    var onKey: (UIKey, Bool) -> Void = { _,_ in }
    override var textInputMode: UITextInputMode? {
        if !ProcessInfo.processInfo.arguments.contains("--free-language"), let ko = UITextInputMode.activeInputModes.first(where: {
            $0.primaryLanguage?.hasPrefix("ko") == true
        }) { return ko }
        return super.textInputMode
    }
    override func pressesBegan(_ presses: Set<UIPress>, with event: UIPressesEvent?) {
        for p in presses { if let k = p.key { onKey(k, true) } }
        super.pressesBegan(presses, with: event)
    }
    override func pressesEnded(_ presses: Set<UIPress>, with event: UIPressesEvent?) {
        for p in presses { if let k = p.key { onKey(k, false) } }
        super.pressesEnded(presses, with: event)
    }
}

@main final class Probe: UIResponder, UIApplicationDelegate, UITextViewDelegate {
    var window: UIWindow?
    let field = ProbeText()
    let status = UILabel()
    let history = UITextView()
    let goal = UILabel()
    let diagnostic = ProcessInfo.processInfo.arguments.contains("--diagnostic")
    lazy var cases = diagnostic ? [("Rk", "까"), ("rkqt + Backspace", "갑"), ("Caps, r, Caps, r", "rㄱ")] : [("rk", "가"), ("rkrrk", "각가"), ("rkRk", "가까"),
                 ("rkqt", "값"), ("gksrmf", "한글"), ("dlTek", "있다"),
                 ("djqtek", "없다"), ("gkrry", "학교"), ("2026", "2026")]
    var index = 0
    var lines = [String]()
    var down = [Int]()
    var shift = [Bool]()
    var results = [[String:Any]]()
    var observed = [String]()
    var folder: URL { FileManager.default.urls(for: .documentDirectory, in:.userDomainMask)[0] }
    func application(_ application: UIApplication, didFinishLaunchingWithOptions options: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        let root = UIViewController()
        let w = UIWindow(frame: UIScreen.main.bounds)
        window = w
        root.view.backgroundColor = .systemGroupedBackground
        let title = UILabel()
        title.text = "B1 Pro   /   두벌식 입력 검사"
        title.font = .systemFont(ofSize: 32, weight: .bold)
        goal.font = .monospacedSystemFont(ofSize: 24, weight: .medium)
        status.numberOfLines = 0
        status.textColor = .secondaryLabel
        field.font = .systemFont(ofSize: 34)
        field.delegate = self
        field.accessibilityIdentifier = "probe"
        field.autocorrectionType = .no
        field.autocapitalizationType = .none
        field.smartQuotesType = .no
        field.smartDashesType = .no
        field.layer.cornerRadius = 16
        field.heightAnchor.constraint(equalToConstant: 96).isActive = true
        history.isEditable = false
        history.backgroundColor = .clear
        history.font = .monospacedSystemFont(ofSize: 14, weight: .regular)
        field.onKey = { [weak self] key, pressed in
            guard let self else { return }
            let code = key.keyCode.rawValue
            self.log("\(pressed ? "↓" : "↑") HID \(code)  mods \(key.modifierFlags.rawValue)")
            if pressed && !(224...231).contains(code) {
                self.down.append(code)
                self.shift.append(key.modifierFlags.contains(.shift))
            }
        }
        let buttons = UIStackView()
        buttons.spacing = 14
        for (n, text) in ["결과 저장 · 다음", "다시 입력", "기록 내보내기"].enumerated() {
            var config = UIButton.Configuration.tinted()
            config.title = text
            let button = UIButton(configuration: config, primaryAction: UIAction { [weak self] _ in
                guard let self else {return}
                if n == 0 {self.next()}
                if n == 1 {self.reset()}
                if n == 2 {
                    let panel = UIActivityViewController(activityItems: [self.folder.appendingPathComponent(self.diagnostic ? "extra.json" : "results.json")], applicationActivities: nil)
                    panel.popoverPresentationController?.sourceView = self.field
                    root.present(panel, animated:true)
                }
            })
            buttons.addArrangedSubview(button)
        }
        let stack = UIStackView(arrangedSubviews:[title,goal,field,status,buttons,history])
        stack.axis = .vertical
        stack.spacing = 18
        stack.translatesAutoresizingMaskIntoConstraints = false
        root.view.addSubview(stack)
        let guide = root.view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([
            stack.leadingAnchor.constraint(equalTo:guide.leadingAnchor,constant:36),
            stack.trailingAnchor.constraint(equalTo:guide.trailingAnchor,constant:-36),
            stack.topAnchor.constraint(equalTo:guide.topAnchor,constant:32),
            stack.bottomAnchor.constraint(equalTo:guide.bottomAnchor,constant:-16)])
        w.rootViewController = root
        w.makeKeyAndVisible()
        reset()
        save("ready.json", ["pid":ProcessInfo.processInfo.processIdentifier,"os":UIDevice.current.systemVersion, "languages": UITextInputMode.activeInputModes.compactMap(\.primaryLanguage)])
        return true
    }
    func log(_ text:String) {
        lines.append(String(format:"%.3f  ",ProcessInfo.processInfo.systemUptime) + text)
        history.text = lines.suffix(80).joined(separator:"\n")
        history.scrollRangeToVisible(NSRange(location:history.text.utf16.count,length:0))
    }
    func reset() {
        field.text = ""
        lines = []; down = []; shift = []; observed = []
        history.text = ""
        goal.text = "\(index+1) / \(cases.count)     \(cases[index].0)    →    \(cases[index].1)"
        field.becomeFirstResponder()
        textViewDidChange(field)
    }
    func textViewDidChange(_ textView:UITextView) {
        let preedit = field.markedTextRange.flatMap {field.text(in:$0)} ?? ""
        let text = field.text ?? ""
        let mode = field.textInputMode?.primaryLanguage ?? "?"
        status.text = "\(mode)   ·   조합 중 [\(preedit)]   ·   \(text == cases[index].1 ? "일치" : "입력 대기")"
        observed.append(text)
        log("text [\(text)]  marked [\(preedit)]")
    }
    func save(_ name:String,_ value:Any) {
        do {
            let bytes = try JSONSerialization.data(withJSONObject:value,options:[.prettyPrinted,.sortedKeys])
            try bytes.write(to:folder.appendingPathComponent(name),options:.atomic)
        } catch { status.text = error.localizedDescription }
    }
    func next() {
        results.append(["keys":cases[index].0, "actual":field.text ?? "", "downs":down, "shift":shift,
                        "observed":observed, "log":lines, "mode":field.textInputMode?.primaryLanguage ?? "?"])
        save(diagnostic ? "extra.json" : "results.json",results)
        index = (index+1) % cases.count
        reset()
    }
}
