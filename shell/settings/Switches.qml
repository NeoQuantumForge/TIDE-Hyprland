import QtQuick
import "../widgets"
import "../Harbor.js" as H

Column {
    id: page
    required property var report
    required property color tint
    signal launch(var args)
    spacing: 6
    Repeater {
        model: [["arrows", "Workspace arrows"], ["taskview", "Visual Task View"], ["glow", "Player light"], ["no_stats", "Resource meters"], ["no_player", "Media controls"], ["no_apps", "Workspace cards"], ["private", "Privacy mode"], ["multi_bar", "Panel on every display"], ["local_apps", "Apps on this display only"], ["bar_tray", "System tray"], ["repeat_tray", "Tray on all panels"], ["bar_order", "Custom Harbor order"]]
        Rectangle {
            required property var modelData
            width: page.width
            height: 48
            radius: 12
            color: "#182930"
            Text {
                x: 14
                anchors.verticalCenter: parent.verticalCenter
                text: modelData[1]
                font.pixelSize: 14
                color: "#ecf8f9"
            }
            Chip {
                anchors {
                    right: parent.right
                    rightMargin: 8
                    verticalCenter: parent.verticalCenter
                }
                width: 58
                height: 30
                chosen: !!page.report.opts?.[modelData[0]] !== modelData[0].startsWith("no_")
                text: chosen ? "On" : "Off"
                accent: page.tint
                onClicked: page.launch(H.go("toggle", modelData[0]))
            }
        }
    }
    Chip {
        width: page.width
        text: "Return to Waybar"
        onClicked: page.launch(H.go("toggle", "harbor"))
    }
}
