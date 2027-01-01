import QtQuick
import Quickshell
import Quickshell.Io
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
    property bool bottom: !!state.bottom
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
            readonly property var info: H.forScreen(root.state, modelData?.name)
            PanelWindow {
                id: panel
                screen: pane.modelData
                anchors {
                    left: true
                    right: true
                    top: !root.bottom
                    bottom: root.bottom
                }
                implicitHeight: 50
                color: "transparent"
                Strip {
                    anchors.fill: parent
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
                screen: pane.modelData
                visible: pane.opened
                anchors {
                    right: true
                    top: !root.bottom
                    bottom: root.bottom
                }
                margins {
                    right: 14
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
