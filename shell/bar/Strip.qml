import QtQuick
import "../widgets"
import "../Harbor.js" as H

Item {
    id: bar
    property var report: ({})
    property color tint: report.skin?.accent ?? "#83efd0"
    signal launch(var args)
    signal toggle(int tab)
    Rectangle {
        height: 38
        radius: 19
        color: "#ed0a171c"
        anchors {
            left: parent.left
            leftMargin: 14
            verticalCenter: parent.verticalCenter
        }
        width: leftRow.width + 8
        Row {
            id: leftRow
            anchors.centerIn: parent
            spacing: 2
            Chip {
                visible: H.flag(bar.report, "TIDE mark")
                text: "≋  TIDE"
                chosen: true
                height: 30
                accent: bar.tint
                onClicked: bar.toggle(0)
            }
            Repeater {
                model: H.flag(bar.report, "Workspaces") ? bar.report.spaces : []
                Chip {
                    required property int modelData
                    width: 30
                    height: 30
                    text: modelData
                    chosen: bar.report.active === modelData
                    accent: bar.tint
                    onClicked: bar.launch(H.go("workspace", modelData))
                }
            }
        }
    }
    Rectangle {
        color: "#ed0a171c"
        height: 38
        radius: 19
        anchors.centerIn: parent
        width: middle.width + 8
        Row {
            id: middle
            anchors.centerIn: parent
            spacing: 4
            Chip {
                visible: H.flag(bar.report, "Clock")
                text: (H.flag(bar.report, "Date") && bar.width > 1250 ? bar.report.date + "    " : "") + (bar.report.clock || "")
                height: 30
                onClicked: bar.toggle(0)
            }
            Repeater {
                model: H.flag(bar.report, "Running apps") && bar.width > 1150 ? (bar.report.windows || []).slice(0, 3) : []
                Chip {
                    required property var modelData
                    text: modelData.app.slice(0, 2).toUpperCase()
                    height: 30
                    width: 34
                    onClicked: bar.launch(H.go("focus", modelData.id))
                }
            }
            Chip {
                visible: bar.width > 1330 && H.flag(bar.report, "Media title") && !!bar.report.music?.title
                height: 30
                text: "♫   " + (bar.report.music?.title || "")
                width: 155
                onClicked: bar.toggle(0)
            }
        }
    }
    Rectangle {
        anchors {
            right: parent.right
            rightMargin: 14
            verticalCenter: parent.verticalCenter
        }
        height: 38
        radius: 19
        color: "#ed0a171c"
        width: rightRow.width + 8
        Row {
            id: rightRow
            anchors.centerIn: parent
            spacing: 3
            Chip {
                visible: bar.width > 1000 && H.flag(bar.report, "Network")
                height: 30
                text: bar.report.net ? "Online" : "Offline"
                onClicked: bar.launch(["control"])
            }
            Chip {
                visible: bar.width > 900 && !!bar.report.sound
                height: 30
                text: "♪  " + (bar.report.sound || "")
                onClicked: bar.launch(["sound"])
            }
            Chip {
                visible: bar.report.battery >= 0 && bar.width > 960
                height: 30
                text: bar.report.battery + "%"
                onClicked: bar.launch(["monitor"])
            }
            Chip {
                height: 30
                text: "Harbor"
                accent: bar.tint
                chosen: true
                onClicked: bar.toggle(0)
            }
            Chip {
                height: 30
                text: "☰"
                onClicked: bar.launch(["control"])
            }
        }
    }
}
