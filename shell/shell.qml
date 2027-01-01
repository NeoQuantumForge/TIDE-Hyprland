import QtQuick
import Quickshell
import Quickshell.Io
import "bar"
import "Harbor.js" as H

ShellRoot {
    id: root
    property var state: ({})
    property var stats: ({})
    property string cli: Quickshell.env("HOME") + "/.local/bin/tide"
    property bool opened: false
    property bool bottom: !!state.bottom
    function dispatch(args) {
        if (args[1] !== "transport" && args[0] !== "quiet")
            opened = false;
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
    PanelWindow {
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
            report: root.state
            onLaunch: args => root.dispatch(args)
            onToggle: tab => {
                drawer.tab = tab;
                root.opened = !root.opened;
            }
        }
    }
    PanelWindow {
        visible: root.opened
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
            report: root.state
            stats: root.stats
            onDismiss: root.opened = false
            onLaunch: args => root.dispatch(args)
        }
    }
}
