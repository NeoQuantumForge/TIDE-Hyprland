import QtQuick
import QtQuick.Controls

Row {
    id: tray
    required property var bar
    height: 30
    spacing: 1
    Repeater {
        model: {
            const list = tray.bar.trayItems;
            const hidden = (tray.bar.prefs.hidden || "").split(",").map(s => s.trim()).filter(Boolean);
            const pins = (tray.bar.prefs.pinned || "").split(",").map(s => s.trim()).filter(Boolean);
            const rank = t => pins.includes(t?.id) ? pins.indexOf(t.id) : pins.length;
            return Array.from(list).filter(t => !!t && !hidden.includes(t.id)).sort((a, b) => rank(a) - rank(b));
        }
        delegate: Rectangle {
            id: slot
            required property var modelData
            readonly property var entry: modelData
            readonly property bool attention: entry?.status === tray.bar.attentionStatus
            readonly property string title: entry?.tooltipTitle || entry?.title || entry?.id || "Tray item"
            width: 30
            height: 30
            radius: 10
            color: pointer.containsMouse ? "#35474c" : "transparent"
            border.color: attention ? tray.bar.tint : "transparent"
            opacity: !pointer.containsMouse && entry?.status === tray.bar.passiveStatus ? 0.65 : 1
            Accessible.role: Accessible.Button
            Accessible.name: title
            Accessible.onPressAction: invoke(Qt.LeftButton)
            function invoke(button) {
                if (!entry)
                    return;
                if (button === Qt.MiddleButton)
                    entry.secondaryActivate();
                else if (entry.hasMenu && (button === Qt.RightButton || entry.onlyMenu)) {
                    const p = slot.mapToItem(tray.bar, width / 2, 0);
                    if (tray.bar.vertical) {
                        const right = tray.bar.prefs.edge === "Right";
                        tray.bar.menu(entry, right ? 0 : tray.bar.height, Math.round(p.x));
                    } else
                        tray.bar.menu(entry, Math.round(p.x), tray.bar.report.bottom ? 0 : tray.bar.height);
                } else if (button === Qt.LeftButton)
                    entry.activate();
            }
            Image {
                id: icon
                anchors.centerIn: parent
                width: 19
                height: 19
                sourceSize: Qt.size(24, 24)
                source: slot.entry?.icon || ""
                fillMode: Image.PreserveAspectFit
                cache: false
            }
            Text {
                anchors.centerIn: parent
                visible: icon.status !== Image.Ready
                text: slot.title.slice(0, 1).toUpperCase()
                color: tray.bar.tint
                font.bold: true
                textFormat: Text.PlainText
            }
            MouseArea {
                id: pointer
                anchors.fill: parent
                hoverEnabled: true
                acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
                onClicked: event => slot.invoke(event.button)
                onWheel: event => {
                    if (!slot.entry || (event.modifiers & Qt.ShiftModifier)) {
                        event.accepted = false;
                        return;
                    }
                    const delta = event.angleDelta;
                    const horizontal = Math.abs(delta.x) > Math.abs(delta.y);
                    slot.entry.scroll(horizontal ? delta.x : delta.y, horizontal);
                    event.accepted = true;
                }
            }
            ToolTip {
                id: tip
                visible: pointer.containsMouse && !tray.bar.report.opts?.private
                popupType: Popup.Window
                y: tray.bar.report.bottom ? -height - 12 : slot.height + 12
                delay: 500
                text: slot.title + (slot.entry?.id ? "  ·  " + slot.entry.id : "") + (slot.entry?.tooltipDescription ? "\n" + slot.entry.tooltipDescription : "")
                contentItem: Text {
                    text: tip.text
                    textFormat: Text.PlainText
                    color: "#effaf9"
                    maximumLineCount: 4
                    elide: Text.ElideRight
                }
                background: Rectangle {
                    color: "#192d35"
                    radius: 8
                }
            }
        }
    }
}
