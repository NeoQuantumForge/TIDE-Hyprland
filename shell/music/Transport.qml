import QtQuick
import "../widgets"
import "../Harbor.js" as H

Rectangle {
    id: player
    required property var report
    required property color tint
    readonly property var song: report.music || {}
    signal launch(var args)
    height: 194
    radius: 18
    color: "#192e36"
    clip: true
    Loader {
        anchors.fill: parent
        active: !!player.report.opts?.glow && !!player.report.motion && GraphicsInfo.api !== GraphicsInfo.Software
        sourceComponent: ShaderEffect {
            property real phase: 0
            property color tint: player.tint
            NumberAnimation on phase {
                from: 0
                to: 6.283185
                duration: 10000
                loops: Animation.Infinite
                running: !!player.song.playing
            }
            fragmentShader: Qt.resolvedUrl("../../shaders/aurora.frag.qsb")
        }
    }
    Item {
        id: platter
        anchors {
            left: parent.left
            leftMargin: 12
            verticalCenter: parent.verticalCenter
        }
        width: Math.min(154, player.width * .39)
        height: width
        Rectangle {
            anchors.fill: parent
            radius: width / 2
            color: "#080e12"
            border.color: "#45555a"
        }
        Repeater {
            model: 13
            Rectangle {
                required property int index
                anchors.centerIn: parent
                width: platter.width * (.55 + index * .034)
                height: width
                radius: width / 2
                color: "transparent"
                border.color: index % 3 === 0 ? "#344046" : "#20282e"
            }
        }
        Rectangle {
            width: parent.width * .49
            height: width
            radius: width / 2
            anchors.centerIn: parent
            color: player.tint
            Rectangle {
                width: 10
                height: 10
                radius: 5
                color: "#0e1b20"
                anchors.centerIn: parent
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                y: parent.height * .09
                text: "≋"
                font.pixelSize: 18
                font.bold: true
                color: "#10252b"
            }
        }
        Rectangle {
            x: parent.width * .48
            y: 6
            width: 4
            height: parent.width * .18
            radius: 2
            color: "#56deebe9"
        }
        RotationAnimator on rotation {
            from: 0
            to: 360
            duration: 5000
            loops: Animation.Infinite
            running: !!player.song.playing && !!player.report.motion
        }
    }
    Column {
        anchors {
            left: platter.right
            leftMargin: 14
            right: parent.right
            rightMargin: 14
            verticalCenter: parent.verticalCenter
        }
        spacing: 6
        Text {
            text: (player.song.player || "Listening Room").toUpperCase()
            font.pixelSize: 10
            font.letterSpacing: 1.8
            color: player.tint
            textFormat: Text.PlainText
            width: parent.width
            elide: Text.ElideRight
        }
        Text {
            text: player.song.title || "Choose music"
            font.pixelSize: 20
            font.bold: true
            color: "#f3fafa"
            width: parent.width
            elide: Text.ElideRight
            textFormat: Text.PlainText
        }
        Text {
            text: player.song.artist || "Open Listening Room"
            color: "#aec1c6"
            font.pixelSize: 13
            elide: Text.ElideRight
            width: parent.width
            textFormat: Text.PlainText
        }
        Item {
            width: 1
            height: 2
        }
        Rectangle {
            width: parent.width
            height: 4
            radius: 2
            color: "#38525a"
            Rectangle {
                height: 4
                radius: 2
                color: player.tint
                width: parent.width * Math.min(1, (player.song.position || 0) / Math.max(1, player.song.length || 1))
                Behavior on width {
                    enabled: !!player.report.motion
                    NumberAnimation {
                        duration: 400
                    }
                }
            }
        }
        Text {
            text: H.duration(player.song.position) + "   /   " + H.duration(player.song.length)
            font.pixelSize: 11
            color: "#aac2c8"
        }
        Row {
            spacing: 6
            Repeater {
                model: ["previous", "play-pause", "next"]
                Chip {
                    required property string modelData
                    required property int index
                    size: 12
                    width: Math.min(60, (parent.parent.width - 12) / 3)
                    height: 34
                    text: index === 0 ? "Prev" : index === 2 ? "Next" : player.song.playing ? "Pause" : "Play"
                    chosen: index === 1
                    accent: player.tint
                    onClicked: player.launch(player.song.player ? H.go("transport", modelData) : ["music"])
                }
            }
        }
    }
}
