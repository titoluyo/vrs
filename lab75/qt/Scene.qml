import QtQuick

Item {
    width: 1280
    height: 800
    Repeater {
        model: itemsModel
        Rectangle {
            required property var modelData
            x: modelData.left
            y: modelData.top
            width: modelData.w
            height: modelData.h
            color: modelData.bg
            Text {
                anchors.fill: parent
                verticalAlignment: Text.AlignVCenter
                color: modelData.fg
                text: modelData.label
                textFormat: Text.PlainText
                font.family: modelData.mono ? "DejaVu Sans Mono" : "DejaVu Sans"
                font.pixelSize: modelData.mono ? 14 : 13
            }
        }
    }
}
