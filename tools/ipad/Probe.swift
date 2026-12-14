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
    #if IME_EXPERIMENT
    var experiment: Experiment?
    #endif
    let field = ProbeText()
    let status = UILabel()
    let history = UITextView()
    let buttons = UIStackView()
    let goal = UILabel()
    let replay = ProcessInfo.processInfo.arguments.contains("--replay")
    let physicalShift = ProcessInfo.processInfo.arguments.contains("--physical-shift")
    var resultsFile: String {
        if physicalShift { return "physical-shift-\(ProcessInfo.processInfo.processIdentifier).json" }
        return diagnostic ? "extra.json" : "results.json"
    }
    var shiftUsages = [Int]()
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
        #if IME_EXPERIMENT
        let args = ProcessInfo.processInfo.arguments
        guard args.contains("--free-language"), let id = args.last, UUID(uuidString: id) != nil else { return false }
        experiment = Experiment(session: id)
        window = experiment?.window
        return true
        #else
        if replay {
            let row = "가@#$%^&*()가"
            cases = [("HID replay / L + R", row + row)]
        }
        if physicalShift {
            let row = "가@#$%^&*()"
            cases = [("390   kf   +   왼쪽 Shift로 234567890", row),
                     ("390   kf   +   오른쪽 Shift로 234567890", row),
                     ("Native   rk   +   오른쪽 Shift로 234567890", row)]
        }
        let root = UIViewController()
        let w = UIWindow(frame: UIScreen.main.bounds)
        window = w
        root.view.backgroundColor = .systemGroupedBackground
        let title = UILabel()
        title.text = physicalShift ? "B1 Pro   /   실물 Shift 비교" : "B1 Pro   /   두벌식 입력 검사"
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
            if pressed && (code == 225 || code == 229) { self.shiftUsages.append(code) }
            if pressed && !(224...231).contains(code) {
                self.down.append(code)
                self.shift.append(key.modifierFlags.contains(.shift))
                self.snapshot()
            }
        }
        let guideText = UILabel()
        guideText.isHidden = !physicalShift
        guideText.numberOfLines = 0
        guideText.textColor = .secondaryLabel
        guideText.text = "1·2번은 kf를 눌러 ‘가’가 나오는 상태에서 시작하세요. 3번 전에 Fn+H로 변환을 끄세요.\n숫자를 끝까지 누른 후 Shift를 떼고, 결과가 달라도 저장하세요."
        buttons.spacing = 14
        for (n, text) in ["결과 저장 · 다음", "다시 입력", "기록 내보내기"].enumerated() {
            var config = UIButton.Configuration.tinted()
            if physicalShift && n == 2 { continue }
            config.title = text
            let button = UIButton(configuration: config, primaryAction: UIAction { [weak self] _ in
                guard let self else {return}
                if self.physicalShift && self.results.count == self.cases.count { return }
                if n == 0 {self.next()}
                if n == 1 {self.reset()}
                if n == 2 {
                    let panel = UIActivityViewController(activityItems: [self.folder.appendingPathComponent(self.resultsFile)], applicationActivities: nil)
                    panel.popoverPresentationController?.sourceView = self.field
                    root.present(panel, animated:true)
                }
            })
            buttons.addArrangedSubview(button)
        }
        buttons.isHidden = replay
        goal.numberOfLines = 0
        let stack = UIStackView(arrangedSubviews:[title,guideText,goal,field,status,buttons,history])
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
        #endif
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
        shiftUsages = []
        field.becomeFirstResponder()
        textViewDidChange(field)
    }
    func textViewDidChange(_ textView:UITextView) {
        let preedit = field.markedTextRange.flatMap {field.text(in:$0)} ?? ""
        let text = field.text ?? ""
        let mode = field.textInputMode?.primaryLanguage ?? "?"
        status.text = "\(mode)   ·   조합 중 [\(preedit)]   ·   \(text == cases[index].1 ? "일치" : "입력 대기")"
        if physicalShift {
            let sides = shiftUsages.map { $0 == 225 ? "왼쪽" : "오른쪽" }.joined(separator: " → ")
            let digitFlags = zip(down, shift).compactMap { code, flag in
                (31...39).contains(code) ? (flag ? "●" : "○") : nil
            }.joined()
            status.text = "\(mode)  ·  Shift 이벤트   \(sides.isEmpty ? "미관측" : sides)\n숫자별 Shift   \(digitFlags)     ● 적용   ○ 미적용"
        }
        observed.append(text)
        snapshot()
        log("text [\(text)]  marked [\(preedit)]")
    }
    // Only the dedicated test launch responds to snapshots. Never replace
    // the manual UIKit measurements or observe input outside this field.
    func snapshot() {
        guard replay else { return }
        save("replay.json", ["pid": ProcessInfo.processInfo.processIdentifier,
             "focused": field.isFirstResponder && UIApplication.shared.applicationState == .active,
             "mode": field.textInputMode?.primaryLanguage ?? "?",
             "actual": field.text ?? "", "observed": observed,
             "downs": down, "shift": shift, "shiftUsages": shiftUsages])
    }
    func applicationDidBecomeActive(_ application: UIApplication) { snapshot() }
    func applicationWillResignActive(_ application: UIApplication) {
        if replay { save("replay.json", ["focused": false]) }
    }
    @discardableResult func save(_ name:String,_ value:Any) -> Bool {
        do {
            let bytes = try JSONSerialization.data(withJSONObject:value,options:[.prettyPrinted,.sortedKeys])
            try bytes.write(to:folder.appendingPathComponent(name),options:.atomic)
            return true
        } catch { status.text = error.localizedDescription; return false }
    }
    func next() {
        if physicalShift && down.isEmpty {
            status.text = "물리 키 입력을 확인하지 못했습니다. 키보드 설정을 확인하세요."
            return
        }
        results.append(["keys":cases[index].0, "actual":field.text ?? "", "downs":down, "shift":shift,
                        "observed":observed, "log":lines, "mode":field.textInputMode?.primaryLanguage ?? "?"])
        if physicalShift {
            results[results.count-1]["shiftUsages"] = shiftUsages
        }
        guard save(resultsFile,results) else { results.removeLast(); return }
        if physicalShift && results.count == cases.count {
            field.resignFirstResponder()
            field.isEditable = false
            buttons.isHidden = true
            goal.text = "세 결과 저장 완료"
            status.text = results.compactMap { $0["actual"] as? String }.joined(separator: "   /   ")
            return
        }
        index = (index+1) % cases.count
        reset()
    }
}
