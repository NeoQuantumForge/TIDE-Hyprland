import QtQuick
import "../widgets"
import "../Harbor.js" as H

Column {
    id: page
    required property var report
    required property color tint
    signal launch(var args)
    spacing: 9
    Repeater {
        model: page.report.spaces || []
        Rectangle {
            id: card
            required property int modelData
            property var apps: H.titles(page.report, modelData)
            width: page.width
            height: 72
            radius: 15
            color: page.report.active === modelData ? "#203c42" : "#182930"
            border.color: page.report.active === modelData ? page.tint : "transparent"
            Chip {
                id: ws
                x: 10
                anchors.verticalCenter: parent.verticalCenter
                width: 45
                height: 46
                chosen: card.modelData === page.report.active
                accent: page.tint
                text: card.modelData
                onClicked: page.launch(H.go("workspace", card.modelData))
            }
            Column {
                anchors {
                    left: ws.right
                    leftMargin: 12
                    right: parent.right
                    rightMargin: 10
                    verticalCenter: parent.verticalCenter
                }
                spacing: 4
                Text {
                    text: (page.report.labels?.[card.modelData] || "Workspace " + card.modelData) + "    ·    " + (card.apps.length || "Empty")
                    font.pixelSize: 12
                    color: "#b3cbd0"
                    textFormat: Text.PlainText
                }
                Row {
                    spacing: 5
                    Repeater {
                        model: card.apps.slice(0, 3)
                        Chip {
                            required property var modelData
                            text: modelData.app
                            width: Math.min(94, (card.width - 90) / 3)
                            height: 28
                            size: 12
                            onClicked: page.launch(H.go("focus", modelData.id))
                        }
                    }
                }
            }
        }
    }
    Chip {
        width: page.width
        text: "Open all windows"
        onClicked: page.launch(["tasks"])
    }
}
