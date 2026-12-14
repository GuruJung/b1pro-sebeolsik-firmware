-- Operate only on the project's single simulator window. Do not enable Keyboard Capture.
on run argv
    set desired to item 1 of argv
    if desired is not in {"on", "off", "query"} then error "Unknown keyboard operation"
    tell application "System Events" to tell process "DeviceHub"
        if (count windows) is not 1 or (name of window 1) is not "B1Pro-IME-iPadOS26 – iPadOS 26.5" then error "Open just the dedicated B1Pro-IME-iPadOS26 window"
        tell menu 1 of menu item "Keyboard" of menu 1 of menu bar item "Device" of menu bar 1
            set currentState to "off"
            if (value of attribute "AXMenuItemMarkChar" of menu item "Simulate Hardware Keyboard") is not missing value then set currentState to "on"
            if desired is not "query" and desired is not currentState then
                click menu item "Simulate Hardware Keyboard"
                delay 0.6
            end if
            return currentState
        end tell
    end tell
end run
