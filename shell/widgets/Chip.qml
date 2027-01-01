import QtQuick
import QtQuick.Controls

Button {
    id: chip
    property color accent: "#83efd0"
    property bool chosen: false
    property int size: 13
    implicitWidth: Math.max(32, label.implicitWidth + 24)
    implicitHeight: 34
    padding: 0
    hoverEnabled: true
    background: Rectangle {
        radius: Math.min(height / 2, 13)
        color: chip.chosen ? chip.accent : chip.hovered ? "#35474c" : "#1d3038"
        border.color: chip.visualFocus ? chip.accent : "transparent"
        opacity: chip.down ? .7 : 1
    }
    contentItem: Text {
        id: label
        text: chip.text
        textFormat: Text.PlainText
        font.pixelSize: chip.size
        font.weight: Font.DemiBold
        color: chip.chosen ? "#0b161d" : "#effaf9"
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
}
