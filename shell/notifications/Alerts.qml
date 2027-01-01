import QtQuick
import "../widgets"

Row {
    id: row
    required property var report
    required property color tint
    signal launch(var args)
    spacing: 6
    Chip {
        width: (row.width - 6) / 2
        enabled: row.report.mode === "Desktop"
        text: row.report.quiet ? "Quiet mode on" : "Silence alerts"
        chosen: !!row.report.quiet
        accent: row.tint
        onClicked: row.launch(["quiet"])
    }
    Chip {
        width: (row.width - 6) / 2
        text: row.report.opts?.history ? "Alert history" : "Alert settings"
        onClicked: row.launch([row.report.opts?.history ? "history" : "extensions"])
    }
}
