import QtQuick
import "../Harbor.js" as H

Row {
    id: row
    required property var stats
    required property color tint
    property real used: stats.total ? 1 - stats.free / stats.total : 0
    spacing: 8
    height: 90
    Repeater {
        model: [["CPU", row.stats.cpu === undefined ? "—" : Math.round(row.stats.cpu) + "%", (row.stats.cpu || 0) / 100], ["MEMORY", row.stats.total ? Math.round(100 * row.used) + "%" : "—", row.used], ["NETWORK", H.rate(row.stats.rx), 0]]
        Rectangle {
            required property var modelData
            required property int index
            width: (row.width - 16) / 3
            height: 90
            radius: 15
            color: "#182930"
            Column {
                anchors {
                    left: parent.left
                    right: parent.right
                    verticalCenter: parent.verticalCenter
                    margins: 12
                }
                spacing: 8
                Text {
                    text: modelData[0]
                    color: "#acc1c8"
                    font.pixelSize: 10
                    font.letterSpacing: 1.2
                }
                Text {
                    text: modelData[1]
                    font.bold: true
                    font.pixelSize: index === 2 ? 14 : 20
                    color: "#f4fbff"
                    width: parent.width
                    elide: Text.ElideRight
                }
                Rectangle {
                    visible: index !== 2
                    width: parent.width
                    height: 4
                    radius: 2
                    color: "#34505a"
                    Rectangle {
                        width: parent.width * modelData[2]
                        height: 4
                        radius: 2
                        color: row.tint
                    }
                }
                Text {
                    visible: index === 2
                    text: "↑ " + H.rate(row.stats.tx)
                    font.pixelSize: 11
                    color: row.tint
                }
            }
        }
    }
}
