import QtQuick
import QtQuick.Controls
import "../widgets"
import "../Harbor.js" as H

Item {
    id: bar
    property var report: ({})
    property var stats: ({})
    property var trayItems: []
    property int attentionStatus: 2
    property int passiveStatus: 0
    property color tint: report.skin?.accent ?? "#83efd0"
    signal launch(var args)
    signal toggle(int tab)
    signal menu(var entry, int x, int y)

    // A primitive binding keeps delegates and open menus intact between telemetry ticks.
    readonly property string layoutKey: JSON.stringify(report.order || [[], [], []])
    readonly property var order: JSON.parse(layoutKey)
    readonly property real available: Math.max(0, width - 48)
    readonly property real total: left.natural + middle.natural + right.natural
    // Reserve a usable area for each group even with dozens of tray icons.
    function allocate(ideal) {
        if (total <= available)
            return ideal;
        const floor = Math.min(132, available / 3);
        const base = [left, middle, right].reduce((v, z) => v + Math.min(floor, z.natural), 0);
        if (ideal <= floor)
            return ideal;
        return Math.floor(floor + (available - base) * (ideal - floor) / (total - base));
    }
    Zone {
        id: left
        index: 0
        x: 14
    }
    Zone {
        id: middle
        index: 1
        x: Math.max(left.x + left.width + 10, Math.min((bar.width - width) / 2, right.x - width - 10))
    }
    Zone {
        id: right
        index: 2
        x: bar.width - 14 - width
    }
    component Zone: Rectangle {
        id: zone
        required property int index
        readonly property real natural: modules.width > 0 ? modules.width + 10 : 0
        objectName: "zone-" + index
        color: "#ed0a171c"
        height: 38
        radius: 19
        anchors.verticalCenter: parent.verticalCenter
        width: bar.allocate(natural)
        visible: width > 0
        readonly property bool overflow: width < natural && width > 86
        Repeater {
            model: zone.overflow ? [-1, 1] : []
            Chip {
                required property int modelData
                objectName: modelData === -1 ? "previous" : "next"
                width: 22
                height: 30
                x: modelData === -1 ? 4 : zone.width - 26
                y: 4
                text: modelData === -1 ? "‹" : "›"
                enabled: modelData === -1 ? !viewport.atXBeginning : !viewport.atXEnd
                opacity: enabled ? 1 : 0.4
                onClicked: viewport.contentX = Math.max(0, Math.min(viewport.contentWidth - viewport.width, viewport.contentX + modelData * Math.max(30, viewport.width - 34)))
            }
        }
        Flickable {
            id: viewport
            anchors.centerIn: parent
            width: Math.max(0, zone.width - (zone.overflow ? 56 : 10))
            height: 34
            clip: true
            contentHeight: height
            contentWidth: modules.width
            boundsBehavior: Flickable.StopAtBounds
            flickableDirection: Flickable.HorizontalFlick
            ScrollBar.horizontal: ScrollBar {
                height: 3
                policy: viewport.contentWidth > viewport.width ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff
            }
            Row {
                id: modules
                y: 2
                spacing: 3
                Repeater {
                    model: bar.order[zone.index]
                    delegate: Loader {
                        id: cell
                        required property string modelData
                        objectName: modelData
                        sourceComponent: {
                            switch (modelData) {
                            case "hyprland/workspaces":
                                return workspaces;
                            case "wlr/taskbar":
                                return apps;
                            case "tray":
                                return tray;
                            default:
                                return button;
                            }
                        }
                        Component {
                            id: button
                            Chip {
                                readonly property string key: cell.modelData
                                readonly property var r: bar.report
                                readonly property var s: bar.stats
                                height: 30
                                width: text ? Math.min(implicitWidth, key === "mpris" ? 164 : 218) : 0
                                visible: width > 0
                                accent: bar.tint
                                chosen: key === "harbor" || key === "custom/tide"
                                text: {
                                    switch (key) {
                                    case "custom/tide":
                                        return "≋  TIDE";
                                    case "clock":
                                        return [H.flag(r, "Date") && (bar.width > 1250 || !H.flag(r, "Clock")) ? r.date : "", H.flag(r, "Clock") ? r.clock : ""].filter(Boolean).join("    ");
                                    case "mpris":
                                        return r.music?.title ? "♫  " + r.music.title : "";
                                    case "cpu":
                                        return s.cpu === undefined ? "" : "CPU  " + Math.round(s.cpu) + "%";
                                    case "memory":
                                        return s.total ? "RAM  " + Math.round(100 * (1 - s.free / s.total)) + "%" : "";
                                    case "network":
                                        return r.net ? "Online" : "Offline";
                                    case "bluetooth":
                                        return "Bluetooth";
                                    case "pulseaudio":
                                        return r.sound ? "♪  " + r.sound : "";
                                    case "backlight":
                                        return r.brightness ? "☀  " + r.brightness : "";
                                    case "battery":
                                        return r.battery >= 0 ? r.battery + "%" : "";
                                    case "custom/controls":
                                        return "☰";
                                    case "custom/power":
                                        return "Power";
                                    case "harbor":
                                        return "Harbor";
                                    default:
                                        return "";
                                    }
                                }
                                onClicked: {
                                    switch (key) {
                                    case "cpu":
                                    case "battery":
                                        bar.launch(["monitor"]);
                                        break;
                                    case "memory":
                                        bar.launch(["monitor", "ram"]);
                                        break;
                                    case "pulseaudio":
                                        bar.launch(["sound"]);
                                        break;
                                    case "custom/power":
                                        bar.launch(["power"]);
                                        break;
                                    case "bluetooth":
                                    case "backlight":
                                    case "network":
                                    case "custom/controls":
                                        bar.launch(["control"]);
                                        break;
                                    default:
                                        bar.toggle(0);
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    Component {
        id: workspaces
        Row {
            spacing: 2
            Repeater {
                readonly property string snapshot: JSON.stringify(bar.report.spaces || [])
                model: JSON.parse(snapshot)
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
    Component {
        id: apps
        Row {
            spacing: 2
            Repeater {
                readonly property string snapshot: JSON.stringify((bar.report.windows || []).slice(0, bar.report.opts?.bar_order ? undefined : bar.width > 1150 ? 3 : 0).map(w => ({
                            app: w.app,
                            id: w.id
                        })))
                model: JSON.parse(snapshot)
                Chip {
                    required property var modelData
                    text: modelData.app.slice(0, 2).toUpperCase()
                    height: 30
                    width: 34
                    onClicked: bar.launch(H.go("focus", modelData.id))
                }
            }
        }
    }
    Component {
        id: tray
        Tray {
            bar: barRoot
        }
    }
    readonly property Item barRoot: bar
}
