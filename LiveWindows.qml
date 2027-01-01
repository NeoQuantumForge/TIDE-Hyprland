import QtQuick
import QtQuick.Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

ShellRoot {
    FloatingWindow {
        id: view
        property var clients: []
        property int target: 0
        property string hint: "Drag a window to a numbered desktop"
        function match(t) {
            const hits = clients.filter(c => c.app === t.appId && c.title === t.title);
            return hits.length === 1 ? hits[0] : null;
        }
        title: "TIDE • Mission Control"
        color: "#0b151b"
        implicitWidth: 1120
        implicitHeight: 672
        onVisibleChanged: if (!visible)
            Qt.quit()
        Shortcut {
            sequence: "Escape"
            onActivated: Qt.quit()
        }
        Timer {
            running: true
            interval: 800
            repeat: true
            onTriggered: if (!guard.running)
                Qt.quit()
        }
        Process {
            id: guard
            running: true
            command: [Quickshell.env("HOME") + "/.local/bin/tide", "preview-guard"]
            stdout: SplitParser {
                onRead: line => view.clients = JSON.parse(line)
            }
            onExited: Qt.quit()
        }
        Column {
            anchors.fill: parent
            anchors.margins: 24
            spacing: 18
            Row {
                spacing: 18
                Text {
                    text: "≋   MISSION CONTROL"
                    color: "#83efd0"
                    font.bold: true
                    font.pixelSize: 19
                    anchors.verticalCenter: parent.verticalCenter
                }
                TextField {
                    id: find
                    width: Math.max(150, view.width - 460)
                    placeholderText: "Filter applications and titles"
                    focus: true
                }
                Button {
                    text: "Close"
                    onClicked: Qt.quit()
                }
            }
            Row {
                id: targets
                spacing: 5
                Repeater {
                    model: 10
                    Rectangle {
                        required property int index
                        width: Math.max(22, (grid.width - 45) / 10)
                        height: 34
                        radius: 8
                        color: view.target === index + 1 ? "#83efd0" : "#193038"
                        Text {
                            anchors.centerIn: parent
                            color: view.target === parent.index + 1 ? "#0a171c" : "#d9efed"
                            text: parent.index + 1
                        }
                    }
                }
            }
            Text {
                text: view.hint
                color: "#92b6bd"
                font.pixelSize: 13
            }
            GridView {
                id: grid
                width: parent.width
                height: parent.height - 160
                clip: true
                cellWidth: width / Math.max(1, Math.floor(width / 302))
                cellHeight: 225
                model: ToplevelManager.toplevels.values.filter(t => t.title !== view.title && (t.appId + " " + t.title).toLowerCase().includes(find.text.toLowerCase()))
                delegate: Rectangle {
                    id: tile
                    required property var modelData
                    width: grid.cellWidth - 12
                    height: grid.cellHeight - 12
                    radius: 16
                    color: "#16272f"
                    border.color: hit.containsMouse ? "#83efd0" : "#304049"
                    Text {
                        anchors.centerIn: preview
                        text: tile.modelData?.appId || "Window"
                        textFormat: Text.PlainText
                        color: "#abc1c8"
                        visible: preview.implicitWidth === 0
                    }
                    ScreencopyView {
                        id: preview
                        x: 10
                        y: 10
                        width: parent.width - 20
                        height: 151
                        captureSource: tile.modelData || null
                        live: view.visible && tile.y + tile.height > grid.contentY && tile.y < grid.contentY + grid.height
                    }
                    Text {
                        x: 14
                        y: 176
                        width: parent.width - 70
                        text: tile.modelData?.title || tile.modelData?.appId || ""
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                        color: "white"
                    }
                    MouseArea {
                        id: hit
                        anchors.fill: parent
                        hoverEnabled: true
                        preventStealing: true
                        property point origin
                        property bool moving: false
                        onPressed: e => {
                            origin = Qt.point(e.x, e.y);
                            moving = false;
                        }
                        onPositionChanged: e => {
                            if (!pressed)
                                return;
                            if (Math.hypot(e.x - origin.x, e.y - origin.y) > 10)
                                moving = true;
                            if (!moving)
                                return;
                            const p = hit.mapToItem(targets, e.x, e.y);
                            view.target = p.y >= 0 && p.y < targets.height && p.x >= 0 && p.x < targets.width ? Math.min(10, 1 + Math.floor(p.x * 10 / targets.width)) : 0;
                            view.hint = view.target ? "Move to workspace " + view.target : "Drag to a number above";
                        }
                        onCanceled: {
                            view.target = 0;
                            moving = false;
                        }
                        onReleased: {
                            const c = view.match(tile.modelData);
                            if (moving && view.target) {
                                if (c) {
                                    Quickshell.execDetached([Quickshell.env("HOME") + "/.local/bin/tide", "move-preview", c.id, String(view.target)]);
                                    view.hint = "Requested move to workspace " + view.target;
                                } else
                                    view.hint = "No unique app and title match. Use the workspace overview.";
                            }
                            view.target = 0;
                        }
                        onClicked: {
                            if (moving)
                                return;
                            tile.modelData.activate();
                            Qt.quit();
                        }
                    }
                    Button {
                        x: parent.width - 47
                        y: 166
                        width: 38
                        height: 36
                        text: "×"
                        onClicked: tile.modelData.close()
                    }
                }
            }
        }
    }
}
