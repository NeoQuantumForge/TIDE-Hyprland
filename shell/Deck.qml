import QtQuick
import "widgets"
import "settings"
import "overview"
import "music"
import "notifications"

Rectangle {
    id: deck
    property var report: ({})
    property var stats: ({})
    property int tab: 0
    property color tint: report.skin?.accent || "#83efd0"
    signal launch(var args)
    signal dismiss
    color: report.skin?.surface || "#101c22"
    radius: report.skin?.radius ?? 20
    border.color: "#405158"
    width: 444
    height: 600
    Column {
        anchors {
            fill: parent
            margins: 20
        }
        spacing: 14
        Row {
            width: parent.width
            Column {
                width: parent.width - 40
                Text {
                    text: "≋   HARBOR"
                    color: deck.tint
                    font.pixelSize: 13
                    font.bold: true
                    font.letterSpacing: 2
                }
                Text {
                    text: (deck.report.theme || "TIDE") + "   /   " + (deck.report.mode || "Desktop")
                    color: "#a7bdc5"
                    font.pixelSize: 12
                }
            }
            Chip {
                text: "×"
                width: 40
                size: 18
                onClicked: deck.dismiss()
            }
        }
        Row {
            width: parent.width
            spacing: 6
            Repeater {
                model: ["Today", "Spaces", "Settings"]
                Chip {
                    required property int index
                    required property string modelData
                    text: modelData
                    enabled: index !== 1 || !deck.report.opts?.no_apps
                    opacity: enabled ? 1 : .4
                    width: (parent.width - 12) / 3
                    accent: deck.tint
                    chosen: deck.tab === index
                    onClicked: deck.tab = index
                }
            }
        }
        Flickable {
            id: scroll
            width: parent.width
            height: parent.height - 150
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            contentHeight: loader.height
            Loader {
                id: loader
                width: scroll.width
                sourceComponent: deck.tab === 0 ? home : deck.tab === 1 ? spaces : prefs
                onLoaded: {
                    scroll.contentY = 0;
                    if (deck.report.motion)
                        fade.restart();
                }
                NumberAnimation {
                    id: fade
                    target: loader
                    property: "opacity"
                    from: 0.25
                    to: 1
                    duration: deck.report.skin?.transition_ms ?? 200
                }
            }
        }
        Row {
            width: parent.width
            spacing: 6
            Repeater {
                model: [["Studio", "settings"], ["Sound", "sound"], ["Lock", "lock"], ["Power", "power"]]
                Chip {
                    required property var modelData
                    text: modelData[0]
                    width: (parent.width - 18) / 4
                    onClicked: deck.launch([modelData[1]])
                }
            }
        }
    }
    Component {
        id: home
        Column {
            spacing: 12
            Transport {
                width: parent.width
                visible: !deck.report.opts?.no_player
                report: deck.report
                tint: deck.tint
                onLaunch: args => deck.launch(args)
            }
            Meters {
                width: parent.width
                visible: !deck.report.opts?.no_stats
                stats: deck.stats
                tint: deck.tint
            }
            Alerts {
                width: parent.width
                report: deck.report
                tint: deck.tint
                onLaunch: args => deck.launch(args)
            }
            Row {
                width: parent.width
                spacing: 6
                Chip {
                    width: (parent.width - 6) / 2
                    text: "Listening Room"
                    onClicked: deck.launch(["music"])
                }
                Chip {
                    width: (parent.width - 6) / 2
                    text: "Desktop widgets"
                    onClicked: deck.launch(["widgets"])
                }
            }
        }
    }
    Component {
        id: spaces
        Spaces {
            report: deck.report
            tint: deck.tint
            visible: !deck.report.opts?.no_apps
            onLaunch: args => deck.launch(args)
        }
    }
    Component {
        id: prefs
        Switches {
            report: deck.report
            tint: deck.tint
            onLaunch: args => deck.launch(args)
        }
    }
    onTabChanged: if (tab === 1 && report.opts?.no_apps)
        tab = 2
}
