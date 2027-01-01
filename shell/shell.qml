import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Services.SystemTray
import "bar"
import "Harbor.js" as H

ShellRoot {
    id: root
    property var state: ({})
    property var stats: ({})
    property string cli: Quickshell.env("HOME") + "/.local/bin/tide"
    readonly property var main: H.mainScreen(Quickshell.screens, state.preferred)
    readonly property bool trayEnabled: !!state.opts?.bar_tray && H.flag(state, "Show tray")
    readonly property var icons: trayEnabled ? SystemTray.items.values : []
    function dispatch(pane, args) {
        if (args[1] !== "transport" && args[0] !== "quiet")
            pane.opened = false;
        Quickshell.execDetached([cli].concat(args));
    }
    Process {
        command: [root.cli, "feed"]
        running: true
        stdout: SplitParser {
            onRead: data => root.state = H.parse(data)
        }
        onExited: Qt.quit()
    }
    Process {
        command: [Quickshell.shellPath("../services/tide-pulse")]
        running: !!root.state.opts && !root.state.opts.no_stats
        stdout: SplitParser {
            onRead: data => root.stats = H.parse(data)
        }
    }
    Variants {
        model: H.panels(Quickshell.screens, root.main, !!root.state.opts?.multi_bar)
        Scope {
            id: pane
            required property var modelData
            property bool opened: false
            property var hoveredApp: null
            readonly property var hoveredWindow: {
                if (!info.live || !hoveredApp?.title)
                    return null;
                const hits = ToplevelManager.toplevels.values.filter(t => t.appId === hoveredApp.app && t.title === hoveredApp.title);
                return hits.length === 1 ? hits[0] : null;
            }
            PanelWindow {
                screen: pane.modelData
                visible: !!pane.hoveredWindow && !pane.opened
                exclusiveZone: 0
                anchors {
                    top: !pane.info.bottom
                    bottom: !!pane.info.bottom
                }
                margins {
                    top: 8
                    bottom: 8
                }
                implicitWidth: 288
                implicitHeight: 174
                color: "#10212a"
                ScreencopyView {
                    anchors.fill: parent
                    anchors.margins: 8
                    captureSource: pane.hoveredWindow
                    live: !!pane.hoveredWindow
                }
            }
            readonly property var info: H.forScreen(root.state, modelData?.name)
            readonly property var config: info.panel || ({})
            readonly property bool vertical: config.edge === "Left" || config.edge === "Right"
            readonly property bool hideBar: config.hide === "Always" || (config.hide === "Fullscreen" && !!info.fullscreen)
            readonly property real thickness: config.height ?? 50
            PanelWindow {
                id: panel
                screen: pane.modelData
                anchors {
                    left: !pane.vertical || pane.config.edge === "Left"
                    right: !pane.vertical || pane.config.edge === "Right"
                    top: pane.vertical || !pane.info.bottom
                    bottom: pane.vertical || !!pane.info.bottom
                }
                readonly property bool collapsed: pane.hideBar && !hover.hovered && !pane.opened
                implicitHeight: pane.vertical ? 0 : collapsed ? 3 : pane.thickness
                implicitWidth: pane.vertical ? (collapsed ? 3 : pane.thickness) : 0
                exclusiveZone: pane.hideBar ? 0 : pane.thickness
                HoverHandler {
                    id: hover
                }
                color: "transparent"
                Strip {
                    anchors.centerIn: parent
                    onPreview: entry => pane.hoveredApp = entry
                    visible: !panel.collapsed
                    width: pane.vertical ? parent.height : parent.width
                    height: pane.thickness
                    rotation: pane.vertical ? 90 : 0
                    report: pane.info
                    onLaunch: args => root.dispatch(pane, args)
                    stats: root.stats
                    trayItems: pane.modelData === root.main || root.state.opts?.repeat_tray ? root.icons : []
                    attentionStatus: Status.NeedsAttention
                    passiveStatus: Status.Passive
                    onMenu: (item, x, y) => item.display(panel, x, y)
                    onToggle: tab => {
                        drawer.tab = tab;
                        pane.opened = !pane.opened;
                    }
                }
            }
            PanelWindow {
                id: dock
                screen: pane.modelData
                visible: !!pane.config.dock && !pane.info.fullscreen
                color: "transparent"
                anchors {
                    bottom: !pane.info.bottom
                    top: !!pane.info.bottom
                }
                margins {
                    bottom: 12
                    top: 12
                }
                exclusiveZone: 0
                implicitHeight: 60
                implicitWidth: Math.min((screen?.width ?? 640) - 30, launcher.width + 20)
                Rectangle {
                    anchors.fill: parent
                    radius: 22
                    color: "#ed0b191f"
                    Flickable {
                        anchors.fill: parent
                        anchors.margins: 8
                        contentWidth: launcher.width
                        clip: true
                        Row {
                            id: launcher
                            spacing: 5
                            Repeater {
                                model: [
                                    {
                                        app: "Apps",
                                        cmd: "apps"
                                    },
                                    {
                                        app: "Music",
                                        cmd: "music"
                                    },
                                    {
                                        app: "Studio",
                                        cmd: "horizon"
                                    }
                                ].concat(pane.info.windows || [])
                                Rectangle {
                                    required property var modelData
                                    width: 62
                                    height: 44
                                    radius: 15
                                    color: pointer.containsMouse ? "#315450" : "#20333d"
                                    Text {
                                        anchors.centerIn: parent
                                        width: 54
                                        text: modelData.app
                                        textFormat: Text.PlainText
                                        horizontalAlignment: Text.AlignHCenter
                                        elide: Text.ElideRight
                                        color: "#effaf9"
                                        font.pixelSize: 12
                                    }
                                    MouseArea {
                                        id: pointer
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        onClicked: root.dispatch(pane, parent.modelData.cmd ? [parent.modelData.cmd] : H.go("focus", parent.modelData.id))
                                    }
                                }
                            }
                        }
                    }
                }
            }
            PanelWindow {
                screen: pane.modelData
                visible: pane.opened
                anchors {
                    right: true
                    top: !pane.info.bottom
                    bottom: !!pane.info.bottom
                }
                margins {
                    right: pane.config.edge === "Right" ? pane.thickness + 12 : 14
                    top: 6
                    bottom: 6
                }
                implicitWidth: Math.min(444, (screen?.width ?? 472) - 28)
                implicitHeight: Math.min(600, (screen?.height ?? 672) - 72)
                exclusiveZone: 0
                color: "transparent"
                Deck {
                    id: drawer
                    anchors.fill: parent
                    report: pane.info
                    stats: root.stats
                    onDismiss: pane.opened = false
                    onLaunch: args => root.dispatch(pane, args)
                }
            }
        }
    }
}
