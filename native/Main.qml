import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import org.kde.kirigami as K
K.ApplicationWindow {
    id: win
    width: 950; height: 720; minimumWidth: 700; minimumHeight: 480
    visible: true
    title: "Dusk • Native preview"
    property var draft: Object.assign({}, schema.defaults, stored)
    property bool dirty: false
    property bool saved: false
    function persist() {
        bridge.request=JSON.stringify(win.draft)
        saved=bridge.status==="Profile saved"
        dirty=!saved
        if(!saved) failure.open()
    }
    C.Dialog {
        width: 480
        id: failure
        anchors.centerIn:parent
        modal:true
        title:"Profile could not be saved"
        C.Label {text:bridge.status}
        standardButtons:C.Dialog.Ok
    }
    C.Dialog {
        width: 480
        id: confirm
        anchors.centerIn: parent
        title: "Replace widgets on all connected panels?"
        modal: true
        standardButtons: C.Dialog.Yes | C.Dialog.Cancel
        C.Label {width:400;wrapMode:Text.Wrap;text:"Custom widgets, pins and tray settings may be replaced. A snapshot will be saved first. Desktop settings and colours are separate."}
        onAccepted:bridge.request="apply"
    }
    property string category: "Panel"
    function update(key,value) {
        let next=Object.assign({}, draft)
        next[key]=value
        if(schema.widgets.includes(key) && draft.zones.length){
            let zones=draft.zones.map(group=>group.filter(k=>k!==key))
            if(value!==false && value!=="Hidden"){
                let index=key==="clock"?["Left","Centre","Right"].indexOf(value):draft.zones.findIndex(g=>g.includes(key))
                if(index<0) index=["launcher","tasks","pager","windowlist","activitypager","appmenu"].includes(key)?0:2
                const old=draft.zones[index].indexOf(key)
                zones[index].splice(old<0?zones[index].length:old,0,key)
            }
            next.zones=zones
        }
        draft=next
        dirty=true
    }
    onClosing: function(close) {
        if(bridge.busy){close.accepted=false;return}
        if(dirty){close.accepted=false;discard.open()}
    }
    C.Dialog {
        width: 480
        id: discard
        anchors.centerIn: parent
        title: "Discard unsaved edits?"
        modal: true
        standardButtons: C.Dialog.Discard | C.Dialog.Cancel
        onDiscarded: {win.dirty=false;win.close()}
    }
    pageStack.initialPage: K.Page {
        title: "Dusk   /   "+win.category
        ColumnLayout {
            enabled:!bridge.busy
            anchors.fill: parent
            spacing: 14
            Rectangle {
                Layout.fillWidth:true;Layout.preferredHeight:110;radius:12
                gradient: Gradient {GradientStop{position:0;color:win.draft.Focus} GradientStop{position:1;color:win.draft.View}}
                Rectangle {
                    width: parent.width*win.draft.width/100
                    height: Math.min(80,win.draft.height)
                    x: win.draft.alignment==="center"?(parent.width-width)/2:win.draft.alignment==="left"?0:parent.width-width
                    y: win.draft.edge==="top"?10:parent.height-height-10
                    color:win.draft.Window;radius:win.draft.floating?9:0
                    opacity:win.draft.opacity==="opaque"?1:0.85
                    C.Label {anchors.centerIn:parent;color:win.draft.Text;text:win.draft.width+"%   ·   "+win.draft.height+" px"}
                }
            }
            RowLayout {
                Layout.fillWidth:true;Layout.fillHeight:true
                ColumnLayout {
                    Layout.alignment:Qt.AlignTop
                    Repeater {
                        model:schema.categories
                        C.Button {required property string modelData; text:modelData; Layout.fillWidth:true;highlighted:win.category===text;onClicked:win.category=text}
                    }
                }
                ListView {
                    id:list
                    Layout.fillWidth:true;Layout.fillHeight:true;clip:true
                    C.ScrollBar.vertical:C.ScrollBar {}
                    model:schema.pages[win.category]
                    delegate:RowLayout {
                        required property var modelData
                        property var field:modelData
                        property string key:field[0]
                        property var value:win.draft[key]
                        width:list.width-24;height:52
                        C.Label {text:field[1];Layout.fillWidth:true;elide:Text.ElideRight}
                        Loader {
                            Layout.preferredWidth:210
                            sourceComponent:typeof field[2]==="boolean"?toggle:typeof field[2]==="number"?number:field.length>3?choice:entry
                            Component {id:toggle; C.Switch{checked:valueFromProfile;property bool valueFromProfile:win.draft[key];onClicked:win.update(key,checked)}}
                            Component {id:number;C.SpinBox{
                                property int factor:key==="width"?10:1
                                from:field[3][0]*factor;to:field[3][1]*factor;editable:true
                                value:Math.round(win.draft[key]*factor)
                                textFromValue:function(v){return String(v/factor)}
                                valueFromText:function(t){return Math.round(Number(t)*factor)}
                                validator:DoubleValidator{locale:"C";bottom:field[3][0];top:field[3][1];decimals:1}
                                onValueModified:win.update(key,value/factor)
                            }}
                            Component {id:choice;C.ComboBox{model:field[3];currentIndex:field[3].indexOf(win.draft[key]);onActivated:win.update(key,currentText)}}
                            Component {id:entry;C.TextField{text:win.draft[key];onTextEdited:win.update(key,text)}}
                        }
                    }
                }
            }
            C.Label {text:bridge.busy?"Working…":bridge.result || "Save first to check or apply panels. Use Full editor for placement, colours and desktop settings."
                textFormat:Text.PlainText;wrapMode:Text.Wrap;Layout.fillWidth:true;maximumLineCount:5;elide:Text.ElideRight}
            RowLayout {
                C.Label {Layout.fillWidth:true;text:win.dirty?"Unsaved changes":bridge.status}
                C.Button {text:"Save profile";highlighted:true;enabled:!bridge.busy;onClicked:win.persist()}
                C.Button {text:"Check panels";enabled:win.saved && !win.dirty && !bridge.busy;onClicked:bridge.request="check"}
                C.Button {text:"Apply panels…";enabled:win.saved && !win.dirty && !bridge.busy;onClicked:confirm.open()}
                C.Button {text:"Full editor";enabled:!win.dirty && !bridge.busy;onClicked:bridge.request="advanced"}
            }
        }
    }
}
